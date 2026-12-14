"""Read-only comparison of Quartz inbox files with the published collection."""

from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import unicodedata

import kb
import reading


def digest(path):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
    return value.digest()


def comparison(doc):
    """Keep content and destinations significant across changes of reading position."""
    try:
        return reading.render(doc)
    except ValueError:
        # A nonstandard incoming link still needs an editorial review.
        return doc.text


def page_hash(doc):
    return hashlib.sha256(comparison(doc).encode("utf-8")).hexdigest()


SECTION_NUMBER = re.compile(r"^(#{2,3})[ \t]+\d+(?:\.\d+)*\.?[ \t]+", re.M)
ANCHOR_NUMBER = re.compile(r"(\[\[[^\]|#]*#|\]\([^)#]*#)\d+(?:\.\d+)*\.?(?:[ \t]+|%20|-)")


def unnumbered(text):
    """Imports number their sections; compare notes without those numbers."""
    return ANCHOR_NUMBER.sub(r"\1", SECTION_NUMBER.sub(r"\1 ", text))


def identity(doc, published=False):
    """Preserve words, code, indentation and links. Ignore only the page wrapper."""
    lines = comparison(doc).split("\n")[doc.body_start:]
    title = doc.fm.get("title", "")
    if isinstance(title, str):
        title = reading.bare(title)
    body = "\n".join(lines).strip("\n")
    first, _, rest = body.partition("\n")
    if first.startswith("# ") and (not title or first[2:].strip() == title):
        heading = first[2:].strip()
        if heading and kb.strip_md_inline(heading) == heading:
            title, body = heading, rest.lstrip("\n")
    if published:
        first, _, rest = body.partition("\n")
        topic = str(Path(doc.rel).parent / "index")
        nav = first.split(" · ")
        if (any(link.startswith(f"[[{topic}|") or link.endswith(f"]({topic}.md)") for link in nav)
                and all(re.fullmatch(r"\[\[[^\]]+\]\]|\[[^\]]+\]\([^)]+\)", link) for link in nav)):
            body = rest.lstrip("\n")
    body = unnumbered(body)
    # Keep arbitrary YAML, including multiline custom values, significant.
    metadata = [line for line in doc.lines[1:doc.body_start - 1] if line.strip()
                and not line.startswith("title:")
                and not (doc.lang == "ZH" and line == "unlisted: true")] if doc.body_start else []
    return title, body, metadata


def same_note(source, target):
    """A changed title, command, fragment or metadata field needs a review."""
    if source.lang and source.lang != target.lang:
        return False
    title, body, fields = identity(source)
    current_title, current_body, current_fields = identity(target, published=True)
    return (bool(body.strip()) and body == current_body
            and (not title or title == current_title)
            and (not fields or fields == current_fields))


def key(text):
    return re.sub(r"[\W_]+", "-", unicodedata.normalize("NFC", text).casefold()).strip("-")


def hold_reason(doc):
    if doc.text.startswith("---\n") and not doc.body_start:
        return "unterminated frontmatter"
    flags = {k.lower(): str(v).strip().lower() for k, v in doc.fm.items()}
    private = ["draft", "private"] + ([] if doc.lang == "ZH" else ["unlisted"])
    if ("password" in flags or
            any(flags.get(k, "false") not in {"false", "off", "no", "0"} for k in private) or
            any(flags.get(k, "true") not in {"true", "on", "yes", "1"} for k in ("publish", "published"))):
        return "private or unpublished note in a public import"
    return None


def reviews(vault):
    """Local evidence for editorial merges that cannot be recognized by text alone."""
    cache = vault.root.parent / ".quartz-cache" / f"note-merge-{vault.root.name}.json"
    if cache.resolve() != cache or cache.is_symlink():
        raise ValueError(f"Unsafe review cache: {cache}")
    raw = cache.read_bytes() if cache.exists() else None
    data = json.loads(raw) if raw is not None else {}
    if not isinstance(data, dict):
        raise ValueError(f"Invalid review cache: {cache}")
    return cache, raw, data


# Notes written in another markup are rewritten by hand, then recorded.
TEXT_NOTES = (".md", ".markdown", ".org", ".txt", ".rst", ".tex")


