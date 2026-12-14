#!/usr/bin/env python3
"""Preview or import Markdown notes and attachments into the Quartz collection.

  python3 tools/kb-merge.py ~/notes/ceph-lab --topic ceph
  python3 tools/kb-merge.py ~/notes/Go --topic programming/languages/go --title Go --apply
  python3 tools/kb-merge.py --plan topics.json

Group one topic per input batch. A JSON plan can map several batches in one pass.
Sources are read only. Nothing in the vault changes without --apply.
"""

import argparse
from collections import defaultdict
from dataclasses import dataclass
import json
import os
from pathlib import Path
import posixpath
import re
import shutil
import stat
import sys
import tempfile
import unicodedata
import urllib.parse

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "kb-note" / "scripts"))
import kb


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
        raise ValueError(f"Use domain/subject/topic or an existing topic name: {value!r}")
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
    for path in paths:
        path = path.expanduser()
        if path.is_symlink() or not path.exists():
            raise ValueError(f"Missing source or symbolic link: {path}")
        path = path.resolve()
        if path.is_relative_to(vault.root) or vault.root.is_relative_to(path):
            raise ValueError(f"Use an input outside the destination vault: {path}")
        if vault._ignored(path.name.lower()):
            raise ValueError(f"Hidden or ignored input: {path}")
        if path.is_file():
            yield path
            continue
        if not path.is_dir():
            raise ValueError(f"Expected a regular file or directory: {path}")
        for folder, dirs, files in os.walk(path, onerror=raise_io_error):
            for name in sorted(dirs + files):
                entry = Path(folder) / name
                if vault._ignored(entry.relative_to(path).as_posix().lower()) or entry.is_symlink():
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


def batches(args):
    if args.plan:
        if args.sources or args.topic or args.title or args.intro or args.prefix or args.related or args.section:
            raise ValueError("Specify import options inside the plan or on the command line, not both.")
        plan = args.plan.expanduser().resolve()
        records = json.loads(plan.read_text(encoding="utf-8"))
        if not isinstance(records, list) or not records:
            raise ValueError("A plan needs a nonempty JSON array of topic mappings.")
        base = plan.parent
    else:
        records = [dict(topic=args.topic, sources=args.sources, title=args.title,
                        intro=args.intro, prefix=args.prefix, section=args.section or "Notes",
                        related=args.related)]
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
        for value in (batch.title, batch.intro, batch.prefix, batch.topic, batch.section):
            if not isinstance(value, str) or "\n" in value or "\r" in value:
                raise ValueError("Use a single line of text for each topic option.")
        batch.sources = [base / Path(name).expanduser() for name in batch.sources]
        yield batch


def key(value):
    value = unicodedata.normalize("NFC", str(value))
    return re.sub(r"\.(?:markdown|md)$", "", value, flags=re.I).casefold()


class Links:
    """Resolve the source graph before flattening each batch to its topic."""

    def __init__(self, vault, moves):
        self.by_path = defaultdict(set)
        self.by_name = defaultdict(set)
        self.vault = defaultdict(set)
        self.folders = set(vault.folders)
        for source, dest in moves.items():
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


def prepare_note(source, dest, links, topic_title):
    doc = links.docs[dest]
    if doc.text.startswith("---\n") and not doc.body_start:
        raise ValueError(f"{source}: unterminated frontmatter")
    flags = {k.lower(): str(v).strip().lower() for k, v in doc.fm.items()}
    private = ["draft", "private"] + ([] if doc.lang == "ZH" else ["unlisted"])
    if ("password" in flags or
            any(flags.get(k, "false") not in {"false", "off", "no", "0"} for k in private) or
            any(flags.get(k, "true") not in {"true", "on", "yes", "1"} for k in ("publish", "published"))):
        raise ValueError(f"{source}: private or unpublished note in a public import")
    lines = links.rewrite(source, doc)
    title = doc.fm.get("title")
    start = doc.body_start
    first = next((i for i in range(start, len(lines)) if lines[i].strip()), len(lines))
    if first < len(lines) and lines[first].startswith("# "):
        heading = lines[first][2:].strip()
        if not title:
            title = kb.strip_md_inline(heading)
        if heading == title and kb.heading_slug(heading) not in links.anchors[dest]:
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
    """Add one list item without regenerating the surrounding hand-written prose."""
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


