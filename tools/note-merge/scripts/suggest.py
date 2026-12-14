"""Turn placement suggestions for the inbox into commands and a draft plan.

Read-only: it prints, for every pending note (a language pair counts once),
where the note most likely belongs and the command that puts it there. With a
plan path it also writes those commands as a JSON plan for --plan, to be
reviewed and completed (titles, introductions) before it is applied.
"""

import json
import os
from pathlib import Path
import posixpath
import re
import shlex
import urllib.parse

import kb
import placement
import reading

# Values a person must replace; note-merge refuses to import while any is left.
PLACEHOLDERS = ("NEW-DOMAIN", "NEW-TOPIC", "ONE PARAGRAPH")

LABELS = {
    "EXTEND": "add to an existing note",
    "FILE": "new file in an existing topic",
    "TOPIC": "new topic in an existing domain",
    "DOMAIN": "new domain",
}


# Notes in other text formats: placed like Markdown, converted before import.
TEXT = (".org", ".tex", ".txt", ".rst")


def as_markdown(path):
    """A Markdown view of an Org, LaTeX or plain-text note, used only to place it."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    kind = path.suffix.lower()
    title, out, drawer = "", [], False
    for line in text.splitlines():
        if kind == ".org":
            if drawer:
                drawer = not re.match(r"\s*:END:\s*$", line)
                continue
            if re.match(r"\s*:PROPERTIES:\s*$", line):
                drawer = True
                continue
            m = re.match(r"(?i)#\+title:\s*(.*)", line)
            if m:
                title = m.group(1).strip()
                continue
            if re.match(r"(?i)\s*#\+(begin|end)_src", line):
                out.append("```")
                continue
            if re.match(r"\s*#\+", line):
                continue
            m = re.match(r"(\*+)\s+(.*?)\s*$", line)
            if m:
                out.append("#" * min(len(m.group(1)) + 1, 6) + " " + m.group(2))
                continue
            line = re.sub(r"\[\[([^\]]*)\](?:\[([^\]]*)\])?\]", lambda m: m.group(2) or m.group(1), line)
        elif kind == ".tex":
            m = re.match(r"\s*\\title\{(.*)\}", line)
            if m:
                title = m.group(1).strip()
                continue
            m = re.match(r"\s*\\((?:sub)*)section\*?\{(.*)\}", line)
            if m:
                out.append("#" * min(2 + len(m.group(1)) // 3, 6) + " " + m.group(2).strip())
                continue
        out.append(line)
    return f"# {title or path.stem}\n\n" + "\n".join(out) + "\n"


def units(inventory):
    """Pending notes grouped by language pair, each with the attachments it links.

    Returns the groups, attachments no note links, and the parsed notes, which
    include a Markdown view of notes written in Org, LaTeX or plain text.
    """
    notes = {p: d for p, d in inventory.pending.items() if d is not None}
    assets = set()
    for p, d in inventory.pending.items():
        text = as_markdown(p) if d is None and p.suffix.lower() in TEXT else None
        if text is None and d is None:
            assets.add(p)
        elif text is not None:
            notes[p] = kb.Doc(p.relative_to(inventory.root).with_suffix(".md").as_posix(), text)
    by_name = {}
    for p in assets:
        by_name.setdefault(p.name.casefold(), []).append(p)
    groups = {}
    for path in sorted(notes):
        doc = notes[path]
        key = (path.parent, doc.stem.casefold()) if doc.stem else (path, None)
        groups.setdefault(key, []).append(path)
    out, used = [], set()
    for paths in groups.values():
        paths.sort(key=lambda p: (notes[p].lang != "EN", p.name))
        linked = []
        for p in paths:
            for link in notes[p].links:
                if not link.target:
                    continue
                target = urllib.parse.unquote(link.target)
                hit = (p.parent / target).resolve()
                hits = [hit] if hit in assets else by_name.get(Path(target).name.casefold(), [])
                if len(hits) == 1 and hits[0] not in linked:
                    linked.append(hits[0])
        used.update(linked)
        out.append((paths, linked))
    return out, sorted(assets - used), notes


def short_title(text):
    """A short topic name from a note title: its subject words, at most three."""
    kept = [w for w in re.findall(r"[\w+#.-]+", text)
            if w.casefold() not in placement.STOP and w.casefold() not in placement.GENERIC]
    words = kept[:3] or text.split()[:3]
    title = " ".join(words)
    return title[:1].upper() + title[1:]


def shown(path, root):
    """A path to type in the shell: relative to the current folder when possible."""
    try:
        return os.path.relpath(path, Path.cwd()) if Path.cwd() in path.parents else str(path)
    except ValueError:
        return str(path)


def trust(s):
    c = s["confidence"]
    if not c:
        return "  [confidence unknown: too few similar cases in the vault]"
    return f"  [{c['level']} confidence: {c['rate']:.0%} of {c['of']} similar test placements right]"


def run(vault, inventory, plan_path=None, slug=None):
    if inventory is None or not inventory.pending:
        return
    place = placement.Placement(vault)
    codes = reading.codes(vault) if reading.enabled(vault) else {}
    titles = {posixpath.dirname(r): kb.note_title(d) for r, d in vault.docs.items() if d.name == "index"}

    def topic_label(folder):
        code = codes.get(posixpath.join(folder, "index.md"), "")
        title = reading.bare(titles.get(folder, folder))
        return f"{code} {title}".strip()

    def note_label(rel):
        return f"{codes.get(rel, '')} {rel}".strip()

    groups, loose, docs = units(inventory)
    plan = []
    e = place.samples.get("evaluation") or {}
    if e:
        print(f"\nTested on this vault ({e['notes']} notes, retested when notes change): each note is placed "
              f"twice as if new, once with its topic present (found {e['own_topic']:.0%}) and once with its "
              f"topic removed (new topic proposed {e['new_topic']:.0%}). Confidence below is the share of "
              "the most similar test placements that were right. Read the closest notes before deciding.")
    print()
    for paths, linked in groups:
        doc = docs[paths[0]]
        s = place.suggest(doc)
        # Org, LaTeX and text notes are rewritten as Markdown before import.
        convert = [p for p in paths if p.suffix.lower() in TEXT]
        markdown = {}
        if convert:
            folder = Path(plan_path).expanduser().absolute().parent if plan_path else Path("$WORK")
            markdown = {p: folder / (slug(p.stem) if slug else p.stem.lower()) for p in convert}
            markdown = {p: m.with_name(m.name + ".md") for p, m in markdown.items()}
        names = ", ".join(p.relative_to(inventory.root).as_posix() for p in paths)
        print(f"PLACE {names}" + (f"  (+ {len(linked)} linked files)" if linked else ""))
        action = s["action"]
        sources = [shlex.quote(str(markdown[p])) if p in markdown else shlex.quote(shown(p, vault.root))
                   for p in paths + linked]
        sources = [s.replace("'$WORK", '"$WORK').replace(".md'", '.md"') if "$WORK" in s else s for s in sources]
        root_arg = [] if str(vault.root) == kb.DEFAULT_ROOT else ["--root", shlex.quote(str(vault.root))]
        title = kb.strip_md_inline(str(doc.fm.get("title") or placement.title_of(doc) or paths[0].stem))
        entry = None
        if action == "EXTEND":
            rel = s["target"]
            twin = rel[:-6] + "_zh.md" if rel.endswith("_en.md") else None
            near = "; ".join(f"§{t} ({v:.2f})" for v, t in s["sections"])
            print(f"  -> EXTEND {note_label(rel)}" + (" and its translation" if twin in vault.docs else "")
                  + f"{trust(s)}")
            print(f"     closest sections: {near}")
        elif action == "FILE":
            print(f"  -> FILE   in {s['topic']} ({topic_label(s['topic'])})"
                  + (f", after {note_label(s['after'])}" if s["after"] else "") + f"{trust(s)}")
            after = Path(s["after"]).stem if s["after"] else ""
            cmd = ["python3", "tools/note-merge.py", *sources, "--topic", s["topic"].split("/")[-1]]
            if after:
                cmd += ["--after", after]
            entry = dict(topic=s["topic"], after=after)
        elif action == "TOPIC":
            name = short_title(title)
            folder = f"{s['domain']}/{slug(name)}" if slug else s["domain"] + "/" + PLACEHOLDERS[1]
            print(f"  -> TOPIC  new topic in {s['domain']} ({topic_label(s['domain'])}): {folder}{trust(s)}")
            cmd = ["python3", "tools/note-merge.py", *sources, "--topic", folder,
                   "--title", shlex.quote(name), "--intro", shlex.quote(PLACEHOLDERS[2])]
            entry = dict(topic=folder, title=name, intro=PLACEHOLDERS[2])
        else:
            name = short_title(title)
            topic = slug(name) if slug else PLACEHOLDERS[1]
            folder = f"{PLACEHOLDERS[0]}/{topic}"
            print(f"  -> DOMAIN new domain: {folder} (replace {PLACEHOLDERS[0]} with a broad, lasting area)"
                  f"{trust(s)}")
            cmd = ["python3", "tools/note-merge.py", *sources, "--topic", folder,
                   "--title", shlex.quote(name), "--intro", shlex.quote(PLACEHOLDERS[2]),
                   "--domain-title", shlex.quote(PLACEHOLDERS[0]), "--domain-intro", shlex.quote(PLACEHOLDERS[2])]
            entry = dict(topic=folder, title=name, intro=PLACEHOLDERS[2],
                         domain_title=PLACEHOLDERS[0], domain_intro=PLACEHOLDERS[2])
        print(f"     why: {'; '.join(s['reasons'])}")
        for alt, where in s["alternatives"]:
            if alt == "EXTEND":
                print(f"     or EXTEND {note_label(where)}")
            elif alt == "FILE":
                print(f"     or FILE in {where} ({topic_label(where)})")
            elif alt == "TOPIC":
                print(f"     or TOPIC in {where} ({topic_label(where)})")
            else:
                print("     or DOMAIN: a new domain")
        close = " · ".join(f"{note_label(r)} {v:.2f}" for r, v in s["notes"])
        print(f"     closest notes: {close}")
        if s["shared"]:
            print(f"     shared words: {', '.join(s['shared'])}")
        if action == "EXTEND":
            files = [rel] + ([twin] if twin in vault.docs else [])
            # A single source covers both languages; a pair maps language to language.
            pairs = []
            for p in paths:
                lang = docs[p].lang
                targets = files if len(paths) == 1 else [f for f in files if vault.docs[f].lang == lang] or files
                pairs += [(p.relative_to(inventory.root).as_posix(), f) for f in targets]
            records = " ".join(f"--record {shlex.quote(a)} {shlex.quote(b)}" for a, b in pairs)
            print("     then: integrate only what is new into both languages; if sections were added,")
            root = "".join(f"{x} " for x in root_arg)
            print(f"           python3 tools/kb-note/scripts/kb.py {root}renumber {' '.join(map(shlex.quote, files))} --apply")
            print(f"           python3 tools/note-merge.py {root}{records} --apply")
            print("           (then check the inbox again; the note shows as MERGED)")
        else:
            for p in convert:
                print(f"     convert: {p.name} is not Markdown. Write it in the kb-note style as {markdown[p]}"
                      " (outside the vault), keeping the source in the inbox.")
            print("     run:  " + " ".join(cmd[:2] + root_arg + cmd[2:]))
            if convert:
                root = "".join(f"{x} " for x in root_arg)
                records = " ".join(f"--record {shlex.quote(p.relative_to(inventory.root).as_posix())} DESTINATION.md"
                                   for p in convert)
                print(f"     then: python3 tools/note-merge.py {root}{records} --apply"
                      "  (DESTINATION.md is the imported page; the inbox then shows the source as MERGED)")
            entry["sources"] = [str(markdown.get(p, p)) for p in paths + linked]
            plan.append(entry)
        print()
    for path in loose:
        print(f"ATTACH {path.relative_to(inventory.root).as_posix()}: no note links it; "
              "place it with the note that explains it")
    if plan_path:
        target = Path(plan_path).expanduser().absolute()
        if target == vault.root or vault.root in target.parents:
            raise ValueError("Write the plan outside the vault, for example in a temporary folder.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Draft plan: {target} ({len(plan)} batches). Replace every {', '.join(PLACEHOLDERS)}, "
              "review titles, then run note-merge.py --plan.")
