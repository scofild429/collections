#!/usr/bin/env python3
"""kb.py - helper for the kb-note skill (Quartz notes vault).

Subcommands
  map       domain/topic tree with reading codes and titles (optionally H2 sections)
  find      rank notes and sections that already talk about some terms
  name      check that a proposed note name is free and valid
  order     preview or apply reading codes from the hand-ordered indexes
  renumber  number sections by position and fix links to renamed headings
  snapshot  record the vault state before editing (issues + content inventory)
  check     validate links, anchors, assets, translations and indexes. Use
            --style for writing conventions, --site DIR for built HTML
            or --baseline to compare a snapshot.

Only the Python standard library is used. The vault root defaults to $KB_ROOT
or this repository's content directory. Resolution follows Quartz with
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
from html.parser import HTMLParser
from pathlib import Path

if __name__ == "__main__":
    sys.dont_write_bytecode = True

import edits
import reading

DEFAULT_ROOT = os.environ.get("KB_ROOT", str(Path(__file__).resolve().parents[3] / "content"))
DEFAULT_SNAPSHOT = os.path.join(
    os.environ.get("XDG_CACHE_HOME", "~/.cache"), "kb-note", "snapshot.json"
)
DEFAULT_IGNORE = ["private", "templates", ".obsidian"]
INBOX = "tmp"
# Also recognize older names during import and before/after comparisons.
LANG_RE = re.compile(r"^(?P<stem>.+)_(?P<lang>en|zh)$", re.I)
NAME_RE = re.compile(r"^[^\W_][\w-]*$")
TOPIC_DEPTH = reading.DEPTH  # content/DOMAIN/TOPIC/file
# The Explorer shows a title on one line (custom.scss: 0.9rem). These budgets (characters,
# code included) fit the 320px sidebar for domain folders, topic folders and files.
EXPLORER_BUDGET = {1: 30, 2: 28, 3: 28}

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
    parts = slug.split("/")
    if parts[-1] == "_index" or (len(parts) >= 2 and parts[-1] == parts[-2]):
        parts[-1] = "index"
    return "/".join(parts) + ext


def norm_ws(s):
    return " ".join(s.split())


# --------------------------------------------------------------------------
# markdown parsing
# --------------------------------------------------------------------------

FENCE_RE = re.compile(r"^(\s{0,3})(`{3,}|~{3,})(.*)$")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
WIKI_RE = re.compile(r"(?<!\\)(!?)\[\[([^\[\]\n]+?)\]\]")
MD_DEST = r"(<[^>\n]+>|(?:[^()\s\\]|\\.|\([^()\n]*\))+)"
MDLINK_RE = re.compile(
    r"(?<!\\)(!?)\[(?:[^\[\]\\\n]|\\.|\[[^\[\]\n]*\])*\]\(\s*" + MD_DEST
    + r"""(?:\s+(?:"[^"\n]*"|'[^'\n]*'|\([^)\n]*\)))?\s*\)"""
)
MDREF_RE = re.compile(r"^ {0,3}\[(?!\^)[^\]\n]+\]:\s*" + MD_DEST)
HTML_SRC_RE = re.compile(r"<(?:img|a|source|video|iframe)\b[^>]*?\s(?:src|href)=[\"']([^\"']+)[\"']", re.I)
URL_RE = re.compile(r"https?://[^\s)<>\]\"'`|]+")
BLOCK_ID_RE = re.compile(r"\s\^([A-Za-z0-9-]+)\s*$")
INLINE_CODE_RE = re.compile(r"(`+)(.+?)\1")
NUM_RE = re.compile(
    r"(?<![\w.])(?:\d{4}-\d{2}-\d{2}|\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+){1,3}|\d{3,})(?![\w])"
)
EXTERNAL_RE = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.\-]*:|//)")
YAML_COMMENT_RE = re.compile(r'''"(?:\\.|[^"\\])*"|'(?:''|[^'])*'|(?P<comment>(?:^|\s)#.*)''')


def yaml_value(raw):
    """Strip a trailing YAML comment while respecting quotes in short values."""
    for token in YAML_COMMENT_RE.finditer(raw):
        if token["comment"]:
            raw = raw[:token.start()]
            break
    return raw.strip()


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
    __slots__ = ("kind", "embed", "raw", "target", "anchor", "line", "opening", "start", "end")

    def __init__(self, kind, embed, raw, target, anchor, line, opening, start):
        self.kind, self.embed, self.raw = kind, embed, raw
        self.target, self.anchor, self.line = target, anchor, line
        # Destination only, excluding the fragment and display label. Offsets
        # in masked prose still refer to the unmodified source line.
        self.opening, self.start, self.end = opening, start, start + len(target)


