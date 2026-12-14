"""Number the sections of notes and keep every link to them working.

House style numbers H2 headings `## 1. Title` and H3 headings `### 1.1 Title`.
After a section is inserted, removed or moved, or when an imported note has no
numbers yet, `renumber` gives each heading its position and rewrites every
link that pointed at a renamed heading: inside the note and in all other
notes. Only headings, and link fragments that named them, change.
"""

import re
import urllib.parse

import kb

NUMBER = re.compile(r"^\d+(?:\.\d+)*\.?\s+")
HEADING = re.compile(r"^(#{2,3})(\s+)(.*?)\s*$")


def numbered(doc):
    """The note's text with H2 and H3 headings numbered by position."""
    lines = doc.lines.copy()
    section = subsection = 0
    for line, level, _, _ in doc.headings:
        if level not in (2, 3):
            continue
        raw = lines[line - 1]
        m = HEADING.match(raw)
        if not m:
            continue
        title = NUMBER.sub("", m[3])
        if level == 2:
            section += 1
            subsection = 0
            number = f"{section}."
        elif section:
            subsection += 1
            number = f"{section}.{subsection}"
        else:
            continue  # an H3 before the first H2 has no number to take
        lines[line - 1] = f"{m[1]} {number} {title}"
    return "\n".join(lines)


def renumber(vault, rels):
    """Return {rel: new text} for the notes and for every note linking to them."""
    renamed = {}  # rel -> {old slug: new heading text}
    texts = {}
    for rel in rels:
        doc = vault.docs[rel]
        text = numbered(doc)
        if text == doc.text:
            continue
        new = kb.Doc(rel, text)
        if len(new.headings) != len(doc.headings):
            raise ValueError(f"{rel}: headings changed while numbering")
        texts[rel] = text
        renamed[rel] = {old[3]: cur[2] for old, cur in zip(doc.headings, new.headings) if old[3] != cur[3]}
    if not renamed:
        return {}
    for rel, doc in vault.docs.items():
        doc = kb.Doc(rel, texts[rel]) if rel in texts else doc
        lines = doc.lines.copy()
        changed = False
        for link in sorted(doc.links, key=lambda x: (x.line, x.start), reverse=True):
            if not link.anchor or link.anchor.startswith("^"):
                continue
            dest = rel if not link.target else vault.resolve(link.target, rel)[0]
            names = renamed.get(dest)
            if not names:
                continue
            fragment = urllib.parse.unquote(link.anchor).strip()
            new = names.get(kb.heading_slug(fragment))
            if new is None:
                continue
            line = lines[link.line - 1]
            start = link.end + 1  # just after "#"
            end = line.find(link.anchor, start)
            if line[start - 1] != "#" or end < 0:
                raise ValueError(f"{rel}:{link.line}: cannot safely rewrite {link.raw!r}")
            if fragment == kb.heading_slug(fragment) and " " not in fragment:
                replacement = kb.heading_slug(new)  # a link written as a slug
            elif "%" in link.anchor:
                replacement = urllib.parse.quote(new)
            else:
                replacement = new
            if link.kind == "wiki" and line.lstrip().startswith("|"):
                replacement = replacement.replace("|", r"\|")
            lines[link.line - 1] = line[:end] + replacement + line[end + len(link.anchor):]
            changed = True
        if changed:
            texts[rel] = "\n".join(lines)
    return texts
