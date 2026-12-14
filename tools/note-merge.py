#!/usr/bin/env python3
"""Find existing material and merge new notes into the Quartz collection.

  python3 tools/note-merge.py --scan
  python3 tools/note-merge.py --suggest --write-plan /tmp/plan.json
  python3 tools/note-merge.py --topic ceph --apply
  python3 tools/note-merge.py --topic docker --after docker-images-and-dockerfiles_en
  python3 tools/note-merge.py --plan topics.json --apply
  python3 tools/note-merge.py ~/notes/go --topic programming/go --title Go

A topic is an existing topic name or a new domain/topic path. No sources selects
the content/tmp inbox. --suggest says, for each new note, whether it extends an
existing note, is a new file in a topic, needs a new topic or a new domain,
using thresholds measured on the vault itself. Use the note-merge skill for natural language placement
and editorial merges. Sources stay in place. Only --apply writes.
tools/kb-merge.py is the former name of this tool.
"""

import argparse
from collections import defaultdict
from dataclasses import dataclass
import json
import os
from pathlib import Path
import posixpath
import re
import sys
import unicodedata
import urllib.parse

sys.dont_write_bytecode = True
TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS / "kb-note" / "scripts"))
sys.path.insert(0, str(TOOLS / "note-merge" / "scripts"))
import edits
import kb
import reading
import sections
import inbox
import suggest


def slug(value):
    """Keep Unicode letters (including Chinese) while making paths unambiguous."""
    value = unicodedata.normalize("NFC", value).lower()
    result = re.sub(r"[\W_]+", "-", value).strip("-")
    if not kb.NAME_RE.fullmatch(result):
        raise ValueError(f"No usable name in {value!r}")
    return result


def display(value):
    return value.replace("_", " ").replace("-", " ").capitalize()


def label(value):
    return kb.norm_ws(re.sub(r"[\[\]|\\\n<>]", " ", str(value)))


def wiki(target, title):
    # Quartz treats a hash even in a wiki label as a fragment delimiter.
    # A normal Markdown link keeps titles such as C# readable.
    if "#" in title:
        return f"[{label(title)}]({target}.md)"
    return f"[[{target}|{label(title) or target}]]"


def topic_path(value, known):
    parts = value.rstrip("/").split("/")
    if any(p in ("", ".", "..") or "\\" in p for p in parts):
        raise ValueError(f"Invalid topic path: {value!r}")
    key = slug(parts[-1])
    if len(parts) == 1 and key in known:
        return known[key]
    if len(parts) != kb.TOPIC_DEPTH:
        raise ValueError(f"Use domain/topic or an existing topic name: {value!r}")
    path = "/".join(slug(p) for p in parts)
    if key in known and known[key] != path:
        raise ValueError(f"Topic already exists at {known[key]}. Add the files there.")
    return path


def destination(source, topic, prefix):
    ext = source.suffix.lower()
    if not re.fullmatch(r"\.[a-z0-9]+", ext):
        raise ValueError(f"Give the file an extension before importing: {source}")
    # Quartz removes .html from copied assets. Keep an extension so a browser
    # can open a standalone HTML document with the right media type.
    ext = {".markdown": ".md", ".html": ".htm"}.get(ext, ext)
    pair = kb.LANG_RE.match(source.stem) if ext == ".md" else None
    stem = slug(pair["stem"] if pair else source.stem)
    if prefix:
        stem = slug(prefix) + "-" + stem
    if pair:
        stem += "_" + pair["lang"].lower()
    # In Quartz both "index.md" and "folder/folder.md" occupy the index URL.
    leaf = topic.split("/")[-1]
    if stem in ("index", leaf):
        stem = leaf + "-source"
    return f"{topic}/{stem}{ext}"