def record(vault, mappings, apply, write_checked):
    """Remember only explicit comparisons verified by the editor after a merge."""
    cache, raw, entries = reviews(vault)
    tray = vault.root / kb.INBOX
    grouped = defaultdict(dict)
    for source, rel in mappings:
        path = tray / source
        if (Path(source).is_absolute() or path.resolve() != path or not path.is_file()
                or path.suffix.lower() not in TEXT_NOTES or vault._ignored(source.lower(), source=True)
                or rel not in vault.docs):
            raise ValueError(f"Expected an inbox text note and a published page: {source} -> {rel}")
        try:
            text = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            raise ValueError(f"{path}: not valid UTF-8") from None
        if (path.suffix.lower() in (".md", ".markdown")
                and (reason := hold_reason(kb.Doc(path.stem + ".md", text)))):
            raise ValueError(f"{path}: {reason}")
        grouped[path][rel] = page_hash(vault.docs[rel])
    errors = [issue.fmt() for issue in kb.run_checks(vault) if issue.level == "ERROR"]
    if errors:
        raise ValueError("Check the collection before recording a review:\n" + "\n".join(errors))
    for path, pages in grouped.items():
        source = path.relative_to(tray).as_posix()
        entries[source] = {"source": digest(path).hex(), "pages": pages}
        print("REVIEWED", source, "->", ", ".join(pages))
    updated = (json.dumps(entries, indent=2, ensure_ascii=False) + "\n").encode()
    if updated == raw:
        print("Review already recorded. No changes.")
    elif apply:
        cache.parent.mkdir(parents=True, exist_ok=True)
        write_checked(cache, raw, updated)
        print("Recorded verified paths and hashes. Notes and sources unchanged.")
    else:
        print("Preview only. Repeat with --apply to remember these comparisons.")


