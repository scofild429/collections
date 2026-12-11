#!/usr/bin/env python3
"""kb.py - helper for the kb-note skill (Quartz notes vault).

Subcommands
  map       folder tree with index titles and EN note titles (optionally H2 sections)
  find      rank notes and sections that already talk about some terms
  name      check that a proposed note name is free and valid
  snapshot  record the vault state before editing (issues + content inventory)
  check     validate links, anchors, images, EN/ZH pairs, indexes; with
            --baseline also report new issues only and any content that was lost

Only the Python standard library is used. The vault root defaults to $KB_ROOT
or ~/Dropbox/quartz/content. Resolution follows Quartz with
markdownLinkResolution: shortest (a bare name must match exactly one file name;
anything with a "/" is a path from the content root).
"""

import argparse
import datetime as _dt
import hashlib
import html
import json
import os
import posixpath
import re
import sys
import unicodedata
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

DEFAULT_ROOT = os.environ.get("KB_ROOT", "~/Dropbox/quartz/content")
DEFAULT_SNAPSHOT = os.path.join(
    os.environ.get("XDG_CACHE_HOME", "~/.cache"), "kb-note", "snapshot.json"
)
DEFAULT_IGNORE = ["private", "templates", ".obsidian"]
LANG_RE = re.compile(r"^(?P<stem>.+)_(?P<lang>EN|ZH)$")
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".avif", ".bmp"}
NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-]*$")

# --------------------------------------------------------------------------
# slugs (Quartz path slugs and github-slugger heading anchors)
# --------------------------------------------------------------------------

_KEEP_CATS = {"Lu", "Ll", "Lt", "Lm", "Lo", "Mn", "Mc", "Me", "Nd", "Nl", "Pc"}


def heading_slug(text):
    """github-slugger: lower-case, drop punctuation/symbols, spaces -> '-'."""
    out = []
    for ch in text.lower():
        if ch == " " or ch == "-" or unicodedata.category(ch) in _KEEP_CATS:
            out.append(ch)
    return "".join(out).replace(" ", "-")


def _sluggify(s):
    segs = []
    for seg in s.split("/"):
        seg = re.sub(r"\s", "-", seg)
        seg = seg.replace("&", "-and-").replace("%", "-percent")
        seg = seg.replace("?", "").replace("#", "")
        segs.append(seg)
    return "/".join(segs).rstrip("/")


def path_slug(fp):
    """Quartz slugifyFilePath: .md and .html lose their extension."""
    fp = fp.strip("/")
    m = re.search(r"\.[A-Za-z0-9]+$", fp)
    ext = m.group(0) if m else ""
    without = fp[: -len(ext)] if ext else fp
    if ext.lower() in (".md", ".html"):
        ext = ""
    slug = _sluggify(without)
    if slug.endswith("_index"):
        slug = slug[: -len("_index")] + "index"
    return slug + ext


def norm_ws(s):
    return " ".join(s.split())


# --------------------------------------------------------------------------
# markdown parsing
# --------------------------------------------------------------------------

FENCE_RE = re.compile(r"^(\s{0,3})(`{3,}|~{3,})(.*)$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
WIKI_RE = re.compile(r"(!?)\[\[([^\[\]\n]+?)\]\]")
MDLINK_RE = re.compile(
    r"(!?)\[(?:[^\[\]\\\n]|\\.|\[[^\[\]\n]*\])*\]\(\s*(<[^>\n]+>|[^)\s]+)(?:\s+[\"'][^\"'\n]*[\"'])?\s*\)"
)
HTML_SRC_RE = re.compile(r"<(?:img|a|source|video|iframe)\b[^>]*?\s(?:src|href)=[\"']([^\"']+)[\"']", re.I)
URL_RE = re.compile(r"https?://[^\s)<>\]\"'`|]+")
BLOCK_ID_RE = re.compile(r"\s\^([A-Za-z0-9-]+)\s*$")
INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1")
NUM_RE = re.compile(
    r"(?<![\w.])(?:\d{4}-\d{2}-\d{2}|\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+){1,3}|\d{3,})(?![\w])"
)
EXTERNAL_RE = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.\-]*:|//)")