def sources(vault, paths):
    tray = vault.root / kb.INBOX
    for path in paths:
        path = path.expanduser().absolute()
        if path.is_symlink() or not path.exists():
            raise ValueError(f"Missing source or symbolic link: {path}")
        resolved = path.resolve()
        if path.is_relative_to(tray) and path != resolved:
            raise ValueError(f"Unsafe inbox path: {path}")
        path = resolved
        inside = path.is_relative_to(tray)
        if vault.root.is_relative_to(path) or (path.is_relative_to(vault.root) and not inside):
            raise ValueError(f"Use content/tmp or a source outside the vault: {path}")
        name = path.relative_to(tray).as_posix() if inside else path.name
        if path != tray and vault._ignored(name.lower(), source=True):
            raise ValueError(f"Hidden or ignored input: {path}")
        if path.is_file():
            yield path
            continue
        if not path.is_dir():
            raise ValueError(f"Expected a regular file or directory: {path}")
        for folder, dirs, files in os.walk(path, onerror=raise_io_error):
            dirs.sort()
            for name in sorted(dirs + files):
                entry = Path(folder) / name
                if vault._ignored(entry.relative_to(path).as_posix().lower(), source=True) or entry.is_symlink():
                    if name in dirs:
                        dirs.remove(name)
                    print("SKIP", entry)
                elif name in files:
                    if not entry.is_file():
                        raise ValueError(f"Not a regular file: {entry}")
                    yield entry


def raise_io_error(error):
    raise error


@dataclass
class Batch:
    topic: str
    sources: list
    title: str = ""
    intro: str = ""
    prefix: str = ""
    section: str = "Notes"
    related: list = None
    after: str = ""
    domain_title: str = ""
    domain_intro: str = ""
    # Set when expanding a directory. Explicit file lists retain their order.
    from_directory = False

    def expand(self, vault):
        self.from_directory = self.from_directory or any(p.is_dir() for p in self.sources)
        self.sources = list(dict.fromkeys(sources(vault, self.sources)))


def batches(args):
    if args.plan:
        if (args.sources or args.topic or args.title or args.intro or args.prefix
                or args.related or args.section or args.after or args.domain_title or args.domain_intro):
            raise ValueError("Specify import options inside the plan or on the command line, not both.")
        plan = args.plan.expanduser().resolve()
        records = json.loads(plan.read_text(encoding="utf-8"))
        if not isinstance(records, list) or not records:
            raise ValueError("A plan needs a nonempty JSON array of topic mappings.")
        base = plan.parent
    else:
        records = [dict(topic=args.topic, sources=args.sources, title=args.title,
                        intro=args.intro, prefix=args.prefix, section=args.section or "Notes",
                        related=args.related, after=args.after,
                        domain_title=args.domain_title, domain_intro=args.domain_intro)]
        base = Path.cwd()
    for entry in records:
        if not isinstance(entry, dict) or set(entry) - set(Batch.__annotations__):
            raise ValueError(f"Unknown plan fields: {entry!r}")
        if not entry.get("topic") or not entry.get("sources"):
            raise ValueError("Supply at least one source and --topic, or use --plan.")
        batch = Batch(**entry)
        for group in (batch.sources, batch.related or []):
            if not isinstance(group, list) or any(not isinstance(s, str) or not s for s in group):
                raise ValueError("sources and related must be lists of strings.")
        for value in (batch.title, batch.intro, batch.prefix, batch.topic, batch.section, batch.after,
                      batch.domain_title, batch.domain_intro):
            if not isinstance(value, str) or "\n" in value or "\r" in value:
                raise ValueError("Use a single line of text for each topic option.")
            if any(mark in value for mark in suggest.PLACEHOLDERS):
                raise ValueError(f"Replace the placeholder in {value!r} first.")
        batch.sources = [base / Path(name).expanduser() for name in batch.sources]
        yield batch


def key(value):
    value = unicodedata.normalize("NFC", str(value))
    return re.sub(r"\.(?:markdown|md)$", "", value, flags=re.I).casefold()