class Doc:
    """One markdown file, parsed just enough for checking."""

    def __init__(self, rel, text):
        self.rel = rel
        self.text = text
        self.name = posixpath.basename(rel)[:-3]
        m = LANG_RE.match(self.name)
        self.stem = m.group("stem") if m else None
        self.lang = m.group("lang").upper() if m else None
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
        closing = re.search(r"^---[ \t]*$", text[4:], re.M)
        if not closing:
            return fm, 0
        block = text[4:4 + closing.start()]
        key = None
        for line in block.split("\n"):
            m = re.match(r"""^(['"]?)([A-Za-z0-9_\-]+)\1\s*:\s*(.*)$""", line)
            if m:
                key, val = m.group(2), yaml_value(m.group(3))
                if len(val) >= 2 and val[0] == val[-1] == '"':
                    try:
                        val = json.loads(val)
                    except json.JSONDecodeError:
                        val = val[1:-1]
                elif len(val) >= 2 and val[0] == val[-1] == "'":
                    val = val[1:-1].replace("''", "'")
                elif key in ("alias", "aliases", "cssclasses") and val.startswith("[") and val.endswith("]"):
                    val = [s.strip().strip("\"'") for s in val[1:-1].split(",") if s.strip()]
                fm[key] = val if val else []
            elif key and re.match(r"^\s*-\s+", line):
                if not isinstance(fm.get(key), list):
                    fm[key] = []
                item = yaml_value(re.sub(r"^\s*-\s+", "", line)).strip("\"'")
                if item:
                    fm[key].append(item)
        return fm, block.count("\n") + 2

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
                # Quartz's smart punctuation turns -- into an em dash except in code.
                rendered = re.sub(r"`+[^`]+`+|-{2,}", lambda m: "—" if m[0][0] == "-" else m[0], raw)
                base = heading_slug(strip_md_inline(rendered))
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
        def link(kind, embed, match, group):
            raw = match[group]
            if kind == "wiki":
                raw = raw.split("|", 1)[0].rstrip("\\")
            elif kind in ("md", "ref"):
                raw = raw.strip("<>")
            dest, sep, anchor = raw.partition("#")
            dest = dest.strip()
            if EXTERNAL_RE.match(dest):
                return
            start = match.start(group) + match[group].find(raw) + len(raw) - len(raw.lstrip())
            self.links.append(Link(kind, embed, match[0], dest,
                                   anchor.strip() if sep else None, ln, match.start(), start))

        for m in WIKI_RE.finditer(masked):
            link("wiki", bool(m[1]), m, 2)
        for m in MDLINK_RE.finditer(masked):
            link("md", bool(m[1]), m, 2)
        for m in MDREF_RE.finditer(masked):
            link("ref", False, m, 1)
        for m in HTML_SRC_RE.finditer(masked):
            link("html", not m[0].lower().startswith("<a "), m, 1)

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
        # A permalink is an extra redirect in Quartz 5. Keep these out of
        # ordinary link resolution: a note should point at the current page.
        self.redirects = defaultdict(set)
        for rel, doc in self.docs.items():
            aliases = doc.fm.get("aliases", doc.fm.get("alias", []))
            if isinstance(aliases, str):
                aliases = aliases.split(",")
            for alias in aliases:
                slug = path_slug(alias.strip().removesuffix(".md") + ".md").lower()
                self.redirects[slug].add(rel)
            permalink = doc.fm.get("permalink")
            if isinstance(permalink, str):
                self.redirects[permalink].add(rel)

    def _ignored(self, rel, *, source=False):
        # The root inbox is input to note-merge, never a published topic.
        if not source and (rel == INBOX or rel.startswith(INBOX + "/")):
            return True
        parts = rel.split("/")
        if any(p.startswith(".") for p in parts):
            return True
        for pat in self.ignore:
            p = pat.strip("/")
            if source and p == INBOX + "/**":
                continue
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
        if t == "/":
            return "index.md", ""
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
    topic_owners = {}
    topic_titles = {}
    for folder in sorted(v.folders):
        index = posixpath.join(folder, "index.md")
        depth = len(Path(folder).parts)
        if depth > TOPIC_DEPTH:
            add(Issue("ERROR", "too-deep", folder, 0, "use domain/topic: two folder levels, then files"))
        if depth == TOPIC_DEPTH:
            key = posixpath.basename(folder).casefold()
            if key in topic_owners:
                add(Issue("ERROR", "duplicate-topic", folder, 0, "topic also exists at " + topic_owners[key]))
            topic_owners[key] = folder
        if index not in v.docs:
            add(Issue("ERROR", "no-index", index, 0, "every folder needs an index.md"))
            continue
        doc = v.docs[index]
        if depth == TOPIC_DEPTH:
            title = norm_ws(note_title(doc)).casefold()
            if title in topic_titles:
                add(Issue("ERROR", "duplicate-title", index, 1, "topic title also used in " + topic_titles[title]))
            topic_titles[title] = index
        first = next((s.strip() for _, s in doc.prose if s.strip() and not s.startswith("# ")), "")
        if not first or re.match(r"^(?:#|[-*+] |\d+\. |\|)", first) or not WIKI_RE.sub("", first).strip():
            add(Issue("ERROR", "no-intro", index, 0, "start the index with a short introduction"))

    for rel in v.files:
        if rel.lower() != rel:
            add(Issue("ERROR", "uppercase-path", rel, 0, "use lowercase folders and file names"))
        if posixpath.basename(rel) != "index.md" and rel.count("/") != TOPIC_DEPTH:
            add(Issue("ERROR", "wrong-depth", rel, 0, "file belongs in a domain/topic folder"))
        if path_slug(rel).split("/")[-1] == "index" and posixpath.basename(rel) != "index.md":
            add(Issue("ERROR", "index-collision", rel, 0, "Quartz maps this name to the folder index"))

    for slug, owners in sorted(v.redirects.items()):
        if len(owners) > 1 or slug in v.by_slug:
            add(Issue("ERROR", "redirect-conflict", min(owners), 0, "duplicate redirect or page: " + slug))
        # Under 'shortest', even an alias in another folder can shadow a bare link.
        bare = posixpath.basename(slug)
        if bare != "index" and bare in v.by_name:
            add(Issue("ERROR", "redirect-shadow", min(owners), 0, "redirect shadows the name " + bare))

    # duplicate file names (Quartz shortest resolution needs unique names)
    for name, rels in sorted(v.by_name.items()):
        if len(rels) > 1 and name != "index":
            add(Issue("ERROR", "duplicate-name", rels[0], 0,
                      "file name '%s' is used %d times: %s" % (name, len(rels), ", ".join(rels)), name))

    for rel, d in sorted(v.docs.items()):
        title = d.fm.get("title")
        if not title or isinstance(title, list):
            add(Issue("ERROR", "no-title", rel, 1, "frontmatter has no title"))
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
                add(Issue("ERROR", "relative-link", rel, l.line,
                          "%s works only as a relative path; use the bare file name or a path from content/" % shown, l.target))
            if note == "ambiguous":
                add(Issue("ERROR", "ambiguous-link", rel, l.line,
                          "%s matches several files; Quartz resolves it from the content root" % shown, l.target))
            if not dest.endswith("/"):
                linked_from[dest].add(rel)
            if l.anchor and dest in v.docs:
                a = urllib.parse.unquote(l.anchor.split("#")[-1]).strip()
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
        other = "zh" if d.lang == "EN" else "en"
        partner = posixpath.join(posixpath.dirname(rel), "%s_%s.md" % (d.stem, other)).lstrip("/")
        if partner not in v.docs:
            add(Issue("ERROR", "missing-pair", rel, 0, "no %s version (%s)" % (other, partner)))
        if d.lang == "ZH" and str(d.fm.get("unlisted", "")).lower() != "true":
            add(Issue("ERROR", "zh-not-unlisted", rel, 1, "ZH note needs 'unlisted: true' in frontmatter"))
        # Quartz renders the frontmatter title. Accept a leading H1 in imported notes too.
        start = d.body_start
        if d.headings and d.headings[0][1] == 1 and not any(
                line.strip() for line in d.lines[start:d.headings[0][0] - 1]):
            start = d.headings[0][0]
        first = ""
        for line in d.lines[start:start + 6]:
            if line.strip():
                first = line
                break
        partner_name = "%s_%s" % (d.stem, other)
        if not re.search(r"\[\[\s*%s\s*(\||\]|#)" % re.escape(partner_name), first):
            add(Issue("ERROR", "no-lang-link", rel, start + 1,
                      "first line after the title must link to [[%s]]" % partner_name))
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
            m = LANG_RE.match(posixpath.basename(l.target.strip()).removesuffix(".md"))
            if m and m.group("lang").upper() != d.lang and m.group("stem") != d.stem:
                add(Issue("WARN", "cross-lang-link", rel, l.line,
                          "%s note links to %s note %s" % (d.lang, m.group("lang"), l.raw[:80]), l.target))

    # EN <-> ZH structure parity
    for rel, d in sorted(v.docs.items()):
        if d.lang != "EN":
            continue
        zrel = posixpath.join(posixpath.dirname(rel), d.stem + "_zh.md").lstrip("/")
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
        def linked_notes(doc):
            targets = set()
            for link in doc.links:
                if link.embed or not link.target:
                    continue
                dest, _ = v.resolve(link.target, doc.rel)
                if dest and dest not in (rel, zrel):
                    targets.add(re.sub(r"_(en|zh)\.md$", "", dest))
            return targets

        et, zt = linked_notes(d), linked_notes(z)
        only = sorted((et - zt) | (zt - et))
        if only:
            add(Issue("WARN", "pair-links", rel, 0, "EN and ZH link to different notes: %s" % ", ".join(only[:6]), ",".join(only)))

    # Checking every edge of the tree proves that a reader can reach every page
    # from the home page. Chinese partners are reached via the language switch.
    for rel, d in sorted(v.docs.items()):
        if rel == "index.md":
            continue
        folder = posixpath.dirname(rel)
        if d.name == "index":
            folder = posixpath.dirname(folder)
        parent = posixpath.join(folder, "index.md")
        if d.lang != "ZH" and parent not in linked_from[rel]:
            add(Issue("ERROR", "not-in-index", rel, 0, "missing link from " + parent))
        if d.name != "index" and rel not in linked_from[parent]:
            add(Issue("ERROR", "no-topic-link", rel, 0, "missing link to " + parent))

    # assets
    # A printed name on an original diagram can remain usable via a real
    # Quartz alias, even after the companion article has moved.
    names = set(v.by_name) | set(v.redirects)
    for rel in v.files:
        if rel.endswith(".md"):
            continue
        ext = posixpath.splitext(rel)[1].lower()
        if rel not in linked_from:
            add(Issue("INFO", "unused-asset", rel, 0, "not linked or embedded by any note"))
        if ext == ".svg":
            try:
                svg = (v.root / rel).read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            texts = svg_text(svg)
            seen = set(n for c in SVG_IGNORE_RE.findall(svg) for n in re.split(r"[\s,]+", c) if n)
            for tok in re.findall(r"[A-Za-z0-9][\w.\-]*?(?:_en|_zh|\.md|\.svg|\.pdf|\.png|\.jpe?g)\b", texts, re.I):
                key = path_slug(tok)
                if tok in seen or key in names or key.lower() in v.redirects:
                    continue
                seen.add(tok)
                add(Issue("WARN", "image-stale-name", rel, 0, "image text names '%s', which is not in the vault" % tok, tok))
    if reading.enabled(v):
        try:
            for rel, text in reading.replacements(v).items():
                doc = v.docs[rel]
                line = next(i for i, (a, b) in enumerate(zip(doc.lines, text.split("\n")), 1) if a != b)
                add(Issue("ERROR", "reading-code", rel, line,
                          "stale or missing reading code, run kb.py order to preview"))
        except ValueError as error:
            add(Issue("ERROR", "reading-order", "index.md", 0, str(error)))
    elif any(doc.name == "index" and ("reading_order" in doc.fm
             or "reading-index" in doc.fm.get("cssclasses", [])) for doc in v.docs.values()):
        add(Issue("ERROR", "reading-order", "index.md", 0,
                  f"restore reading_order: {reading.SCHEME} in the home index"))
    return issues