class Inventory:
    """Compare every selected entry, including repeats inside this batch."""

    def __init__(self, vault, paths):
        self.vault = vault
        self.root = vault.root / kb.INBOX
        self.merged = {}       # original input -> existing relative path
        self.copies = {}       # repeated input -> primary input
        self.pending = {}      # input -> original Doc, or None for an attachment
        self.held = {}         # input -> why this file needs separate attention
        self.candidates = {}   # possible overlaps for an editorial comparison
        self.covered = {}      # all verified pages for a manual consolidation
        _, _, reviewed = reviews(vault)
        self.topics = {key(Path(f).name): f for f in vault.folders
                       if len(Path(f).parts) == kb.TOPIC_DEPTH}
        self.hashes = {}
        existing, hashes = defaultdict(list), {}
        by_body = defaultdict(list)
        by_title = defaultdict(set)
        by_name = defaultdict(set)
        for rel in vault.files:
            sha = digest(vault.root / rel)
            hashes[rel] = sha.hex()
            existing[(rel in vault.docs, sha)].append(rel)
            by_name[rel in vault.docs, key(Path(rel).stem)].add(rel)
            if rel in vault.docs:
                title, body, _ = identity(vault.docs[rel], published=True)
                if body:
                    by_body[body].append(rel)
                if isinstance(title, str) and title:
                    by_title[kb.norm_ws(title).casefold()].add(rel)
        seen = {}
        for path in sorted(paths):
            md = path.suffix.lower() in (".md", ".markdown")
            self.hashes[path] = digest(path)
            entry = reviewed.get(path.relative_to(self.root).as_posix(), {})
            pages = entry.get("pages", {}) if isinstance(entry, dict) else {}
            if not isinstance(pages, dict):
                pages = {}
            if (pages and entry.get("source") == self.hashes[path].hex()
                    and all(rel in vault.docs and (hashes[rel] == sha or page_hash(vault.docs[rel]) == sha)
                            for rel, sha in pages.items())):
                self.merged[path] = next(iter(pages))
                self.covered[path] = list(pages)
                continue
            fingerprint = (md, self.hashes[path])
            hits = existing.get(fingerprint, [])
            if len(hits) == 1:
                self.merged[path] = hits[0]
                continue
            doc = None
            similar = set(hits) | set(pages)
            if key(path.stem) != "index":
                similar.update(by_name[md, key(path.stem)])
            if md:
                try:
                    doc = kb.Doc(path.stem + ".md", path.read_text(encoding="utf-8-sig"))
                except UnicodeDecodeError:
                    self.held[path] = "not valid UTF-8"
                    continue
                if reason := hold_reason(doc):
                    self.held[path] = reason
                    continue
                title, body, _ = identity(doc)
                matches = [r for r in by_body.get(body, []) if same_note(doc, vault.docs[r])]
                if len(matches) == 1:
                    self.merged[path] = matches[0]
                    continue
                similar.update(matches)
                if isinstance(title, str) and title:
                    similar.update(by_title[kb.norm_ws(title).casefold()])
                # An exact passage in a longer article is a lead, not permission
                # to discard a source that may add context or attribution.
                if len(body) >= 48:
                    similar.update(r for r, d in vault.docs.items() if body in d.text)
            # Identical local links in different directories may mean different
            # things. Keep such notes separate for the editor to compare.
            marker = (fingerprint, doc.lang if doc else None, path.parent if doc and doc.links else None)
            if marker in seen:
                self.copies[path] = seen[marker]
                continue
            seen[marker] = path
            self.pending[path] = doc
            if similar:
                self.candidates[path] = sorted(similar)

    def match_rewritten_links(self, links, prepare_note):
        """Compare a prior import after normalizing its local link destinations."""
        for path, doc in list(self.pending.items()):
            if not doc or not doc.links:
                continue
            choices = self.candidates.get(path, [])
            if len(choices) != 1 or choices[0] not in self.vault.docs:
                continue
            dest = choices[0]
            existing = self.vault.docs[dest]
            index = self.vault.docs.get(str(Path(dest).parent / "index.md"))
            if not index:
                continue
            try:
                # Replay the import with the old destination, including any
                # prefix and the language switch already present in the input.
                replay = prepare_note(path, dest, links, kb.note_title(index), kb.Doc(dest, doc.text))
                if comparison(replay) == comparison(existing):
                    self.reuse(path, dest)
                    continue
                lines = links.rewrite(path, doc)
            except ValueError:
                continue  # unresolved references are checked at import time
            rewritten = kb.Doc(doc.rel, "\n".join(lines))
            if same_note(rewritten, existing):
                self.reuse(path, dest)

    def reuse(self, path, rel):
        if path not in self.pending or not self.pending[path] or rel not in self.vault.docs:
            raise ValueError(f"Expected a pending inbox note and an existing Markdown page: {path} -> {rel}")
        self.merged[path] = rel
        del self.pending[path]
        for copy, original in list(self.copies.items()):
            if original == path:
                self.merged[copy] = rel
                del self.copies[copy]

    def topic(self, path):
        # Only folder names explicitly identifying one existing topic can
        # choose a destination. The skill places loose files using their text.
        matches = {self.topics[key(part)] for part in path.relative_to(self.root).parent.parts
                   if key(part) in self.topics}
        return next(iter(matches)) if len(matches) == 1 else None

    def report(self, details=True, summary=True):
        for path, reason in self.held.items():
            print("HOLD", path.relative_to(self.root), "->", reason)
        for path, rel in sorted(self.merged.items()):
            print("MERGED", path.relative_to(self.root), "->", ", ".join(self.covered.get(path, [rel])))
        for path, first in sorted(self.copies.items()):
            print("COPY", path.relative_to(self.root), "->", first.relative_to(self.root))
        if details:
            for path in self.pending:
                name = path.relative_to(self.root)
                if choices := self.candidates.get(path):
                    print("REVIEW", name, "->", ", ".join(choices))
                else:
                    print("NEW", name, "->", self.topic(path) or "run --suggest to place it")
        if not summary:
            return
        if not self.hashes:
            print("No eligible files in the inbox. Nothing to merge.")
        elif not self.pending and not self.held:
            print("Already merged. No changes.")
        elif details:
            print(f"{len(self.pending)} pending, {len(self.merged)} already merged, "
                  f"{len(self.copies)} repeated in this inbox.")

    def check_unchanged(self):
        for path, original in self.hashes.items():
            if path.resolve() != path or digest(path) != original:
                raise ValueError(f"Inbox changed while planning: {path}. Scan again.")