class Links:
    """Resolve the source graph before flattening each batch to its topic."""

    def __init__(self, vault, moves, reused=None):
        self.by_path = defaultdict(set)
        self.by_name = defaultdict(set)
        self.vault = defaultdict(set)
        self.folders = set(vault.folders)
        for source, dest in {**(reused or {}), **moves}.items():
            self.by_path[key(source)].add(dest)
            # Obsidian may write a path starting at the original vault root.
            # We know only the selected inputs, so require a unique path suffix.
            for parent in source.parents[1:]:
                self.by_path[key(source.relative_to(parent).as_posix())].add(dest)
            self.by_name[key(source.name)].add(dest)
            self.folders.update(folder.as_posix() for folder in Path(dest).parents if folder.parts)
        for dest in set(moves.values()) | set(vault.files):
            self.vault[key(dest)].add(dest)
            if Path(dest).name != "index.md":
                self.vault[key(Path(dest).name)].add(dest)
        for folder in self.folders:
            self.vault[key(index_file(folder))].add(index_file(folder))
        for alias, targets in vault.redirects.items():
            self.vault[key(alias)].update(targets)
            if Path(alias).name != "index":
                self.vault[key(Path(alias).name)].update(targets)
        self.docs = {}
        self.anchors = defaultdict(set)
        for source, dest in moves.items():
            if not dest.endswith(".md"):
                continue
            doc = kb.Doc(dest, source.read_text(encoding="utf-8-sig"))
            self.docs[dest] = doc
            for link in doc.links:
                if link.anchor:
                    target = self.resolve(source, link) if link.target else dest
                    self.anchors[target].add(kb.heading_slug(urllib.parse.unquote(link.anchor)))

    def resolve(self, src, link):
        raw = urllib.parse.unquote(link.target)
        path = raw.strip("/")
        if raw.endswith("/"):
            path = posixpath.join(path, "index")
        relative = key(os.path.normpath(src.parent / path))
        # An explicit path must never silently resolve to an unrelated basename.
        hits = self.by_path.get(relative) if not raw.startswith("/") else None
        if not hits:
            if "/" in raw:
                hits = self.vault.get(key(path)) or self.by_path.get(key(path))
                if not hits:
                    hits = self.vault.get(key(index_file(path)))
            elif key(path) != "index":
                hits = self.by_name.get(key(path)) or self.vault.get(key(path))
        if not hits or len(hits) != 1:
            why = "ambiguous" if hits else "missing (include the linked file in this import)"
            raise ValueError(f"{src}:{link.line}: {raw!r} is {why}")
        return next(iter(hits))

    def rewrite(self, src, doc):
        lines = doc.lines.copy()
        for link in sorted(doc.links, key=lambda x: (x.line, x.start), reverse=True):
            if not link.target:
                continue
            dest = self.resolve(src, link)
            filename = Path(dest).name
            target = dest[:-3] if filename == "index.md" else filename
            if dest == "index.md":
                target = "/"
            if link.kind == "wiki" and target.endswith(".md"):
                target = target[:-3]
            if target == link.target:
                continue
            i = link.line - 1
            if lines[i][link.start:link.end] != link.target:
                raise ValueError(f"{src}:{link.line}: cannot safely rewrite {link.raw!r}")
            if (link.kind == "wiki" and not link.embed and not link.anchor
                    and "|" not in link.raw and "/" not in link.target):
                # An unlabelled wiki link used the original spelling as visible text.
                pipe = r"\|" if lines[i].lstrip().startswith("|") else "|"
                target += pipe + link.target
            lines[i] = lines[i][:link.start] + target + lines[i][link.end:]
        return lines


def prepare_note(source, dest, links, topic_title, doc=None):
    doc = doc or links.docs[dest]
    if reason := inbox.hold_reason(doc):
        raise ValueError(f"{source}: {reason}")
    lines = links.rewrite(source, doc)
    title = doc.fm.get("title")
    start = doc.body_start
    first = next((i for i in range(start, len(lines)) if lines[i].strip()), len(lines))
    if first < len(lines) and lines[first].startswith("# "):
        heading = lines[first][2:].strip()
        if not title:
            title = kb.strip_md_inline(heading)
        if isinstance(title, str) and heading == reading.bare(title) and kb.heading_slug(heading) not in links.anchors[dest]:
            # Quartz displays the frontmatter title, but that title has no ID.
            # Keep the original heading when a link relies on its fragment.
            del lines[first]
    if not title:
        title = re.sub(r"_(en|zh)$", "", source.stem, flags=re.I).replace("_", " ")
    if not isinstance(title, str):
        raise ValueError(f"{source}: expected a plain text title")
    fm = lines[1:start - 1] if start else []
    if "title" not in doc.fm:
        fm.insert(0, "title: " + json.dumps(title, ensure_ascii=False))
    if doc.lang == "ZH" and "unlisted" not in doc.fm:
        fm.append("unlisted: true")

    body = lines[start:]
    first = next((i for i, line in enumerate(body) if line.strip()), len(body))
    if first < len(body) and body[first].startswith("# "):
        first = next((i for i in range(first + 1, len(body)) if body[i].strip()), len(body))
    top = body[first] if first < len(body) else ""
    topic_index = posixpath.dirname(dest) + "/index"
    nav = []
    if doc.lang:
        other = doc.stem + ("_zh" if doc.lang == "EN" else "_en")
        if not re.search(r"\[\[" + re.escape(other) + r"(?:\||\])", top):
            nav.append(wiki(other, "中文版" if doc.lang == "EN" else "English"))
    topic_link = wiki(topic_index, topic_title)
    if "[[" + topic_index not in top and topic_link not in top:
        nav.append(topic_link)
    if nav:
        if doc.lang and nav == [topic_link]:
            body[first] += " · " + nav[0]
        else:
            body[first:first] = [" · ".join(nav), ""]
    text = "---\n" + "\n".join(fm) + "\n---\n\n" + "\n".join(body).lstrip("\n")
    if not text.endswith("\n"):
        text += "\n"
    out = kb.Doc(dest, text)
    if [block[1:] for block in doc.code_blocks] != [block[1:] for block in out.code_blocks]:
        raise ValueError(f"{source}: a code block would change")
    return out