def strip_md_inline(text):
    """Visible text of a heading, close to what mdast gives github-slugger."""
    t = WIKI_RE.sub(lambda m: m.group(2).replace("\\|", "|").split("|", 1)[-1], text)
    t = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", t)
    t = re.sub(r"<[^>]+>", "", t)
    t = t.replace("`", "")
    t = re.sub(r"(\*\*|__)(.+?)\1", r"\2", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\1", t)
    t = re.sub(r"(?<![\w])_(?!\s)(.+?)(?<!\s)_(?![\w])", r"\1", t)
    t = re.sub(r"==(.+?)==", r"\1", t)
    return t.strip()


class Link:
    __slots__ = ("kind", "embed", "raw", "target", "anchor", "line")

    def __init__(self, kind, embed, raw, target, anchor, line):
        self.kind, self.embed, self.raw = kind, embed, raw
        self.target, self.anchor, self.line = target, anchor, line


class Doc:
    """One markdown file, parsed just enough for checking."""

    def __init__(self, rel, text):
        self.rel = rel
        self.text = text
        self.name = posixpath.basename(rel)[:-3]
        m = LANG_RE.match(self.name)
        self.stem = m.group("stem") if m else None
        self.lang = m.group("lang") if m else None
        self.family = {"EN": "en", "ZH": "zh"}.get(self.lang, "en" if self.name == "index" else "other")
        self.fm, body_start = self._frontmatter(text)
        self.lines = text.split("\n")
        self.body_start = body_start
        self.code_blocks = []  # (line, lang, [lines])
        self.inline_codes = []  # (line, code)
        self.headings = []  # (line, level, text, slug)
        self.block_ids = set()
        self.links = []
        self.prose = []  # (line, masked text)
        self._parse()

    @staticmethod
    def _frontmatter(text):
        fm = {}
        if not text.startswith("---\n"):
            return fm, 0
        end = text.find("\n---", 4)
        if end < 0:
            return fm, 0
        block = text[4:end]
        key = None
        for line in block.split("\n"):
            m = re.match(r"^([A-Za-z0-9_\-]+):\s*(.*)$", line)
            if m:
                key, val = m.group(1), m.group(2).strip()
                if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
                    val = val[1:-1]
                fm[key] = val if val else []
            elif key and re.match(r"^\s+-\s+", line):
                if not isinstance(fm.get(key), list):
                    fm[key] = []
                item = re.sub(r"^\s+-\s+", "", line).strip().strip("\"'")
                fm[key].append(item)
        return fm, text[: end + 4].count("\n") + 1

    def _parse(self):
        fence = None
        cur = None
        in_math = False
        in_comment = False
        slug_count = Counter()
        for i, line in enumerate(self.lines):
            ln = i + 1
            if i < self.body_start:
                continue
            if fence:
                m = FENCE_RE.match(line)
                if m and m.group(2)[0] == fence[0] and len(m.group(2)) >= len(fence) and not m.group(3).strip():
                    fence = None
                    self.code_blocks.append(cur)
                    cur = None
                else:
                    cur[2].append(line)
                continue
            m = FENCE_RE.match(line)
            if m and not (m.group(2)[0] == "`" and "`" in m.group(3)):
                fence = m.group(2)
                cur = (ln, m.group(3).strip().split(" ")[0].lower(), [])
                continue
            s = line.strip()
            if in_math:
                if s.endswith("$$"):
                    in_math = False
                continue
            if s.startswith("$$") and not (len(s) > 2 and s.endswith("$$")):
                in_math = True
                continue
            if in_comment:
                if "-->" in line or "%%" in line:
                    in_comment = False
                continue
            if (s.startswith("<!--") and "-->" not in s) or (s == "%%" or (s.startswith("%%") and s.count("%%") == 1)):
                in_comment = True
                continue
            masked = re.sub(r"<!--.*?-->|%%.*?%%", lambda mm: " " * len(mm.group(0)), line)

            def _mask(mm):
                self.inline_codes.append((ln, mm.group(2).strip()))
                return " " * len(mm.group(0))

            masked = INLINE_CODE_RE.sub(_mask, masked)
            hm = HEADING_RE.match(masked)
            if hm and not line.startswith("    "):
                raw = HEADING_RE.match(line).group(2)
                text = strip_md_inline(raw)
                base = heading_slug(text)
                n = slug_count[base]
                slug_count[base] += 1
                self.headings.append((ln, len(hm.group(1)), text, base if n == 0 else "%s-%d" % (base, n)))
            bm = BLOCK_ID_RE.search(masked)
            if bm:
                self.block_ids.add(bm.group(1))
            self.prose.append((ln, masked))
            self._links(masked, ln)
        if cur:  # unterminated fence
            self.code_blocks.append(cur)

    def _links(self, masked, ln):
        for m in WIKI_RE.finditer(masked):
            inner = m.group(2).replace("\\|", "|")
            target = inner.split("|", 1)[0].rstrip("\\").strip()
            anchor = None
            if "#" in target:
                target, anchor = target.split("#", 1)
                target, anchor = target.strip(), anchor.strip()
            self.links.append(Link("wiki", bool(m.group(1)), m.group(0), target, anchor, ln))
        for m in MDLINK_RE.finditer(masked):
            dest = m.group(2).strip("<>").strip()
            if EXTERNAL_RE.match(dest):
                continue
            anchor = None
            if "#" in dest:
                dest, anchor = dest.split("#", 1)
            self.links.append(Link("md", bool(m.group(1)), m.group(0), dest, anchor, ln))
        for m in HTML_SRC_RE.finditer(masked):
            dest = m.group(1).strip()
            if EXTERNAL_RE.match(dest) or dest.startswith("#"):
                continue
            self.links.append(Link("html", True, m.group(0), dest, None, ln))

    # content inventory used by snapshot / loss check
    def atoms(self):
        code, mermaid = [], 0
        for _ln, lang, lines in self.code_blocks:
            if lang == "mermaid":
                mermaid += 1
                continue
            for line in lines:
                a = code_atom(line)
                if a:
                    code.append(a)
        icode = sorted({norm_ws(c) for _ln, c in self.inline_codes if len(norm_ws(c)) >= 2})
        urls = set()
        nums = set()
        heading_lines = {h[0] for h in self.headings}
        for ln, masked in self.prose:
            for u in URL_RE.findall(self.lines[ln - 1]):
                urls.add(u.rstrip(".,;:!?)"))
            if ln not in heading_lines:
                for n in NUM_RE.findall(masked):
                    nums.add(n)
        embeds = sorted({posixpath.basename(urllib.parse.unquote(l.target)) for l in self.links if l.embed and l.target})
        return {
            "code": sorted(set(code)),
            "icode": icode,
            "url": sorted(urls),
            "num": sorted(nums),
            "embed": embeds,
            "heading": [h[2] for h in self.headings if h[1] >= 2],
            "mermaid": mermaid,
        }


def strip_num(heading):
    return re.sub(r"^\d+(?:\.\d+)*\.?\s+", "", heading)


def code_atom(line):
    s = line.strip()
    if not s or s.startswith(("#", "//", "--", ";", "<!--", "%")):
        return None
    s = re.sub(r"\s+(#|//)\s.*$", "", s)
    s = norm_ws(s)
    if len(s) < 6 or not re.search(r"[A-Za-z0-9]", s):
        return None
    return s


# --------------------------------------------------------------------------
# vault
# --------------------------------------------------------------------------


def read_ignore_patterns(root):
    cfg = Path(root).parent / "quartz.config.yaml"
    pats = list(DEFAULT_IGNORE)
    try:
        lines = cfg.read_text(encoding="utf-8").split("\n")
    except OSError:
        return pats
    for i, line in enumerate(lines):
        m = re.match(r"^(\s*)ignorePatterns:\s*$", line)
        if not m:
            continue
        ind = len(m.group(1))
        pats = []
        for nxt in lines[i + 1:]:
            mm = re.match(r"^(\s*)-\s*(.+?)\s*$", nxt)
            if not mm or len(mm.group(1)) < ind:
                break
            pats.append(mm.group(2).strip("\"'"))
        break
    return pats


class Vault:
    def __init__(self, root):
        self.root = Path(os.path.expanduser(root)).resolve()
        if not self.root.is_dir():
            sys.exit("kb: vault root not found: %s" % self.root)
        self.ignore = read_ignore_patterns(self.root)
        self.files = []  # all published files, posix rel paths
        self.docs = {}  # rel -> Doc for .md
        self.folders = set([""])
        for dirpath, dirnames, filenames in os.walk(self.root):
            reld = os.path.relpath(dirpath, self.root)
            reld = "" if reld == "." else reld.replace(os.sep, "/")
            dirnames[:] = sorted(d for d in dirnames if not self._ignored(posixpath.join(reld, d)))
            for d in dirnames:
                self.folders.add(posixpath.join(reld, d))
            for fn in sorted(filenames):
                rel = posixpath.join(reld, fn) if reld else fn
                if self._ignored(rel):
                    continue
                self.files.append(rel)
                if fn.endswith(".md"):
                    try:
                        text = (self.root / rel).read_text(encoding="utf-8")
                    except UnicodeDecodeError:
                        text = (self.root / rel).read_text(encoding="utf-8", errors="replace")
                    self.docs[rel] = Doc(rel, text.replace("\r\n", "\n"))
        self.by_slug = {}
        self.by_name = defaultdict(list)
        self.by_name_ci = defaultdict(list)
        for rel in self.files:
            s = path_slug(rel)
            self.by_slug[s] = rel
            last = s.rsplit("/", 1)[-1]
            self.by_name[last].append(rel)
            self.by_name_ci[last.lower()].append(rel)
        self.folder_slugs = {path_slug(f): f for f in self.folders if f}

    def _ignored(self, rel):
        parts = rel.split("/")
        if any(p.startswith(".") for p in parts):
            return True
        for pat in self.ignore:
            p = pat.strip("/")
            if any(ch in p for ch in "*?["):
                import fnmatch

                if fnmatch.fnmatch(rel, p) or fnmatch.fnmatch(rel, p + "/*") or any(
                    fnmatch.fnmatch(x, p) for x in parts
                ):
                    return True
            elif "/" in p:
                if rel == p or rel.startswith(p + "/"):
                    return True
            elif p in parts:
                return True
        return False

    def resolve(self, target, src):
        """Return (rel_or_folder, note) ; rel None when broken. note in
        {"", "folder", "relative-only", "ambiguous", "case:<rel>"}"""
        t = urllib.parse.unquote(target).strip()
        while t.startswith("./"):
            t = t[2:]
        if t == "":
            return src, ""
        is_folder = t.endswith("/")
        t = t.strip("/")
        key = path_slug(t)
        if is_folder:
            if key in self.folder_slugs or t in self.folders:
                return t + "/", "folder"
            return None, ""
        last = key.rsplit("/", 1)[-1]
        note = ""
        if "/" not in key:
            hits = self.by_name.get(key, [])
            if len(hits) == 1:
                return hits[0], ""
            if len(hits) > 1:
                note = "ambiguous"
        if key in self.by_slug:
            return self.by_slug[key], note
        if key in self.folder_slugs:
            return self.folder_slugs[key] + "/", "folder"
        # relative to the linking note (Quartz "shortest" would not do this)
        srcdir = posixpath.dirname(src)
        relkey = posixpath.normpath(posixpath.join(path_slug(srcdir) if srcdir else "", key))
        if relkey in self.by_slug:
            return self.by_slug[relkey], note or "relative-only"
        ci = self.by_name_ci.get(last.lower(), [])
        if ci:
            return None, "case:" + ci[0]
        return None, note


# --------------------------------------------------------------------------
# checks
# --------------------------------------------------------------------------


class Issue:
    __slots__ = ("level", "code", "file", "line", "msg", "key")

    def __init__(self, level, code, file, line, msg, detail=""):
        self.level, self.code, self.file, self.line, self.msg = level, code, file, line, msg
        self.key = "%s|%s|%s" % (code, file, detail or msg)

    def fmt(self):
        loc = self.file + (":%d" % self.line if self.line else "")
        return "  %s %-16s %s  %s" % (self.level[0], self.code, loc, self.msg)


def run_checks(v):
    issues = []
    add = issues.append
    linked_from = defaultdict(set)  # target rel -> set of source rels
    embedded = set()

    # duplicate file names (Quartz shortest resolution needs unique names)
    for name, rels in sorted(v.by_name.items()):
        if len(rels) > 1 and name != "index":
            add(Issue("ERROR", "duplicate-name", rels[0], 0,
                      "file name '%s' is used %d times: %s" % (name, len(rels), ", ".join(rels)), name))

    for rel, d in sorted(v.docs.items()):
        for l in d.links:
            if l.kind == "wiki" and l.target == "" and l.anchor is None:
                continue
            dest, note = v.resolve(l.target, rel)
            shown = l.raw if len(l.raw) <= 90 else l.raw[:87] + "..."
            if dest is None:
                if note.startswith("case:"):
                    add(Issue("ERROR", "broken-link", rel, l.line,
                              "%s -> not found (case differs from %s)" % (shown, note[5:]), l.target))
                else:
                    add(Issue("ERROR", "broken-link", rel, l.line, "%s -> no file named '%s'" % (shown, l.target), l.target))
                continue
            if note == "relative-only":
                add(Issue("WARN", "relative-link", rel, l.line,
                          "%s works only as a relative path; use the bare file name or a path from content/" % shown, l.target))
            if note == "ambiguous":
                add(Issue("WARN", "ambiguous-link", rel, l.line,
                          "%s matches several files; Quartz resolves it from the content root" % shown, l.target))
            if not dest.endswith("/"):
                linked_from[dest].add(rel)
                if l.embed:
                    embedded.add(dest)
            if l.anchor and dest in v.docs:
                a = l.anchor.split("#")[-1].strip()
                if not a:
                    continue
                td = v.docs[dest]
                if a.startswith("^"):
                    if a[1:] not in td.block_ids:
                        add(Issue("ERROR", "broken-anchor", rel, l.line, "%s -> no block ^%s in %s" % (shown, a[1:], dest),
                                  "%s#%s" % (l.target, a)))
                else:
                    slug = heading_slug(a)
                    if slug not in {h[3] for h in td.headings}:
                        near = [h[2] for h in td.headings if h[1] >= 2 and (slug[:6] and slug[:6] in h[3])][:2]
                        hint = (" (did you mean: %s)" % " | ".join(near)) if near else ""
                        add(Issue("ERROR", "broken-anchor", rel, l.line,
                                  "%s -> no heading '%s' in %s%s" % (shown, a, dest, hint), "%s#%s" % (l.target, a)))

    # EN/ZH pairs and note conventions
    for rel, d in sorted(v.docs.items()):
        if d.lang is None:
            continue
        other = "ZH" if d.lang == "EN" else "EN"
        partner = posixpath.join(posixpath.dirname(rel), "%s_%s.md" % (d.stem, other)).lstrip("/")
        if partner not in v.docs:
            add(Issue("ERROR", "missing-pair", rel, 0, "no %s version (%s)" % (other, partner)))
        title = d.fm.get("title")
        if not title or isinstance(title, list):
            add(Issue("ERROR", "no-title", rel, 1, "frontmatter has no title"))
        if d.lang == "ZH" and str(d.fm.get("unlisted", "")).lower() != "true":
            add(Issue("ERROR", "zh-not-unlisted", rel, 1, "ZH note needs 'unlisted: true' in frontmatter"))
        h1 = [h for h in d.headings if h[1] == 1]
        if not h1:
            add(Issue("WARN", "no-h1", rel, 0, "no '# Title' heading"))
        elif title and isinstance(title, str) and norm_ws(h1[0][2]) != norm_ws(strip_md_inline(title)):
            add(Issue("WARN", "h1-title", rel, h1[0][0], "H1 '%s' differs from title '%s'" % (h1[0][2], title)))
        # language line: first non-empty line after the H1 links to the partner
        start = h1[0][0] if h1 else d.body_start
        first = ""
        for line in d.lines[start:start + 6]:
            if line.strip():
                first = line
                break
        partner_name = "%s_%s" % (d.stem, other)
        if not re.search(r"\[\[\s*%s\s*(\||\]|#)" % re.escape(partner_name), first):
            add(Issue("ERROR", "no-lang-link", rel, start + 1,
                      "first line after the H1 must link to [[%s]]" % partner_name))
        # numbered H2 sections
        h2 = [h for h in d.headings if h[1] == 2]
        nums = []
        for h in h2:
            m = re.match(r"^(\d+)\.\s", h[2])
            nums.append(int(m.group(1)) if m else None)
        if h2 and None in nums:
            bad = [h[2] for h, n in zip(h2, nums) if n is None][:3]
            add(Issue("WARN", "unnumbered-h2", rel, 0, "H2 headings without 'N. ' prefix: %s" % "; ".join(bad)))
        elif nums and nums != list(range(1, len(nums) + 1)):
            add(Issue("WARN", "h2-numbering", rel, 0, "H2 numbers are %s, expected 1..%d" % (nums, len(nums))))
        # language of links
        for l in d.links:
            if l.embed:
                continue
            m = LANG_RE.match(posixpath.basename(l.target.strip()))
            if m and m.group("lang") != d.lang and m.group("stem") != d.stem:
                add(Issue("WARN", "cross-lang-link", rel, l.line,
                          "%s note links to %s note %s" % (d.lang, m.group("lang"), l.raw[:80]), l.target))

    # EN <-> ZH structure parity
    for rel, d in sorted(v.docs.items()):
        if d.lang != "EN":
            continue
        zrel = posixpath.join(posixpath.dirname(rel), d.stem + "_ZH.md").lstrip("/")
        z = v.docs.get(zrel)
        if not z:
            continue
        eh = [h for h in d.headings if h[1] == 2]
        zh = [h for h in z.headings if h[1] == 2]
        if len(eh) != len(zh):
            add(Issue("WARN", "pair-sections", rel, 0, "EN has %d H2 sections, ZH has %d" % (len(eh), len(zh))))
        ei = {posixpath.basename(l.target) for l in d.links if l.embed}
        zi = {posixpath.basename(l.target) for l in z.links if l.embed}
        if ei != zi:
            diff = sorted((ei - zi) | (zi - ei))
            add(Issue("WARN", "pair-images", rel, 0, "EN and ZH embed different files: %s" % ", ".join(diff[:5]), ",".join(diff)))
        et = {re.sub(r"_(EN|ZH)$", "_XX", posixpath.basename(l.target)) for l in d.links if not l.embed and l.target}
        zt = {re.sub(r"_(EN|ZH)$", "_XX", posixpath.basename(l.target)) for l in z.links if not l.embed and l.target}
        et.discard(d.stem + "_XX")
        zt.discard(d.stem + "_XX")
        only = sorted((et - zt) | (zt - et))
        if only:
            add(Issue("WARN", "pair-links", rel, 0, "EN and ZH link to different notes: %s" % ", ".join(only[:6]), ",".join(only)))

    # indexes: every folder with notes has index.md, every EN note is listed
    note_folders = {posixpath.dirname(r) for r, d in v.docs.items() if d.name != "index"}
    for f in sorted(note_folders):
        if f and posixpath.join(f, "index.md") not in v.docs:
            add(Issue("WARN", "no-index", f, 0, "folder has notes but no index.md"))
    index_targets = defaultdict(set)
    for rel, d in v.docs.items():
        if d.name == "index" or (d.stem and d.stem.endswith("Overview")):
            for l in d.links:
                dest, _ = v.resolve(l.target, rel)
                if dest:
                    index_targets[dest].add(rel)
    for rel, d in sorted(v.docs.items()):
        if d.lang == "EN" and not index_targets.get(rel):
            add(Issue("WARN", "not-in-index", rel, 0, "not listed in any index.md or Overview note"))
        if d.name != "index" and not d.lang and posixpath.dirname(rel):
            add(Issue("INFO", "unpaired-note", rel, 0, "note without _EN/_ZH suffix (legacy)"))

    # assets
    names = set(v.by_name)
    for rel in v.files:
        if rel.endswith(".md"):
            continue
        ext = posixpath.splitext(rel)[1].lower()
        if ext in IMAGE_EXT | {".pdf"} and rel not in linked_from:
            add(Issue("INFO", "unused-asset", rel, 0, "not linked or embedded by any note"))
        if ext == ".svg":
            try:
                svg = (v.root / rel).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            texts = svg_text(svg)
            seen = set(n for c in SVG_IGNORE_RE.findall(svg) for n in re.split(r"[\s,]+", c) if n)
            for tok in re.findall(r"[A-Za-z0-9][\w.\-]*?(?:_EN|_ZH|\.md|\.svg|\.pdf|\.png|\.jpe?g)\b", texts):
                key = path_slug(tok)
                if tok in seen or key in names or posixpath.basename(key) in names:
                    continue
                seen.add(tok)
                add(Issue("WARN", "image-stale-name", rel, 0, "image text names '%s', which is not in the vault" % tok, tok))
    return issues


SVG_IGNORE_RE = re.compile(r"<!--\s*kb-ignore:(.*?)-->", re.S)
SVG_NODE_RE = re.compile(r"<!--.*?-->|<!\[CDATA\[.*?\]\]>|<(/?)([A-Za-z][\w:.\-]*)([^>]*)>|([^<]+)", re.S)


def svg_text(svg):
    """Visible text of an SVG. Inkscape splits one word into several <tspan>s for
    kerning; such a span has no absolute x/y and continues the text before it, so it
    is joined without a space. Every other element starts a new piece of text.
    Names that are only examples in a picture can be declared with
    <!-- kb-ignore: NAME NAME --> anywhere in the file."""
    out, sep = [], ""
    for m in SVG_NODE_RE.finditer(svg):
        if m.group(4) is not None:
            if m.group(4).strip():
                out.append(sep + html.unescape(m.group(4)))
                sep = " "
        elif m.group(2) and not m.group(1):
            cont = m.group(2) == "tspan" and not re.search(r"\s(?:x|y)\s*=", m.group(3))
            sep = "" if cont else " "
    return "".join(out)


# --------------------------------------------------------------------------
# snapshot / loss check
# --------------------------------------------------------------------------


def sha(text):
    return hashlib.sha1(text.encode("utf-8")).hexdigest()


def make_snapshot(v):
    files = {}
    for rel in v.files:
        if rel in v.docs:
            d = v.docs[rel]
            files[rel] = {"sha": sha(d.text), "family": d.family, "atoms": d.atoms()}
        else:
            try:
                st = (v.root / rel).stat()
                files[rel] = {"size": st.st_size}
            except OSError:
                pass
    return {
        "version": 1,
        "root": str(v.root),
        "created": _dt.datetime.now().isoformat(timespec="seconds"),
        "issues": sorted({i.key for i in run_checks(v)}),
        "files": files,
    }


def loss_report(v, snap):
    """Find content atoms of changed/removed notes that are no longer anywhere."""
    old = snap["files"]
    cur_sha = {rel: sha(d.text) for rel, d in v.docs.items()}
    changed = [r for r, info in old.items() if "sha" in info and cur_sha.get(r) != info["sha"]]
    removed_assets = [r for r, info in old.items() if "sha" not in info and r not in v.files]
    new = [r for r in v.docs if r not in old]
    touched = set(r for r in changed if r in v.docs) | set(new)
    norm_all = {rel: norm_ws(d.text) for rel, d in v.docs.items()}

    def space(family):
        # content may move to any note of the same language (EN notes and index
        # pages count as English; legacy notes without suffix match everything)
        rels = [r for r in v.docs if family == "other" or v.docs[r].family in (family, "other")]
        return "\n".join(norm_all[r] for r in rels)

    def heading_set(family):
        rels = [r for r in v.docs if family == "other" or v.docs[r].family in (family, "other")]
        return {norm_ws(strip_num(h[2])) for r in rels for h in v.docs[r].headings}

    space_cache, head_cache = {}, {}
    cur_embeds = set()
    for d in v.docs.values():
        for l in d.links:
            if l.embed and l.target:
                cur_embeds.add(posixpath.basename(urllib.parse.unquote(l.target)))
    lost, moved_headings, mermaid = {}, {}, {}
    for rel in sorted(changed):
        info = old[rel]
        fam = info.get("family", "other")
        if fam not in space_cache:
            space_cache[fam] = space(fam)
            head_cache[fam] = heading_set(fam)
        sp = space_cache[fam]
        atoms = info["atoms"]
        miss = []
        for kind in ("code", "icode", "url", "num"):
            for a in atoms.get(kind, []):
                if a in sp:
                    continue
                miss.append((kind, a))
        for e in atoms.get("embed", []):
            if e not in cur_embeds:
                miss.append(("image", e))
        if miss:
            lost[rel] = miss
        hs = [h for h in atoms.get("heading", [])
              if norm_ws(strip_num(h)) not in sp and norm_ws(strip_num(h)) not in head_cache[fam]]
        if hs:
            moved_headings[rel] = hs
        before = atoms.get("mermaid", 0)
        if before:
            mermaid[rel] = before
    old_mermaid = sum(mermaid.values())
    new_mermaid = sum(v.docs[r].atoms()["mermaid"] for r in touched)
    removed = [r for r in changed if r not in v.docs]
    return {
        "changed": sorted(r for r in changed if r in v.docs),
        "removed": sorted(removed),
        "removed_assets": sorted(removed_assets),
        "new": sorted(new),
        "lost": lost,
        "headings_gone": moved_headings,
        "mermaid": (old_mermaid, new_mermaid),
    }


# --------------------------------------------------------------------------
# commands
# --------------------------------------------------------------------------


def note_title(d):
    t = d.fm.get("title")
    if isinstance(t, str) and t:
        return t
    h1 = [h for h in d.headings if h[1] == 1]
    return h1[0][2] if h1 else d.name


def cmd_map(v, args):
    folders = defaultdict(list)
    for rel, d in v.docs.items():
        folders[posixpath.dirname(rel)].append(d)
    want = (args.folder or "").strip("/")
    print("Vault: %s   (%d notes, %d other files)" % (v.root, len(v.docs), len(v.files) - len(v.docs)))
    for f in sorted(folders):
        if want and not (f == want or f.startswith(want + "/")):
            continue
        docs = folders[f]
        idx = next((d for d in docs if d.name == "index"), None)
        en = sorted((d for d in docs if d.lang == "EN"), key=lambda d: d.name)
        legacy = sorted((d for d in docs if d.lang is None and d.name != "index"), key=lambda d: d.name)
        head = "%s/" % f if f else "(root)"
        print("\n%s  index: %s  [%d EN notes%s]" % (
            head, ('"%s"' % note_title(idx)) if idx else "MISSING", len(en),
            (", %d legacy" % len(legacy)) if legacy else ""))
        if idx and args.sections:
            for h in idx.headings:
                if h[1] == 2:
                    print("    group: %s" % h[2])
        for d in en:
            print("  %-48s %s" % (d.name, note_title(d)))
            if args.sections:
                for h in d.headings:
                    if h[1] == 2:
                        print("      §%s" % h[2])
        for d in legacy:
            print("  %-48s %s (legacy, no _EN/_ZH)" % (d.name, note_title(d)))


def cmd_find(v, args):
    terms = [t.lower() for t in args.terms]
    results = []
    for rel, d in v.docs.items():
        if d.lang == "ZH" and not args.zh:
            continue
        title = note_title(d).lower()
        score = 0
        sec_hits = Counter()
        sections = [(h[0], h[2]) for h in d.headings if h[1] == 2]
        for t in terms:
            score += 6 * title.count(t)
            for ln, line in enumerate(d.lines, 1):
                c = line.lower().count(t)
                if not c:
                    continue
                score += c
                sec = None
                for sln, stext in sections:
                    if sln <= ln:
                        sec = stext
                sec_hits[sec or "(intro)"] += c
            for _ln, stext in sections:
                if t in stext.lower():
                    score += 4
        if score:
            results.append((score, rel, d, sec_hits))
    results.sort(key=lambda x: (-x[0], x[1]))
    if not results:
        print("No note mentions: %s" % ", ".join(args.terms))
        return
    for score, rel, d, sec_hits in results[: args.limit]:
        print("%4d  %s  (%s)" % (score, rel, note_title(d)))
        for sec, c in sec_hits.most_common(3):
            print("        %3d× %s" % (c, sec))


def cmd_name(v, args):
    """Note stems (checked as STEM_EN/STEM_ZH) or asset file names (with extension)."""
    ok = True
    for raw in args.names:
        ext = posixpath.splitext(raw)[1].lower()
        if ext and ext != ".md":
            if not NAME_RE.match(raw.replace(".", "_")):
                print("BAD   %s: use letters, digits, '_', '-' and one extension" % raw)
                ok = False
                continue
            key = path_slug(raw)
            clash = sorted(set(v.by_name.get(key, []) + v.by_name_ci.get(key.lower(), [])))
            if clash:
                print("TAKEN %s: %s" % (raw, ", ".join(clash)))
                ok = False
            else:
                print("FREE  %s" % raw)
            continue
        stem = re.sub(r"(_EN|_ZH)?(\.md)?$", "", raw)
        if not NAME_RE.match(stem):
            print("BAD   %s: use letters, digits, '_' and '-' only" % stem)
            ok = False
            continue
        clash = []
        for sfx in ("_EN", "_ZH"):
            key = path_slug(stem + sfx)
            clash += v.by_name.get(key, []) + v.by_name_ci.get(key.lower(), [])
        if clash:
            print("TAKEN %s: %s" % (stem, ", ".join(sorted(set(clash)))))
            ok = False
        else:
            print("FREE  %s  -> %s_EN.md / %s_ZH.md" % (stem, stem, stem))
    sys.exit(0 if ok else 1)


def cmd_snapshot(v, args):
    out = Path(os.path.expanduser(args.out))
    out.parent.mkdir(parents=True, exist_ok=True)
    snap = make_snapshot(v)
    out.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
    n_err = sum(1 for k in snap["issues"])
    print("Snapshot saved: %s (%d files, %d existing issues recorded)" % (out, len(snap["files"]), n_err))


def cmd_check(v, args):
    issues = run_checks(v)
    snap = None
    if args.baseline:
        p = Path(os.path.expanduser(args.baseline))
        if not p.exists():
            sys.exit("kb: snapshot not found: %s (run 'kb.py snapshot' before editing)" % p)
        snap = json.loads(p.read_text(encoding="utf-8"))
        if snap.get("root") != str(v.root):
            print("note: snapshot was taken of %s" % snap.get("root"))
    only = None
    if args.only:
        only = set()
        for f in args.only:
            fp = Path(os.path.expanduser(f))
            try:
                only.add(fp.resolve().relative_to(v.root).as_posix())
            except ValueError:
                only.add(f.strip("/"))
    base = set(snap["issues"]) if snap else set()
    new = [i for i in issues if i.key not in base and (only is None or i.file in only)]
    old = [i for i in issues if i.key in base]
    order = {"ERROR": 0, "WARN": 1, "INFO": 2}
    new.sort(key=lambda i: (order[i.level], i.file, i.line))

    print("kb check: %s  (%d notes, %d files)" % (v.root, len(v.docs), len(v.files)))
    label = "NEW " if snap else ""
    for lvl in ("ERROR", "WARN", "INFO"):
        group = [i for i in new if i.level == lvl]
        if not group or (lvl == "INFO" and not args.all):
            if group:
                print("\n%s%s: %d (use --all to list)" % (label, lvl, len(group)))
            continue
        print("\n%s%sS (%d)" % (label, lvl, len(group)) if lvl != "INFO" else "\n%sINFO (%d)" % (label, len(group)))
        for i in group[: args.max]:
            print(i.fmt())
        if len(group) > args.max:
            print("  ... %d more" % (len(group) - args.max))

    lost_count = 0
    if snap:
        rep = loss_report(v, snap)
        print("\nCHANGES since snapshot (%s)" % snap.get("created"))
        print("  new: %d   changed: %d   removed: %d" % (len(rep["new"]), len(rep["changed"]), len(rep["removed"])))
        for r in rep["new"]:
            print("    + %s" % r)
        for r in rep["changed"]:
            print("    ~ %s" % r)
        for r in rep["removed"]:
            print("    - %s" % r)
        for r in rep["removed_assets"]:
            print("    - %s (asset)" % r)
        if rep["lost"]:
            print("\nCONTENT LOST (present before, now in no note)")
            for rel, miss in rep["lost"].items():
                lost_count += len(miss)
                print("  %s: %d item(s)" % (rel, len(miss)))
                for kind, a in miss[:25]:
                    print("     [%s] %s" % (kind, a if len(a) < 140 else a[:137] + "..."))
                if len(miss) > 25:
                    print("     ... %d more" % (len(miss) - 25))
        if rep["headings_gone"]:
            print("\nHEADINGS NO LONGER PRESENT (say where each one went, or why it was dropped)")
            for rel, hs in rep["headings_gone"].items():
                print("  %s: %s" % (rel, " | ".join(hs[:12])))
        om, nm = rep["mermaid"]
        if nm < om:
            print("\nWARN mermaid diagrams in touched notes went from %d to %d" % (om, nm))
        still = Counter(i.level for i in old)
        if old:
            print("\nPRE-EXISTING (unchanged since snapshot, not counted): %s" %
                  ", ".join("%d %s" % (c, l.lower()) for l, c in sorted(still.items())))

    n_err = sum(1 for i in new if i.level == "ERROR")
    n_warn = sum(1 for i in new if i.level == "WARN")
    verdict = "PASS" if (n_err == 0 and lost_count == 0) else "FAIL"
    print("\nRESULT: %s  (%d %serrors, %d %swarnings%s)" % (
        verdict, n_err, label.lower(), n_warn, label.lower(),
        (", %d lost items" % lost_count) if snap else ""))
    sys.exit(0 if verdict == "PASS" else 1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=DEFAULT_ROOT, help="vault content folder (default: %(default)s)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("map", help="folder tree with notes")
    p.add_argument("--folder", help="only this folder (path from content root)")
    p.add_argument("--sections", action="store_true", help="also list H2 sections and index groups")
    p = sub.add_parser("find", help="which notes already cover these terms")
    p.add_argument("terms", nargs="+")
    p.add_argument("--limit", type=int, default=12)
    p.add_argument("--zh", action="store_true", help="include ZH notes")
    p = sub.add_parser("name", help="check proposed note stems (no _EN/_ZH) or asset file names")
    p.add_argument("names", nargs="+")
    p = sub.add_parser("snapshot", help="record state before editing")
    p.add_argument("--out", default=DEFAULT_SNAPSHOT)
    p = sub.add_parser("check", help="validate the vault")
    p.add_argument("--baseline", nargs="?", const=DEFAULT_SNAPSHOT, default=None,
                   help="snapshot to compare with (default path if given without value)")
    p.add_argument("--only", nargs="+", help="report issues only for these files")
    p.add_argument("--all", action="store_true", help="also list INFO items")
    p.add_argument("--max", type=int, default=60, help="max lines per group")
    args = ap.parse_args()
    v = Vault(args.root)
    {"map": cmd_map, "find": cmd_find, "name": cmd_name, "snapshot": cmd_snapshot, "check": cmd_check}[args.cmd](v, args)


if __name__ == "__main__":
    main()
