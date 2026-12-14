# Quartz notes

Use `/kb-note` in Claude Code to turn a conversation into a pair of notes. Use
[the importer](../kb-merge.py) for files you already have. Both tools use Python 3.10+
and its standard library. Run the examples from the Quartz repository root.

## Where a note belongs

Each note and its attachments live at `content/domain/subject/topic/`. A topic has one
home. Add files for different aspects there, then link to them from other subjects.
For example, the Milvus lab lives in `artificial-intelligence/engineering/vector-databases/`
and the Kubernetes and Helm indexes link to it.

Every folder has an `index.md` with a short introduction and links to its children.
Folder links use paths from `content/`. Notes and assets have unique lowercase names
so Quartz can look them up by name. The frontmatter title is the page heading.

```bash
KB=tools/kb-note/scripts/kb.py
python3 "$KB" map
python3 "$KB" map --folder infrastructure/storage/ceph --sections
python3 "$KB" find cephx keyring
python3 "$KB" name ceph-client-access ceph-client-access.svg
```

## Import files

Preview a folder of material on **one topic**. Use an existing topic name, or specify
all three levels to add a topic. Preview checks a temporary copy. Repeat the command
with `--apply` to write the changes.

```bash
python3 tools/kb-merge.py ~/notes/ceph-lab --topic ceph
python3 tools/kb-merge.py ~/notes/ceph-lab --topic ceph --apply
```

To place a note in a particular group of the existing index, use `--section` with
the heading text, including any number. The importer can extend a subsection or
create a heading if it is missing.

```bash
python3 tools/kb-merge.py ~/notes/maintenance.md --topic ceph --section "Running the cluster"
```

For a new topic, provide the title you want readers to see and a short introduction.
Missing parent indexes and their links are created automatically. Use `--related`
for a link to another topic. Repeat it for more links.

```bash
python3 tools/kb-merge.py ~/notes/go \
  --topic programming/languages/go --title Go \
  --intro "Start with small examples of Go interfaces and error handling." \
  --related rust
```

**What happens during import**

- Files are copied. Source files stay in place. Directories are read recursively and
  flattened into the selected topic. Select the attachments as well as the notes that
  link to them. Review the list before applying it to this published collection.
- Ordinary Markdown files can stand alone. Supply both `_en.md` and `_zh.md` when
  importing a bilingual pair. Older uppercase suffixes work too. The importer adds
  language switches, marks Chinese translations unlisted, and links back to the topic.
- Names are normalized to lowercase. A source `index.md` becomes a separate guide,
  preserving the destination index. The tool updates local wikilinks, Markdown
  destinations, reference definitions and common HTML links. It leaves code examples
  and external URLs alone. A leading title moves into the frontmatter when possible.
  A heading used as a link target stays in the text.
- The tool resolves explicit paths against the inputs or the collection, including
  older paths recorded as `permalink`. If two selected files share a name, give
  each batch its own `prefix` and use paths for links between them.
- Hidden and ignored entries and nested symlinks are skipped and reported. Check that
  the files you select are suitable for publication. The importer rejects common
  private and draft flags. It reads simple frontmatter fields and lists. Review
  unusual YAML, Markdown extensions, embedded HTML and script-generated links manually.
- A repeat import skips identical files. A missing target, conflicting name or invalid
  hierarchy stops the import before writing. Use `--prefix lab` to disambiguate a set
  of files or edit an existing note to combine the material yourself. The tool never
  merges competing prose automatically. It does not stage, commit or publish.

### Several topics in one import

Use a JSON array to plan linked topics together. Paths in `sources` are relative to the
plan file. Save the example beside the `graphs/` and `traversal/` directories.

```json
[
  {
    "sources": ["graphs"],
    "topic": "programming/algorithms/graphs",
    "title": "Graphs",
    "intro": "Represent vertices and edges and compare common storage formats.",
    "related": ["traversal"]
  },
  {
    "sources": ["traversal"],
    "topic": "programming/algorithms/traversal",
    "title": "Graph traversal",
    "intro": "Trace breadth-first and depth-first searches on a small graph."
  }
]
```

```bash
python3 tools/kb-merge.py --plan ~/notes/topics.json
python3 tools/kb-merge.py --plan ~/notes/topics.json --apply
```

Use `--root PATH` or set `KB_ROOT` to work on another content directory. For `kb.py`,
put `--root` before the subcommand. For a list of options run `python3 tools/kb-merge.py --help`.

## Check the collection

```bash
python3 tools/kb-note/scripts/kb.py snapshot  # before editing
python3 tools/kb-note/scripts/kb.py check --all
python3 tools/kb-note/scripts/kb.py check --baseline
```

The checker validates depth, unique topic names, index introductions and navigation,
language pairs, attachments, local targets and heading fragments. The optional snapshot
compares code, inline examples, URLs, numbers, image references and asset hashes.
It is a diagnostic aid. Keep the source files when reorganizing prose.

Quartz can change a heading during rendering. After a build, check the actual HTML,
redirects and copied attachments. The site check also follows article links from the
home page to make sure every note and attachment can be found without the sidebar.

```bash
npx quartz build
python3 tools/kb-note/scripts/kb.py check --site public
python3 -B -m unittest discover -s tools/kb-note/tests
```

## Install the Claude Code skill

The skill lives in the repository so Dropbox and Git can keep it in sync across computers.
Link it once on each machine, then start a new Claude Code session.

```bash
mkdir -p ~/.claude/skills
ln -s ~/Dropbox/quartz/tools/kb-note ~/.claude/skills/kb-note
```

To grant access from another project for one session, use `/add-dir ~/Dropbox/quartz`.
For persistent access, add the vault to `~/.claude/settings.json`.

```json
{ "permissions": { "additionalDirectories": ["~/Dropbox/quartz"] } }
```

See [the workflow](SKILL.md), [house style](references/style.md) and
[templates](references/templates.md) for writing new English and Chinese notes.