def index_file(folder):
    return posixpath.join(folder, "index.md")


def insert_entry(text, section, entry):
    """Keep the original grouping for older vaults without numbered navigation."""
    doc = kb.Doc("index.md", text)
    sections = [(ln - 1, level, title) for ln, level, title, _ in doc.headings if level >= 2]
    lines = doc.lines
    new = True
    end = len(lines)
    for i, (start, level, name) in enumerate(sections):
        if name == section:
            end = next((ln for ln, depth, _ in sections[i + 1:] if depth <= level), len(lines))
            new = False
            break
        if level == 2 and name in ("Related", "Next", "Start with a question") and end == len(lines):
            end = start
    # Many small topics have an introductory paragraph and a single list
    # before "Related". Extend that list rather than adding a second one.
    if new and section == "Notes":
        first = sections[0][0] if sections else len(lines)
        previous = "\n".join(lines[:first]).rstrip().splitlines()
        if previous and re.match(r"^(?:\d+\.|-) ", previous[-1]):
            new, end = False, first
    before = "\n".join(lines[:end]).rstrip("\n")
    after = "\n".join(lines[end:]).lstrip("\n")
    if new:
        before += "\n\n## " + section
    last = before.splitlines()[-1]
    numbered = re.match(r"^(\d+)\. ", last)
    if re.match(r"^(?:\d+\.|-) \*\*\[\[", last) and entry.startswith("[["):
        entry = "**" + entry.replace("]]", "]]**", 1)
    prefix = f"{int(numbered[1]) + 1}. " if numbered else "- "
    gap = "\n" if numbered or last.startswith("- ") else "\n\n"
    return before + gap + prefix + entry + ("\n\n" + after if after else "\n")


def insert_ordered(doc, link, description, after):
    """Insert a primary row. An inline reference to the same file is a different thing."""
    rows = reading.primary_links(doc)
    row = f"- **{link}** — {description}"
    if not after or (not rows and after == "@start"):
        return doc.text.rstrip("\n") + ("\n" if rows else "\n\n") + row + "\n"
    if after == "@start":
        index = rows[0].line - 1
    else:
        stems = [item for item in rows if key(Path(item.target).name) == key(after)]
        if len(stems) != 1:
            raise ValueError(f"{doc.rel}: --after must name one main file in the list, got {after!r}")
        index = stems[0].line
    lines = doc.lines.copy()
    lines.insert(index, row)
    return "\n".join(lines)


def summary(doc):
    value = doc.fm.get("description")
    if isinstance(value, str) and value.strip():
        return label(value)
    for ln, _ in doc.prose:
        # Do not publish a second copy of markup, a list, a table or a command.
        line = doc.lines[ln - 1].strip()
        if line.startswith("## "):
            break
        sentence = re.split(r"(?<=[.!?])\s+|(?<=[。！？])", line, maxsplit=1)[0]
        if (12 <= len(sentence) <= 165 and sentence[0].isalpha()
                and sentence.endswith((".", "!", "?", "。", "！", "？"))
                and not re.search(r"[\[<|`]|\s{2,}|https?://", sentence)):
            return sentence
    return ""