def explorer_title(doc):
    """(level, visible title) of a page listed in the Explorer, or None.

    Folders appear under their index title. Chinese partners are unlisted."""
    if doc.rel == reading.HOME or doc.lang == "ZH" or str(doc.fm.get("unlisted", "")).lower() == "true":
        return None
    title = doc.fm.get("title")
    if not isinstance(title, str) or not title:
        return None
    level = doc.rel.count("/") + (0 if doc.name == "index" else 1)
    return level, norm_ws(title)


def style_checks(v):
    """Editorial suggestions only. Never renumber headings or remove link targets."""
    for rel, doc in v.docs.items():
        shown = explorer_title(doc)
        if shown and len(shown[1]) > EXPLORER_BUDGET.get(shown[0], EXPLORER_BUDGET[3]):
            yield Issue("WARN", "style-explorer", rel, 1,
                        "shorten the title to %d characters or fewer, code included, so the Explorer "
                        "shows it on one line (now %d)" % (EXPLORER_BUDGET.get(shown[0], EXPLORER_BUDGET[3]),
                                                           len(shown[1])))
        if doc.name == "index":
            if reading.enabled(v) and "reading-index" not in doc.fm.get("cssclasses", []):
                yield Issue("WARN", "style-index", rel, 1,
                            "add reading-index to cssclasses to hide the extra Quartz folder list")
            continue
        if not re.fullmatch(r"[^\W_]+(?:-[^\W_]+)*", doc.stem or doc.name):
            yield Issue("WARN", "style-name", rel, 0,
                        "separate words with hyphens, reserving underscores for _en or _zh")
        # Skip a leading H1 for navigation checks, but flag a repeated display title.
        first = next((i for i in range(doc.body_start, len(doc.lines)) if doc.lines[i].strip()), None)
        if first is None:
            yield Issue("WARN", "style-intro", rel, 0, "write a short introductory paragraph")
            continue
        if doc.lines[first].startswith("# "):
            if strip_md_inline(doc.lines[first][2:]) == note_title(doc):
                yield Issue("WARN", "style-title", rel, first + 1,
                            "Quartz displays this title twice. Check inbound links before removing the H1")
            first = next((i for i in range(first + 1, len(doc.lines)) if doc.lines[i].strip()), first)
        nav = [link for link in doc.links if link.line == first + 1 and not link.embed]
        topic = posixpath.join(posixpath.dirname(rel), "index.md")
        if not any(v.resolve(link.target, rel)[0] == topic for link in nav):
            yield Issue("WARN", "style-nav", rel, first + 1, "put the topic index link on the navigation line")
        if doc.lang:
            partner = doc.stem + ("_zh" if doc.lang == "EN" else "_en")
            if not nav or nav[0].target != partner:
                yield Issue("WARN", "style-switch", rel, first + 1, "put the language switch first")
        intro = next((line.strip() for line in doc.lines[first + 1:] if line.strip()), "")
        if not intro or re.match(r"^(?:#|[-*+] |\d+\. |\||>|```|~~~|!\[)", intro):
            yield Issue("WARN", "style-intro", rel, first + 1,
                        "introduce the question and its answer before the first section or example")
        section = subsection = 0
        for line, level, title, _ in doc.headings:
            if level == 2:
                section += 1
                subsection = 0
                # The standard pair checks already verify H2 numbering in both languages.
                if not doc.lang and not title.startswith(f"{section}. "):
                    yield Issue("WARN", "style-section", rel, line, f"expected ## {section}. Title")
            elif level == 3:
                subsection += 1
                if not section or not title.startswith(f"{section}.{subsection} "):
                    hint = f"expected ### {section}.{subsection} Title" if section else "add an H2 before this H3"
                    yield Issue("WARN", "style-subsection", rel, line, hint)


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