class Plan:
    def __init__(self, vault, jobs):
        self.vault = vault
        self.changes = {}
        self.before = {}
        self.titles = {posixpath.dirname(r): kb.note_title(d)
                       for r, d in vault.docs.items() if d.name == "index"}
        self.known = {Path(f).name: f for f in vault.folders if len(Path(f).parts) == kb.TOPIC_DEPTH}
        self.moves = {}
        self.sections = {}
        used = {}
        for job in jobs:
            job.topic = topic_path(job.topic, self.known)
            folder = job.topic
            if vault._ignored(folder):
                raise ValueError(f"Quartz ignores this destination: {folder}")
            self.known[Path(folder).name] = folder
            if job.title and folder in self.titles and self.titles[folder] != job.title:
                raise ValueError(f"{folder} already has the title {self.titles[folder]!r}")
            self.titles.setdefault(folder, job.title or display(Path(folder).name))
            paths = sorted(set(sources(vault, job.sources)))
            if not paths:
                raise ValueError(f"No files selected for {folder}")
            for source in paths:
                dest = destination(source, folder, job.prefix)
                if source in self.moves:
                    raise ValueError(f"Selected twice: {source}")
                name = Path(dest).name
                if name in used:
                    raise ValueError(f"Both {used[name]} and {source} would use {name}")
                used[name] = source
                self.moves[source] = dest
                self.sections[dest] = job.section
        links = Links(vault, self.moves)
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
        self.add_files()
        for job in jobs:
            for ref in job.related or []:
                folder = topic_path(ref, self.known)
                if folder not in self.titles or folder == job.topic:
                    raise ValueError(f"Expected a different, existing topic for --related: {ref}")
                self.list_item(job.topic, index_file(folder), "Related",
                               wiki(folder + "/index", self.titles[folder]))

    def put(self, rel, data, *, index=False):
        path = self.vault.root / rel
        if path.resolve() != path or path.is_symlink() or self.vault._ignored(rel):
            raise ValueError(f"Unsafe or ignored path: {rel}")
        if rel not in self.before:
            data_on_disk = path.read_bytes() if path.exists() else None
            if index:
                doc = self.vault.docs.get(rel)
                expected = doc.text if doc else None
                current = data_on_disk.decode().replace("\r\n", "\n") if data_on_disk is not None else None
                if current != expected:
                    raise ValueError(f"File changed while planning: {path}")
            self.before[rel] = data_on_disk
        original = self.before[rel]
        if original == data:
            return
        if original is not None and not index:
            raise ValueError(f"Different content at {rel}. Use --prefix or review the files manually.")
        self.changes[rel] = data

    def list_item(self, parent, target, section, entry):
        index = index_file(parent)
        text = (self.changes[index].decode() if index in self.changes
                else self.vault.docs[index].text)
        if any(self.vault.resolve(l.target, index)[0] == target or
               l.target == target.removesuffix(".md") for l in kb.Doc(index, text).links):
            return
        self.put(index, insert_entry(text, section, entry).encode(), index=True)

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
                intro = f"Explore {title}, starting with {self.titles[child]}."
            else:
                intro = "Browse the collection by subject. Each topic has its own reading list."
            text = "---\ntitle: " + json.dumps(title, ensure_ascii=False) + "\n---\n\n" + intro + "\n"
            self.put(rel, text.encode(), index=True)

        for depth in range(kb.TOPIC_DEPTH):
            parent = "/".join(parts[:depth])
            child = "/".join(parts[:depth + 1])
            entry = wiki(child + "/index", self.titles[child])
            if child == job.topic and job.intro:
                entry += " — " + job.intro
            section = ("Browse by subject", "Subjects", "Topics")[depth]
            self.list_item(parent, index_file(child), section, entry)

    def add_files(self):
        for rel, doc in self.notes.items():
            if doc.lang == "ZH":
                continue
            entry = wiki(doc.name, kb.note_title(doc))
            desc = summary(doc)
            if desc:
                entry += " — " + desc
            self.list_item(posixpath.dirname(rel), rel, self.sections[rel], entry)

        referenced = {l.target for d in self.notes.values() for l in d.links}
        for dest in self.moves.values():
            if dest in self.notes or Path(dest).name in referenced or dest not in self.changes:
                continue
            name = Path(dest).name
            entry = f"[{name}]({name})"
            if name.endswith(".htm"):
                entry = f'<a href="{name}" data-router-ignore>{name}</a>'
            self.list_item(posixpath.dirname(dest), dest, "Files", entry)

    def validate(self):
        """Check the complete prospective tree, including old inbound links."""
        with tempfile.TemporaryDirectory(prefix="kb-merge-") as directory:
            root = Path(directory) / "content"
            for f in self.vault.folders:
                (root / f).mkdir(parents=True, exist_ok=True)
            for rel in self.vault.files:
                if rel not in self.changes:
                    shutil.copyfile(self.vault.root / rel, root / rel)
            for rel, data in self.changes.items():
                target = root / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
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
        # Create data first and update indexes from leaf to root. Keep the
        # originals for rollback and never replace a concurrent edit.
        root = self.vault.root
        written, created = [], []
        try:
            for rel in sorted(self.changes, key=lambda r: (r.endswith("/index.md") or r == "index.md",
                                                            -r.count("/"), r)):
                path = root / rel
                if path.resolve() != path or path.is_symlink():
                    raise ValueError(f"Destination changed: {path}")
                for parent in reversed(path.parents):
                    if parent.is_relative_to(root) and not parent.exists():
                        parent.mkdir()
                        created.append(parent)
                write_checked(path, self.before[rel], self.changes[rel])
                written.append(rel)
        except BaseException:
            for rel in reversed(written):
                path = root / rel
                try:
                    write_checked(path, self.changes[rel], self.before[rel])
                except (OSError, ValueError) as error:
                    print(f"Review {path}: rollback failed ({error})", file=sys.stderr)
            for folder in reversed(created):
                try:
                    folder.rmdir()
                except OSError:
                    pass
            raise