def with_attachments(files, notes):
    """Group each attachment with its first local reading in an expanded directory."""
    assets = {Path(rel).name: rel for rel in files if rel not in notes}
    for rel in files:
        if rel in notes:
            yield rel
            for link in sorted(notes[rel].links, key=lambda item: (item.line, item.start)):
                if link.target in assets:
                    yield assets.pop(link.target)
    yield from assets.values()


class Plan:
    def __init__(self, vault, jobs, reused=None, copies=None):
        self.vault = vault
        self.ordered = reading.enabled(vault)
        self.changes = {}
        self.before = {}
        self.titles = {posixpath.dirname(r): kb.note_title(d)
                       for r, d in vault.docs.items() if d.name == "index"}
        self.known = {Path(f).name: f for f in vault.folders if len(Path(f).parts) == kb.TOPIC_DEPTH}
        self.moves = {}
        used = {}
        for job in jobs:
            if self.ordered and job.section != "Notes":
                raise ValueError("This vault has one reading list per index. Use --after FILE to choose a position.")
            if not self.ordered and job.after:
                raise ValueError("--after needs a vault with reading_order enabled.")
            job.topic = topic_path(job.topic, self.known)
            folder = job.topic
            if vault._ignored(folder):
                raise ValueError(f"Quartz ignores this destination: {folder}")
            self.known[Path(folder).name] = folder
            if job.title and folder in self.titles and self.titles[folder] != job.title:
                raise ValueError(f"{folder} already has the title {self.titles[folder]!r}")
            self.titles.setdefault(folder, job.title or display(Path(folder).name))
            domain = folder.split("/")[0]
            if job.domain_title or job.domain_intro:
                if index_file(domain) in vault.docs:
                    raise ValueError(f"{domain} already exists. --domain-title and --domain-intro name a new domain.")
                if job.domain_title and self.titles.setdefault(domain, job.domain_title) != job.domain_title:
                    raise ValueError(f"{domain} has two titles in this import")
            # Keep explicit source order. Directory contents have a deterministic fallback.
            job.expand(vault)
            if not job.sources:
                raise ValueError(f"No files selected for {folder}")
            for source in job.sources:
                dest = destination(source, folder, job.prefix)
                if source in self.moves:
                    raise ValueError(f"Selected twice: {source}")
                name = Path(dest).name
                if name in used:
                    raise ValueError(f"Both {used[name]} and {source} would use {name}")
                used[name] = source
                self.moves[source] = dest
        aliases = dict(reused or {})
        for source, original in (copies or {}).items():
            aliases[source] = self.moves[original]
        links = Links(vault, self.moves, aliases)
        self.notes = {}
        for source, dest in self.moves.items():
            if dest.endswith(".md"):
                title = self.titles[posixpath.dirname(dest)]
                note = prepare_note(source, dest, links, title)
                self.notes[dest] = note
                data = note.text.encode("utf-8")
            else:
                data = source.read_bytes()
            self.put(dest, data)
        for job in jobs:
            self.add_topic(job)
        for job in jobs:
            related = []
            for ref in job.related or []:
                folder = topic_path(ref, self.known)
                if folder not in self.titles or folder == job.topic:
                    raise ValueError(f"Expected a different, existing topic for --related: {ref}")
                related.append((folder, wiki(folder + "/index", self.titles[folder])))
            self.add_files(job, related)
            if not self.ordered:
                for folder, link in related:
                    self.list_item(job.topic, index_file(folder), "Related", link)

    def put(self, rel, data, *, edit=False):
        path = self.vault.root / rel
        if path.resolve() != path or path.is_symlink() or self.vault._ignored(rel):
            raise ValueError(f"Unsafe or ignored path: {rel}")
        if rel not in self.before:
            data_on_disk = path.read_bytes() if path.exists() else None
            if edit:
                doc = self.vault.docs.get(rel)
                expected = doc.text if doc else None
                current = data_on_disk.decode().replace("\r\n", "\n") if data_on_disk is not None else None
                if current != expected:
                    raise ValueError(f"File changed while planning: {path}")
            self.before[rel] = data_on_disk
        original = self.before[rel]
        if original == data:
            self.changes.pop(rel, None)
            return
        if original is not None and not edit:
            if self.ordered and rel in self.notes and rel in self.vault.docs:
                if inbox.comparison(self.notes[rel]) == inbox.comparison(self.vault.docs[rel]):
                    return
            raise ValueError(f"Different content at {rel}. Use --prefix or review the files manually.")
        self.changes[rel] = data

    def list_item(self, parent, target, section, entry, description="", after=""):
        index = index_file(parent)
        text = (self.changes[index].decode() if index in self.changes
                else self.vault.docs[index].text)
        doc = kb.Doc(index, text)
        links = reading.primary_links(doc) if self.ordered else doc.links
        if any(self.vault.resolve(l.target, index)[0] == target or
               l.target == target.removesuffix(".md") for l in links):
            return
        if self.ordered:
            updated = insert_ordered(doc, entry, description, after)
        else:
            updated = insert_entry(text, section, entry + (" — " + description if description else ""))
        self.put(index, updated.encode(), edit=True)

    def add_topic(self, job):
        files = [doc for r, doc in self.notes.items()
                 if posixpath.dirname(r) == job.topic and doc.lang != "ZH"]
        parts = job.topic.split("/")
        for depth in reversed(range(kb.TOPIC_DEPTH + 1)):
            folder = "/".join(parts[:depth])
            rel = index_file(folder)
            if rel in self.vault.docs or rel in self.changes:
                continue
            title = self.titles.setdefault(folder, display(parts[depth - 1]) if depth else "My Notes")
            if depth == kb.TOPIC_DEPTH:
                names = [kb.note_title(d) for d in files[:3]]
                intro = job.intro or ("This topic covers " + ", ".join(label(n) for n in names) + "."
                                      if names else f"Reference files for {title}.")
            elif depth:
                child = "/".join(parts[:depth + 1])
                intro = job.domain_intro or f"Explore {title}, starting with {self.titles[child]}."
            else:
                intro = "Browse the collection by domain. Each topic has its own reading list."
            classes = "\ncssclasses: [reading-index]" if self.ordered else ""
            text = "---\ntitle: " + json.dumps(title, ensure_ascii=False) + classes + "\n---\n\n" + intro + "\n"
            self.put(rel, text.encode(), edit=True)

        for depth in range(kb.TOPIC_DEPTH):
            parent = "/".join(parts[:depth])
            child = "/".join(parts[:depth + 1])
            entry = wiki(child + "/index", self.titles[child])
            description = job.intro if child == job.topic else ""
            if self.ordered and not description and index_file(child) in self.changes:
                added = kb.Doc(index_file(child), self.changes[index_file(child)].decode())
                description = next(line for line in added.lines[added.body_start:] if line.strip())
            section = ("Browse by domain", "Topics")[depth]
            self.list_item(parent, index_file(child), section, entry, description)

    def add_files(self, job, related):
        files = [self.moves[path] for path in job.sources]
        if self.ordered and job.from_directory:
            files = list(with_attachments(files, self.notes))
        files = [rel for rel in files if rel not in self.notes or self.notes[rel].lang != "ZH"]
        last = next((rel for rel in reversed(files) if rel in self.notes), files[-1] if files else None)
        referenced = {l.target for d in self.notes.values() for l in d.links}
        after = job.after
        for rel in files:
            name = Path(rel).name
            if rel in self.notes:
                doc = self.notes[rel]
                entry = wiki(doc.name, kb.note_title(doc))
                description = summary(doc)
                if self.ordered and not description:
                    first = next((kb.strip_num(h[2]) for h in doc.headings if h[1] == 2), "")
                    description = f"Start with {label(first)}." if first else f"Notes on {label(kb.note_title(doc))}."
                section = job.section
            else:
                if not self.ordered and (name in referenced or rel not in self.changes):
                    continue
                entry = f"[{name}]({name})"
                if name.endswith(".htm"):
                    entry = f'<a href="{name}" data-router-ignore>{name}</a>'
                description = f"{Path(name).suffix[1:].upper()} reference for {self.titles[job.topic]}." if self.ordered else ""
                section = "Files"
            if self.ordered and rel == last and related:
                description += " Continue with " + ", ".join(dict.fromkeys(link for _, link in related)) + "."
            self.list_item(job.topic, rel, section, entry, description, after)
            if after:
                after = name

    def validate(self):
        """Check the complete prospective tree, including old inbound links."""
        with edits.stage(self.vault, self.changes) as root:
            staged = kb.Vault(root)
            if self.ordered:
                # An insertion can change references anywhere, even in unrelated topics.
                refresh = reading.replacements(staged)
                for rel, text in refresh.items():
                    data = text.encode("utf-8")
                    self.put(rel, data, edit=True)
                    (root / rel).write_bytes(data)
                if refresh:
                    staged = kb.Vault(root)
                # House style numbers sections: ## 1. Title, ### 1.1 Title.
                # Number imported notes by position and keep their links working.
                numbered = sections.renumber(staged, [rel for rel in self.notes if rel in staged.docs])
                for rel, text in numbered.items():
                    data = text.encode("utf-8")
                    self.put(rel, data, edit=rel not in self.notes)
                    (root / rel).write_bytes(data)
                    if rel in self.notes:
                        self.notes[rel] = kb.Doc(rel, text)
                if numbered:
                    staged = kb.Vault(root)
            if missing := set(self.changes) - set(staged.files):
                raise ValueError("Files would be ignored: " + ", ".join(sorted(missing)))
            errors = []
            for issue in kb.run_checks(staged):
                if issue.level == "ERROR":
                    errors.append(issue.fmt())
                elif issue.file in self.changes:
                    print(issue.fmt())
            if errors:
                raise ValueError("Validation failed:\n" + "\n".join(errors))
            for rel, note in self.notes.items():
                if note.fm.get("permalink") and not safe_redirect(note.fm["permalink"]):
                    raise ValueError(f"Invalid permalink in {rel}")
            for alias, owners in staged.redirects.items():
                if any(r in self.changes for r in owners) and not safe_redirect(alias):
                    raise ValueError(f"Invalid redirect: {alias!r}")

    def apply(self):
        edits.apply(self.vault.root, self.before, self.changes)