class PublishedPage(HTMLParser):
    """Track real rendered IDs, including the ones changed by typography plugins."""

    def __init__(self, path):
        super().__init__()
        self.ids = set()
        self.links = []
        self.labels = []
        self.anchor = None
        self.canonical = self.refresh = None
        self.article = False
        self.feed(path.read_text(encoding="utf-8"))
        self.close()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "article":
            self.article = True
        if a.get("id"):
            self.ids.add(a["id"])
        if tag == "link" and a.get("rel") == "canonical":
            self.canonical = a.get("href")
        if tag == "meta" and a.get("http-equiv", "").lower() == "refresh":
            self.refresh = a.get("content", "").partition("url=")[2]
        if tag in ("a", "img", "iframe", "video", "audio", "source", "embed", "object"):
            target = a.get("href") or a.get("src") or a.get("data")
            if target and not EXTERNAL_RE.match(target):
                self.links.append((target, self.getpos()[0], self.article))
                if self.article and tag == "a" and a.get("role") != "anchor":
                    self.anchor = (target, self.getpos()[0], [])

    def handle_data(self, data):
        if self.anchor is not None:
            self.anchor[2].append(data)

    def handle_endtag(self, tag):
        if tag == "a" and self.anchor is not None:
            target, line, pieces = self.anchor
            self.labels.append((target, line, "".join(pieces).strip()))
            self.anchor = None
        if tag == "article":
            self.article = False