def safe_redirect(value):
    return (isinstance(value, str) and bool(value) and not value.startswith("/")
            and "\\" not in value and not any(p in ("", ".", "..") for p in value.split("/")))


def write_checked(path, expected, data):
    if path.is_symlink() or (path.read_bytes() if path.exists() else None) != expected:
        raise ValueError(f"File changed while planning: {path}")
    if data is None:  # rollback of a newly created file
        path.unlink()
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        temp = Path(handle.name)
        try:
            handle.write(data)
            handle.close()
            if expected is None:
                os.link(temp, path)  # fails if a file appeared in the meantime
            else:
                temp.chmod(stat.S_IMODE(path.stat().st_mode))
                os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("sources", nargs="*", help="one or more files or directories for the same topic")
    parser.add_argument("--root", default=kb.DEFAULT_ROOT, help="vault content directory")
    parser.add_argument("--topic", help="domain/subject/topic or an existing topic name")
    parser.add_argument("--title", default="", help="display title for a new topic")
    parser.add_argument("--intro", default="", help="one-paragraph introduction for a new topic")
    parser.add_argument("--prefix", default="", help="prefix incoming names to avoid collisions")
    parser.add_argument("--section", help="add notes under this heading in the topic index")
    parser.add_argument("--related", action="append", help="related topic to link in the index (repeatable)")
    parser.add_argument("--plan", type=Path, help="JSON array of batches, with paths relative to the plan")
    parser.add_argument("--apply", action="store_true", help="write the validated changes")
    args = parser.parse_args()
    try:
        vault = kb.Vault(args.root)
        plan = Plan(vault, list(batches(args)))
        for src, dest in plan.moves.items():
            print("ADD" if dest in plan.changes else "SAME", src, "->", dest)
        for rel in plan.changes:
            if Path(rel).name == "index.md":
                print("UPDATE" if plan.before[rel] is not None else "CREATE", rel)
        plan.validate()
        if not plan.changes:
            print("Already present. No changes.")
        elif args.apply:
            plan.apply()
            print(f"Applied {len(plan.changes)} file changes. Sources unchanged.")
        else:
            print(f"Preview passed. {len(plan.changes)} files would change. Repeat with --apply to write.")
    except (OSError, ValueError) as error:
        parser.exit(1, f"kb-merge: {error}\n")


if __name__ == "__main__":
    main()
