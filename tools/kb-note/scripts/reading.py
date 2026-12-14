"""Derive navigation from the reading lists. Paths and fragments are never codes."""

from collections import defaultdict
import posixpath
import re

SCHEME = "domain-topic-file"
HOME = "index.md"
# content/DOMAIN/TOPIC/FILE: exactly two folder levels, then the files of one
# topic. This is the only supported layout; deeper folders are errors.
DEPTH = 2
# A code names a domain (IV), a topic (IV-B) or a file (IV-B-07).
# Domains run from I to XXXIX. Words such as "CI-CD" or "C Language" are not codes.
ROMAN = r"(?=[IVX])X{0,3}(?:IX|IV|V?I{0,3})"
MAX_DOMAINS = 39
NEW = rf"{ROMAN}-[A-Z]{{1,3}}(?:-[0-9]{{2,}})?"
PREFIX = re.compile(rf"^{NEW}[ \t]+")
# A bare Roman numeral is only a code on a domain title or a link to a domain.
DOMAIN = re.compile(rf"^{ROMAN}[ \t]+")
TITLE = re.compile(r"""^(['"]?title['"]?\s*:\s*['"]?)(.*)$""")
ROW = "- **"


def enabled(vault):
    home = vault.docs.get(HOME)
    return home is not None and home.fm.get("reading_order") == SCHEME


def bare(text, domain=False):
    """Only remove generated prefixes at the beginning of a title or a label."""
    while match := PREFIX.match(text):
        text = text[match.end():]
    if domain and (match := DOMAIN.match(text)):
        text = text[match.end():]
    return text


def is_domain(rel):
    """The index of a first-level folder, such as networking/index.md."""
    return rel is not None and rel.count("/") == 1 and rel.endswith("/" + HOME)


def _domain_target(target):
    """Recognize a domain index from a link alone, for the comparison form."""
    return bool(re.fullmatch(r"/?[^/#.]+/(?:index(?:\.md)?)?", target.strip()))


def roman(n):
    value = ""
    for width, symbol in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"),
                          (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"),
                          (5, "V"), (4, "IV"), (1, "I")):
        count, n = divmod(n, width)
        value += symbol * count
    return value


def letter(n):
    value = ""
    while n:
        n, remainder = divmod(n - 1, 26)
        value = chr(65 + remainder) + value
    return value


def destination(vault, doc, link):
    rel, _ = vault.resolve(link.target, doc.rel)
    return rel + HOME if rel and rel.endswith("/") else rel


def primary_links(doc):
    """Only a direct child in the first bold link occupies a reading position."""
    return [link for link in doc.links
            if link.opening == len(ROW) and doc.lines[link.line - 1].startswith(ROW)
            and not link.embed and link.kind != "ref"]


def _children(vault):
    expected = defaultdict(set)
    for rel in vault.files:
        if rel == HOME or rel.endswith("_zh.md"):
            continue
        folder, name = posixpath.split(rel)
        if name == HOME:
            folder = posixpath.dirname(folder)
        expected[posixpath.join(folder, HOME)].add(rel)

    lists = {}
    for rel, doc in vault.docs.items():
        if doc.name != "index":
            continue
        rows = {link.line: link for link in primary_links(doc)}
        seen = []
        first = min(rows, default=len(doc.lines) + 1)
        intro = "\n".join(doc.lines[doc.body_start:first - 1]).strip()
        if (not intro or "\n\n" in intro or doc.headings
                or any(link.line < first for link in doc.links)):
            raise ValueError(f"{rel}: use one brief introduction followed by one list. "
                             "Place extra links in the relevant description.")
        for line, text in enumerate(doc.lines[first - 1:], first):
            if not text.strip():
                continue
            link = rows.get(line)
            if not link or link.anchor is not None or not re.search(r"\*\* — \S", text):
                raise ValueError(f"{rel}:{line}: expected '- **link** — description' in reading order")
            if link.kind != "html" and not text[link.opening + len(link.raw):].startswith("** — "):
                raise ValueError(f"{rel}:{line}: bold just the first link, followed by a description")
            child = destination(vault, doc, link)
            if child not in expected[rel]:
                raise ValueError(f"{rel}:{line}: {link.target!r} is not a direct child. "
                                 "Put cross-references after the main link.")
            if rel.count("/") < DEPTH and not child.endswith("/index.md"):
                raise ValueError(f"{rel}:{line}: put files inside a domain/topic folder")
            if child in seen:
                raise ValueError(f"{rel}:{line}: repeated entry for {child}")
            seen.append(child)
        if missing := expected[rel].difference(seen):
            raise ValueError(f"{rel}: missing reading entries for " + ", ".join(sorted(missing)))
        if not seen and rel != HOME:
            raise ValueError(f"{rel}: empty reading list")
        lists[rel] = seen
    if missing := (set(expected) | {HOME}) - set(lists):
        raise ValueError("Missing indexes: " + ", ".join(sorted(missing)))
    return lists


def codes(vault):
    """Number domains (IV), topics within a domain (IV-B) and files within a topic
    (IV-B-07). A translation shares the code of its English partner."""
    lists = _children(vault)
    if len(lists[HOME]) > MAX_DOMAINS:
        raise ValueError(f"Use at most {MAX_DOMAINS} domains; group related topics instead.")
    result = {HOME: ""}
    for i, domain in enumerate(lists[HOME], 1):
        number = roman(i)
        result[domain] = number
        for j, topic in enumerate(lists[domain], 1):
            prefix = f"{number}-{letter(j)}"
            result[topic] = prefix
            for k, rel in enumerate(lists[topic], 1):
                result[rel] = f"{prefix}-{k:02d}"
                if rel.endswith("_en.md"):
                    result[rel[:-6] + "_zh.md"] = result[rel]
    if missing := set(vault.files) - set(result):
        raise ValueError("Missing reading positions: " + ", ".join(sorted(missing)))
    return result