def check_site(v, directory):
    """Audit the generated static site locally, without following external URLs."""
    root = Path(directory).expanduser()
    if not root.is_dir():
        sys.exit(f"kb: build directory not found: {root}")
    files = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    outputs = {r: path_slug(r) + (".html" if r in v.docs else "") for r in v.files}
    pages, issues = {}, []
    for rel, output in outputs.items():
        if output not in files:
            issues.append(Issue("ERROR", "missing-output", rel, 0, output))
        elif rel in v.docs:
            pages[output] = PublishedPage(root / output)
        elif (root / output).read_bytes() != (v.root / rel).read_bytes():
            issues.append(Issue("ERROR", "asset-changed", rel, 0, output))

    def resolve(page, target):
        url = urllib.parse.urlsplit(urllib.parse.urljoin("/" + page, target))
        dest = urllib.parse.unquote(url.path.lstrip("/"))
        if not dest or dest.endswith("/"):
            dest += "index"
        if dest not in files:
            dest += ".html"
        return dest, urllib.parse.unquote(url.fragment)

    expected_labels = {}
    if reading.enabled(v):
        try:
            expected_labels = {outputs[rel]: code for rel, code in reading.codes(v).items() if rel in outputs}
        except ValueError as error:
            issues.append(Issue("ERROR", "site-order", "index.md", 0, str(error)))
    checked = anchors = labeled = 0
    article_links = {}
    for rel, doc in v.docs.items():
        output = outputs[rel]
        if output not in pages:
            continue
        rendered = set()
        for href, line, in_article in pages[output].links:
            checked += 1
            dest, anchor = resolve(output, href)
            if in_article:
                rendered.add(dest)
            if dest not in files:
                issues.append(Issue("ERROR", "site-link", rel, line, f"{href} -> {dest}"))
            elif anchor and dest in pages:
                anchors += 1
                if anchor not in pages[dest].ids:
                    issues.append(Issue("ERROR", "site-anchor", rel, line, href))
        article_links[output] = rendered
        if expected_labels:
            visible = Counter()
            for href, line, label in pages[output].labels:
                dest, _ = resolve(output, href)
                if dest not in expected_labels:
                    continue
                visible[dest] += 1
                code = expected_labels[dest]
                if not code:
                    continue
                if not label.startswith(code + " "):
                    issues.append(Issue("ERROR", "site-label", rel, line,
                                        f"expected {code} on the link to {href}, got {label!r}"))
                else:
                    labeled += 1
            # A second link to the same page can disappear in a broken Markdown table.
            required = Counter(outputs[dest] for link in doc.links if not link.embed and link.kind != "ref"
                               if (dest := reading.destination(v, doc, link)) in outputs
                               and expected_labels.get(outputs[dest]))
            for dest, count in (required - visible).items():
                issues.append(Issue("ERROR", "site-missing-label", rel, 0,
                                    f"{count} missing article link(s) to {dest}"))
        for link in doc.links:
            dest, _ = v.resolve(link.target, rel)
            if (link.kind != "ref" and dest in outputs and dest != rel
                    and outputs[dest] not in rendered):
                issues.append(Issue("ERROR", "not-rendered", rel, link.line, link.raw))

    # Sidebar links and generated backlinks can hide a missing index entry.
    # Walk the rendered articles alone, starting from the actual home page.
    reached = set()
    todo = ["index.html"]
    while todo:
        page = todo.pop()
        if page in reached:
            continue
        reached.add(page)
        todo.extend(article_links.get(page, set()) - reached)
    for rel, output in outputs.items():
        if output in files and output not in reached:
            issues.append(Issue("ERROR", "site-unreachable", rel, 0,
                                "no path from the home page through article links"))

    for slug, owners in v.redirects.items():
        rel = min(owners)
        output = slug + ".html"
        page = PublishedPage(root / output) if output in files else None
        if (not page or not page.canonical or page.canonical != page.refresh
                or resolve(output, page.canonical)[0] != outputs[rel]):
            issues.append(Issue("ERROR", "bad-redirect", rel, 0, output))
    n_reached = len(set(outputs.values()) & reached & files)
    print(f"Site: {len(pages)} pages, {checked} local links, {anchors} fragments, "
          f"{len(v.redirects)} redirects, {len(v.files) - len(v.docs)} assets, "
          f"{n_reached}/{len(outputs)} reachable from home")
    if expected_labels:
        print(f"Reading order: {labeled} rendered article links have the destination code.")
    return issues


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
            data = (v.root / rel).read_bytes()
            files[rel] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    return {
        "version": 2,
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
    removed_assets, changed_assets = [], []
    renamed_assets = {}
    assets_by_hash = defaultdict(list)
    unchanged_assets = set()
    for r in v.files:
        if r in v.docs:
            continue
        digest = hashlib.sha256((v.root / r).read_bytes()).hexdigest()
        # Reserve unchanged files first. A second copy cannot account for
        # both its own original and an identical file that went missing.
        if r in old and old[r].get("sha256", digest) == digest:
            unchanged_assets.add(r)
        else:
            assets_by_hash[digest].append(r)
    for r, info in old.items():
        if "sha" in info or r in unchanged_assets:
            continue
        candidates = assets_by_hash.get(info.get("sha256"), [])
        if candidates:
            renamed_assets[r] = candidates.pop()
        elif r in v.files:
            changed_assets.append(r)
        else:
            removed_assets.append(r)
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
    # A case change to an attachment reference is safe only when the file
    # survived the move. Never case-fold commands, flags, numbers or URLs.
    case_renames = set()
    for previous, current in renamed_assets.items():
        was = posixpath.basename(previous)
        if was.lower() == posixpath.basename(current):
            case_renames.update((was, posixpath.splitext(was)[0]))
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
                if kind == "icode" and a in case_renames and a.lower() in sp:
                    continue
                miss.append((kind, a))
        for e in atoms.get("embed", []):
            if e not in cur_embeds and not (e in case_renames and e.lower() in cur_embeds):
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
        "changed_assets": sorted(changed_assets),
        "renamed_assets": renamed_assets,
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
        return reading.bare(t, reading.is_domain(d.rel))
    h1 = [h for h in d.headings if h[1] == 1]
    return h1[0][2] if h1 else d.name


def cmd_map(v, args):
    folders = defaultdict(list)
    for rel, d in v.docs.items():
        folders[posixpath.dirname(rel)].append(d)
    want = (args.folder or "").strip("/")
    print("Vault: %s   (%d notes, %d other files)" % (v.root, len(v.docs), len(v.files) - len(v.docs)))
    if reading.enabled(v):
        try:
            for rel, code in reading.codes(v).items():
                folder = posixpath.dirname(rel)
                if want and folder != want and not folder.startswith(want + "/"):
                    continue
                doc = v.docs.get(rel)
                if not doc:
                    print(f"  {code}  {posixpath.basename(rel)} (attachment)")
                elif doc.name == "index":
                    print(f"\n{code or '(home)'}  {folder or '(root)'}/  {note_title(doc)}")
                elif doc.lang != "ZH":
                    print(f"  {code}  {doc.name:<48} {note_title(doc)}")
                    if args.sections:
                        for _, level, title, _ in doc.headings:
                            if level == 2:
                                print(f"      §{title}")
        except ValueError as error:
            sys.exit(f"kb map: {error}")
        return
    for f in sorted(folders):
        if want and not (f == want or f.startswith(want + "/")):
            continue
        docs = folders[f]
        idx = next((d for d in docs if d.name == "index"), None)
        en = sorted((d for d in docs if d.lang == "EN"), key=lambda d: d.name)
        standalone = sorted((d for d in docs if d.lang is None and d.name != "index"), key=lambda d: d.name)
        head = "%s/" % f if f else "(root)"
        print("\n%s  index: %s  [%d EN notes%s]" % (
            head, ('"%s"' % note_title(idx)) if idx else "MISSING", len(en),
            (", %d standalone" % len(standalone)) if standalone else ""))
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
        for d in standalone:
            print("  %-48s %s (standalone)" % (d.name, note_title(d)))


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
    """Note stems (checked as stem_en/stem_zh) or asset file names (with extension)."""
    ok = True
    redirects = {posixpath.basename(s): rels for s, rels in v.redirects.items()}
    for raw in args.names:
        if raw.lower() != raw:
            print("BAD   %s: use lowercase" % raw)
            ok = False
            continue
        ext = posixpath.splitext(raw)[1].lower()
        if ext and ext != ".md":
            if not NAME_RE.match(raw.replace(".", "_")):
                print("BAD   %s: use letters, digits, '_', '-' and one extension" % raw)
                ok = False
                continue
            key = path_slug(raw)
            clash = sorted(set(v.by_name_ci.get(key, [])) | set(redirects.get(key, [])))
            if clash:
                print("TAKEN %s: %s" % (raw, ", ".join(clash)))
                ok = False
            else:
                print("FREE  %s" % raw)
            continue
        stem = re.sub(r"(_en|_zh)?(\.md)?$", "", raw)
        if not NAME_RE.fullmatch(stem) or stem == "index":
            print("BAD   %s: use lowercase letters, digits, '_' and '-'. Reserve index for folders." % stem)
            ok = False
            continue
        clash = []
        for sfx in ("", "_en", "_zh"):
            key = path_slug(stem + sfx)
            clash += v.by_name_ci.get(key, [])
            clash.extend(redirects.get(key, []))
        if clash:
            print("TAKEN %s: %s" % (stem, ", ".join(sorted(set(clash)))))
            ok = False
        else:
            print("FREE  %s  -> %s_en.md / %s_zh.md" % (stem, stem, stem))
    sys.exit(0 if ok else 1)


def cmd_order(v, args):
    """Recompute all labels from the indexes, check the tree, and only then write."""
    if not reading.enabled(v):
        sys.exit(f"kb order: set reading_order: {reading.SCHEME} in the home index first")
    try:
        updates = reading.replacements(v)
        before, changes = {}, {}
        for rel, text in updates.items():
            path = v.root / rel
            original = path.read_bytes()
            if path.resolve() != path or original.decode().replace("\r\n", "\n") != v.docs[rel].text:
                raise ValueError(f"File changed while planning: {path}")
            before[rel] = original
            changes[rel] = text.replace("\n", "\r\n" if b"\r\n" in original else "\n").encode()
        with edits.stage(v, changes) as root:
            errors = [issue.fmt() for issue in run_checks(Vault(root)) if issue.level == "ERROR"]
            if errors:
                raise ValueError("Validation failed:\n" + "\n".join(errors))
        if not changes:
            print("Reading order is current. No changes.")
            return
        for rel in changes:
            print("REFRESH", rel)
        if args.apply:
            edits.apply(v.root, before, changes)
            print(f"Refreshed reading codes in {len(changes)} files.")
        else:
            print(f"Preview passed. {len(changes)} files would change. Repeat with --apply to write.")
    except (OSError, ValueError) as error:
        sys.exit(f"kb order: {error}")


def cmd_renumber(v, args):
    """Number sections by position and rewrite every link to a renamed heading."""
    import sections
    rels = []
    for name in args.files:
        path = Path(os.path.expanduser(name))
        try:
            rel = path.resolve().relative_to(v.root).as_posix() if path.exists() else name.strip("/")
        except ValueError:
            sys.exit(f"kb renumber: not in the vault: {name}")
        if rel not in v.docs:
            sys.exit(f"kb renumber: not a note in the vault: {name}")
        rels.append(rel)
    try:
        updates = sections.renumber(v, rels)
        before, changes = {}, {}
        for rel, text in updates.items():
            path = v.root / rel
            original = path.read_bytes()
            if path.resolve() != path or original.decode().replace("\r\n", "\n") != v.docs[rel].text:
                raise ValueError(f"File changed while planning: {path}")
            before[rel] = original
            changes[rel] = text.replace("\n", "\r\n" if b"\r\n" in original else "\n").encode()
        with edits.stage(v, changes) as root:
            errors = [issue.fmt() for issue in run_checks(Vault(root)) if issue.level == "ERROR"]
            if errors:
                raise ValueError("Validation failed:\n" + "\n".join(errors))
        if not changes:
            print("Sections are numbered. No changes.")
            return
        for rel in rels:
            if rel in changes:
                old = [h[2] for h in v.docs[rel].headings if h[1] in (2, 3)]
                new = [h[2] for h in Doc(rel, updates[rel]).headings if h[1] in (2, 3)]
                print("RENUMBER", rel)
                for a, b in zip(old, new):
                    if a != b:
                        print(f"    {a}  ->  {b}")
        for rel in changes:
            if rel not in rels:
                print("RELINK", rel)
        # Plain-text references such as "§3.2" or "第 3 节" cannot be matched safely.
        for rel in rels:
            if rel in updates:
                for ln, line in enumerate(updates[rel].split("\n"), 1):
                    if re.search(r"§\s?\d|第\s?\d+(?:\.\d+)?\s?节", line):
                        print(f"CHECK {rel}:{ln}: a plain-text section reference may need a new number")
        if args.apply:
            edits.apply(v.root, before, changes)
            print(f"Updated {len(changes)} files.")
        else:
            print(f"Preview passed. {len(changes)} files would change. Repeat with --apply to write.")
    except (OSError, ValueError) as error:
        sys.exit(f"kb renumber: {error}")


def cmd_snapshot(v, args):
    out = Path(os.path.expanduser(args.out))
    out.parent.mkdir(parents=True, exist_ok=True)
    snap = make_snapshot(v)
    out.write_text(json.dumps(snap, ensure_ascii=False), encoding="utf-8")
    n_err = sum(1 for k in snap["issues"])
    print("Snapshot saved: %s (%d files, %d existing issues recorded)" % (out, len(snap["files"]), n_err))


def cmd_check(v, args):
    issues = run_checks(v)
    if args.style:
        issues.extend(style_checks(v))
    if args.site:
        issues.extend(check_site(v, args.site))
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
        for r, dest in sorted(rep["renamed_assets"].items()):
            print("    = %s -> %s (identical asset)" % (r, dest))
        for r in rep["changed_assets"]:
            print("    ~ %s (asset changed, previous bytes missing)" % r)
            lost_count += 1
        for r in rep["removed_assets"]:
            print("    - %s (asset)" % r)
            if snap.get("version", 1) >= 2:
                lost_count += 1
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
    p.add_argument("--sections", action="store_true", help="also list H2 sections")
    p = sub.add_parser("find", help="which notes already cover these terms")
    p.add_argument("terms", nargs="+")
    p.add_argument("--limit", type=int, default=12)
    p.add_argument("--zh", action="store_true", help="include ZH notes")
    p = sub.add_parser("name", help="check proposed note stems (no _en/_zh) or asset file names")
    p.add_argument("names", nargs="+")
    p = sub.add_parser("order", help="preview reading codes for titles and all internal links")
    p.add_argument("--apply", action="store_true", help="write the validated changes")
    p = sub.add_parser("renumber", help="number sections by position and fix links to renamed headings")
    p.add_argument("files", nargs="+", help="notes to renumber (paths, or paths from the content root)")
    p.add_argument("--apply", action="store_true", help="write the validated changes")
    p = sub.add_parser("snapshot", help="record state before editing")
    p.add_argument("--out", default=DEFAULT_SNAPSHOT)
    p = sub.add_parser("check", help="validate the vault")
    p.add_argument("--style", action="store_true", help="also review navigation, introductions and section numbering")
    p.add_argument("--site", metavar="DIR", help="also check built HTML, section IDs, redirects and assets")
    p.add_argument("--baseline", nargs="?", const=DEFAULT_SNAPSHOT, default=None,
                   help="snapshot to compare with (default path if given without value)")
    p.add_argument("--only", nargs="+", help="report issues only for these files")
    p.add_argument("--all", action="store_true", help="also list INFO items")
    p.add_argument("--max", type=int, default=60, help="max lines per group")
    args = ap.parse_args()
    v = Vault(args.root)
    {"map": cmd_map, "find": cmd_find, "name": cmd_name, "order": cmd_order, "renumber": cmd_renumber,
     "snapshot": cmd_snapshot, "check": cmd_check}[args.cmd](v, args)


if __name__ == "__main__":
    main()
