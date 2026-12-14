# Quartz notes

Use [kb-note](SKILL.md) to write or restyle notes. Use
[note-merge](../note-merge/SKILL.md) to integrate files you already have.
The helpers use Python 3.10+ and its standard library. Run the examples from
the Quartz repository root.

## Ask in natural language

Put files or folders in `content/tmp/` and ask your coding assistant in this project.
On a fresh checkout, create the ignored folder with `mkdir -p content/tmp` if needed.

- “Merge everything in `content/tmp`. Tell me which notes were already covered.”
- “Check the inbox for duplicates without changing anything.”
- “把暂存区里的笔记合并到知识库，已有的内容告诉我位置就好。”
- “Restyle my Ceph runbook using kb-note. Keep the commands and examples intact.”
- “Put the new Docker lab after the image guide and update the reading order.”

In Claude Code you can also invoke `/note-merge` or `/kb-note`. The merge skill
reads the sources, finds the right topics, updates existing explanations with new
details and creates pages for genuinely new subjects. It checks both languages
and keeps original inputs in place. If everything is covered, it reports where the
material lives without rewriting the notes.

Git, Quartz and the published-note checker exclude `content/tmp/`. The folder
can still sync through Dropbox. Keep sensitive material out of a public collection.

For a read-only comparison from the terminal, run
`python3 tools/note-merge.py --scan`. The helper compares file contents and notes
with their generated navigation removed. It reports `MERGED`, `COPY`, `REVIEW` and
`NEW`. `HOLD` and `SKIP` identify excluded files and files that need attention.
The assistant checks the meaning of new or overlapping prose. When a merge
rewrites or combines material, the assistant can record the verified source and
destination paths and their hashes in `.quartz-cache/`. The record contains no
note text. A change to the source or published content triggers a fresh comparison.
Refreshing only the destination codes keeps the match. If the cache is
absent the skill can still compare the notes directly.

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

## Reading order

Follow the bold links from top to bottom. In `III.B.01`, `III` means Infrastructure,
`B` means Docker and `01` is the first file. Each language version uses the same
position. Links to a section carry the code of the file that contains it.

| What the reader sees                      | Destination                                    |
| ----------------------------------------- | ---------------------------------------------- |
| `III.–.– Infrastructure`                  | A domain in home-page order                    |
| `III.B–D.– Containers`                    | A subject spanning Docker, Kubernetes and Helm |
| `III.B.00 Docker`                         | A topic index                                  |
| `III.B.01 Docker Images and Dockerfiles`  | The first reading in Docker                    |
| `III.C.01 Kubernetes and Docker Overview` | The first reading in Kubernetes                |

The indexes determine the order. The first bold link on each line gives a direct
child its place. Links in the description point to prerequisites, translations,
examples or follow-up reading. They display the destination's position without
taking another place in the list. Keep the introduction free of links, and give
each attachment its own row beside the note that uses it.

To change the order, move complete rows in the appropriate `index.md`. Keep
`reading_order: domain-topic-file` on the home page and `cssclasses: [reading-index]`
on each index. The class hides Quartz's extra folder listing. Preview, apply and
check the result from the repository root.

```bash
python3 tools/kb-note/scripts/kb.py order
python3 tools/kb-note/scripts/kb.py order --apply
python3 tools/kb-note/scripts/kb.py check --style --all
```

This refreshes titles and internal link text across the collection. Paths,
permalinks, heading targets, external URLs and code examples stay in place.
See the [index template](references/templates.md#topic-index--indexmd) for new rows.

## Import files

The commands below are optional for manual imports. Use an existing topic name,
or specify all three levels to add a topic. Preview checks a temporary copy.
Repeat the command with `--apply` to write the changes.

```bash
python3 tools/note-merge.py content/tmp/ceph-lab --topic ceph
python3 tools/note-merge.py content/tmp/ceph-lab --topic ceph --apply
```

With no source arguments the helper scans all of `content/tmp/`. Subfolders named
for an existing topic can be placed automatically. If all the pending files belong
in the same topic, use `--topic ceph`. For loose notes or overlapping text, ask
the skill to choose the right destination. `tools/kb-merge.py` remains compatible.

The importer appends new files in the supplied order. Use `--after` with an
existing file stem to place a batch just after a prerequisite. Use `--after @start`
to put an overview first. In a JSON plan the corresponding field is `"after"`.
For a directory the importer places each referenced attachment after the first
reading that uses it, then appends any remaining attachments. Review the proposed
order and move complete rows as needed.

```bash
python3 tools/note-merge.py ~/notes/maintenance.md --topic ceph --after ceph-cluster-operations_en
```

For a new topic, provide the title you want readers to see and a short introduction.
Missing parent indexes and their links are created automatically. Use `--related`
for a link beside the last new reading. Repeat it for more links.

```bash
python3 tools/note-merge.py ~/notes/go \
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
- The importer calculates positions from the proposed lists, refreshes all affected
  links and validates the whole collection before writing. A new topic can change
  the letters used by later subjects. Review the `REFRESH` lines in the preview.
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
python3 tools/note-merge.py --plan ~/notes/topics.json
python3 tools/note-merge.py --plan ~/notes/topics.json --apply
```

Use `--root PATH` or set `KB_ROOT` to work on another content directory. For `kb.py`,
put `--root` before the subcommand. For a list of options run `python3 tools/note-merge.py --help`.

## Check the collection

```bash
python3 tools/kb-note/scripts/kb.py snapshot  # before editing
python3 tools/kb-note/scripts/kb.py check --style --all
python3 tools/kb-note/scripts/kb.py check --baseline
```

The checker validates depth, unique topic names, reading lists and codes, index introductions and navigation,
language pairs, attachments, local targets and heading fragments. Add `--style` to
review file naming, repeated titles, navigation order, introductions and section
numbering without rewriting the notes. The optional snapshot
compares code, inline examples, URLs, numbers, image references and asset hashes.
It is a diagnostic aid. Keep the source files when reorganizing prose.

Quartz can change a heading during rendering. After a build, check the actual HTML,
redirects, rendered link labels and copied attachments. The site check also follows article links from the
home page to make sure every note and attachment can be found without the sidebar.

```bash
npx quartz build
python3 tools/kb-note/scripts/kb.py check --site public
python3 -B -m unittest discover -s tools/kb-note/tests
```

## Using the skills from other projects

The project links both skills under `.claude/skills/`. For optional access from other
Claude Code projects, link the skills once on each machine if they are absent.

```bash
mkdir -p ~/.claude/skills
ln -s ~/Dropbox/quartz/tools/kb-note ~/.claude/skills/kb-note
ln -s ~/Dropbox/quartz/tools/note-merge ~/.claude/skills/note-merge
```

To grant access from another project for one session, use `/add-dir ~/Dropbox/quartz`.
For persistent access, add the vault to `~/.claude/settings.json`.

```json
{ "permissions": { "additionalDirectories": ["~/Dropbox/quartz"] } }
```

See [the workflow](SKILL.md), [house style](references/style.md) and
[templates](references/templates.md) for writing new English and Chinese notes.