def prefix_of(code):
    return code + " " if code else ""


def _label(text, prefix, domain=False):
    return prefix + bare(text.lstrip(), domain)


def _alias_edit(doc, link, prefix, domain=False):
    """Return a display-only replacement in the original line, including table pipes."""
    text = doc.lines[link.line - 1]
    left = link.opening
    right = left + len(link.raw)
    if link.kind == "wiki":
        end = right - 2
        pipe = text.find("|", link.end, end)
        separator = r"\|" if text.lstrip().startswith("|") else "|"
        default = link.target
        if link.anchor:
            default += (" > " if default else "") + link.anchor
        if pipe == -1:
            return end, end, separator + prefix + default if prefix else ""
        start = pipe - 1 if text[pipe - 1] == "\\" else pipe
        value = bare(text[pipe + 1:end].lstrip(), domain)
        # Preserve a size suffix on an Obsidian image, including a size-only embed.
        if link.embed and re.fullmatch(r"\d+(?:x\d+)?", value) and prefix:
            value = default + separator + value
        if not prefix and value == default:
            return start, end, ""
        if not prefix and link.embed and value.startswith(default + separator):
            value = value[len(default + separator):]
        return pipe + 1, end, prefix + (value or default)
    if link.kind == "md":
        start = left + int(link.embed) + 1
        end = text.rfind("](", start, link.start)
        if end >= start:
            return start, end, _label(text[start:end], prefix, domain)
    if link.kind == "html":
        end = text.find(">", link.end)
        if end != -1 and link.embed:
            # Image descriptions are alt text. An iframe's accessible name is its title.
            attr = "alt" if re.match("<img\\b", link.raw, re.I) else "title"
            match = re.search(r"\s" + attr + r"""\s*=\s*(["'])(.*?)\1""", text[left:end], re.I)
            if match:
                return left + match.start(2), left + match.end(2), _label(match[2], prefix, domain)
            # Use the same fallback in the comparison form so an imported
            # image without alt text can be recognized on the next scan.
            start = end - 1 if text[end - 1] == "/" else end
            return start, start, f' {attr}="{prefix}{posixpath.basename(link.target)}"'
        if end != -1:
            close = re.search(r"</a\s*>", text[end + 1:], re.I)
            if close:
                start = end + 1
                end = start + close.start()
                return start, end, _label(text[start:end], prefix, domain)
    raise ValueError(f"{doc.rel}:{link.line}: cannot label {link.raw!r} safely")


REFERENCE = re.compile(r"(?<![\\\[])(!?)\[([^\[\]]+)\](?:\[([^\[\]]*)\])?(?![\[(\]])")


def _references(doc, refs, edits):
    """Label the uses of Markdown references, leaving their definitions and IDs intact."""
    for line, text in doc.prose:
        if re.match(r"^ {0,3}\[[^\]]+\]:", text):
            continue
        for match in REFERENCE.finditer(text):
            key = (match[3] or match[2]).strip().casefold()
            if key not in refs:
                continue
            original = doc.lines[line - 1]
            title = original[match.start(2):match.end(2)]
            label = _label(title, *refs[key])
            if match[3] and label == title:
                continue
            # Turn a shortcut or collapsed reference into a full reference so
            # its original key still resolves after the visible label changes.
            new = match[1] + "[" + label + "][" + (match[3] or title) + "]"
            edits[line].append((match.start(), match.end(), new))


def render(doc, vault=None, positions=None):
    """Use parsed offsets to leave URLs, anchors, code, math and prose intact.

    With no positions, return a comparison form for duplicate detection. This
    form is never published. It ignores code changes after a reader reorders a list.
    """
    lines = doc.lines.copy()
    if doc.rel != HOME:
        prefix = prefix_of(positions[doc.rel]) if positions else ""
        for i in range(1, doc.body_start - 1):
            if match := TITLE.match(lines[i]):
                lines[i] = match[1] + prefix + bare(match[2], is_domain(doc.rel))
                break
    edits = defaultdict(list)
    refs = {}
    for link in doc.links:
        prefix = ""
        if positions:
            rel = destination(vault, doc, link)
            if rel not in positions:
                raise ValueError(f"{doc.rel}:{link.line}: no reading position for {link.raw!r}")
            prefix = prefix_of(positions[rel])
            domain = is_domain(rel)
        else:
            domain = _domain_target(link.target)
        if link.kind == "ref":
            key = link.raw.split("]", 1)[0].split("[", 1)[1]
            refs[key.strip().casefold()] = (prefix, domain)
        else:
            edits[link.line].append(_alias_edit(doc, link, prefix, domain))
    if refs:
        _references(doc, refs, edits)
    for line, changes in edits.items():
        text = lines[line - 1]
        previous = len(text)
        for start, end, new in sorted(changes, reverse=True):
            if end > previous:
                raise ValueError(f"{doc.rel}:{line}: overlapping links, check the Markdown")
            text = text[:start] + new + text[end:]
            previous = start
        lines[line - 1] = text
    return "\n".join(lines)


def replacements(vault):
    positions = codes(vault)
    return {rel: new for rel, doc in vault.docs.items()
            if (new := render(doc, vault, positions)) != doc.text}