def safe_redirect(value):
    return (isinstance(value, str) and bool(value) and not value.startswith("/")
            and "\\" not in value and not any(p in ("", ".", "..") for p in value.split("/")))


def inbox_plan(vault, args):
    """Scan selected inbox files before assigning any new names or writing indexes."""
    tray = vault.root / kb.INBOX
    automatic = not (args.sources or args.plan or args.topic)
    if args.scan and (not automatic or args.apply or args.reuse):
        raise ValueError("--scan is a read-only inventory of the entire inbox.")
    if automatic and (args.title or args.intro or args.prefix or args.section or args.related or args.after
                      or args.domain_title or args.domain_intro):
        raise ValueError("Supply --topic for these import options.")
    if not args.sources and not args.plan:
        if not tray.exists() and not tray.is_symlink():
            print(f"Inbox is empty. Nothing to merge. Put notes in {tray}.")
            return None, None
        if tray.is_symlink() or not tray.is_dir():
            raise ValueError(f"Expected a real inbox directory: {tray}")
        if not any(tray.iterdir()):
            print("Inbox is empty. Nothing to merge.")
            return None, None
        args.sources = [str(tray)]
    jobs = [] if automatic else list(batches(args))
    selected = set()
    if automatic:
        selected.update(sources(vault, [tray]))
    else:
        for job in jobs:
            job.expand(vault)
            if not job.sources:
                raise ValueError(f"No files selected for {job.topic}")
            selected.update(p for p in job.sources if p.is_relative_to(tray))
    if not automatic and not selected and not args.reuse:
        return Plan(vault, jobs), None

    for source, _ in args.reuse:
        path = tray / source
        if path.resolve() != path or not path.is_relative_to(tray) or not path.is_file():
            raise ValueError(f"Expected a file relative to content/tmp: {source}")
        selected.update(sources(vault, [path]))
    inventory = inbox.Inventory(vault, selected)
    for source, rel in args.reuse:
        if inventory.merged.get(tray / source) != rel:
            inventory.reuse(tray / source, rel)
    # A previous import may have normalized both ends of a link. A candidate
    # only counts as merged if the rewritten body also matches.
    possible = {p: rels[0] for p, rels in inventory.candidates.items() if len(rels) == 1}
    known = {**possible, **inventory.merged}
    for copy, first in inventory.copies.items():
        if first in known:
            known[copy] = known[first]
    inventory.match_rewritten_links(Links(vault, {}, known), prepare_note)
    external = any(not p.is_relative_to(tray) for job in jobs for p in job.sources)
    inventory.report(details=automatic, summary=not external)
    if inventory.held and not args.scan:
        raise ValueError("Select the eligible files separately. No changes.")

    if automatic:
        if args.scan or not inventory.pending:
            return None, inventory
        groups = defaultdict(list)
        for path in inventory.pending:
            folder = inventory.topic(path)
            if not folder or path in inventory.candidates:
                message = ("Use the note-merge skill to compare and place these notes, "
                           "or supply --topic or --plan. No changes.")
                if args.apply:
                    raise ValueError(message)
                print(message)
                return None, inventory
            groups[folder].append(path)
        jobs = [Batch(folder, paths) for folder, paths in groups.items()]
        for job in jobs:
            job.from_directory = True
    else:
        for job in jobs:
            job.sources = [p for p in job.sources if p not in inventory.merged and p not in inventory.copies]
        jobs = [j for j in jobs if j.sources]
        if not jobs:
            return None, inventory
    return Plan(vault, jobs, inventory.merged, inventory.copies), inventory


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sources", nargs="*", help="one or more files or directories for the same topic")
    parser.add_argument("--root", default=kb.DEFAULT_ROOT, help="vault content directory")
    parser.add_argument("--scan", action="store_true", help="compare the entire tmp inbox without writing")
    parser.add_argument("--suggest", action="store_true",
                        help="scan, then suggest where each new note belongs and how to put it there")
    parser.add_argument("--write-plan", metavar="PATH",
                        help="with --suggest: also write the suggested imports as a draft --plan file")
    parser.add_argument("--reuse", action="append", nargs=2, default=[], metavar=("INPUT", "PAGE"),
                        help="map a reviewed note under tmp to an existing page under content")
    parser.add_argument("--record", action="append", nargs=2, metavar=("INPUT", "PAGE"),
                        help="remember a verified editorial merge (repeatable, writes only with --apply)")
    parser.add_argument("--topic", help="domain/topic or an existing topic name")
    parser.add_argument("--title", default="", help="display title for a new topic")
    parser.add_argument("--intro", default="", help="one-paragraph introduction for a new topic")
    parser.add_argument("--domain-title", default="", help="display title for a new domain")
    parser.add_argument("--domain-intro", default="", help="one-paragraph introduction for a new domain")
    parser.add_argument("--prefix", default="", help="prefix incoming names to avoid collisions")
    parser.add_argument("--section", help="target heading in a legacy, unnumbered collection")
    parser.add_argument("--after", default="", metavar="FILE", help="place this batch after a file stem or @start")
    parser.add_argument("--related", action="append", help="link a related topic beside this reading (repeatable)")
    parser.add_argument("--plan", type=Path, help="JSON array of batches, with paths relative to the plan")
    parser.add_argument("--apply", action="store_true", help="write the validated changes")
    args = parser.parse_args()
    try:
        vault = kb.Vault(args.root)
        if args.record:
            if (args.scan or args.suggest or args.reuse or args.sources or args.plan or args.topic or args.title
                    or args.domain_title or args.domain_intro or args.intro or args.prefix or args.section or args.related or args.after):
                raise ValueError("Record verified results separately after finishing the merge.")
            inbox.record(vault, args.record, args.apply, edits.write_checked)
            return
        if args.write_plan and not args.suggest:
            raise ValueError("--write-plan needs --suggest.")
        if args.suggest:
            if args.sources or args.plan or args.topic or args.apply or args.reuse:
                raise ValueError("--suggest is a read-only review of the entire inbox.")
            args.scan = True
            _, inventory = inbox_plan(vault, args)
            suggest.run(vault, inventory, args.write_plan, slug)
            return
        plan, inventory = inbox_plan(vault, args)
        if plan is None:
            return
        plan.validate()
        for src, dest in plan.moves.items():
            print("ADD" if dest in plan.changes else "SAME", src, "->", dest)
        for rel in plan.changes:
            if Path(rel).name == "index.md":
                print("UPDATE" if plan.before[rel] is not None else "CREATE", rel)
            elif rel not in plan.notes:
                if rel in vault.docs:
                    print("REFRESH", rel)
        if not plan.changes:
            print("Already present. No changes.")
        elif args.apply:
            if inventory:
                inventory.check_unchanged()
            plan.apply()
            print(f"Applied {len(plan.changes)} file changes. Sources unchanged.")
        else:
            print(f"Preview passed. {len(plan.changes)} files would change. Repeat with --apply to write.")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")


if __name__ == "__main__":
    main()
