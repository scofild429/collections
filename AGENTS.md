# Working with the Quartz notes

- For requests to write, organize or restyle notes, use [kb-note](tools/kb-note/SKILL.md).
- Use exactly three lowercase levels, `content/domain/topic/file`, with one main
  subject per file. Never add a fourth level; give a growing subject a new topic.
  Titles and internal links start with the destination's reading code:
  `IV` for a domain, `IV-B` for a topic, `IV-B-07` for a file. Keep titles short
  enough for one Explorer line (28 characters with the code).
- Keep each published index to one short introduction and one reading list. Put
  related links beside the step they help explain. Follow the [reading order
  conventions](tools/kb-note/references/style.md#12-indexmd) for titles and all
  internal links, including translations and sections. After manual changes,
  run `python3 tools/kb-note/scripts/kb.py order --apply` and check the result.
- For requests to merge files, process `content/tmp` or check what has already been
  imported, use [note-merge](tools/note-merge/SKILL.md). Plain-language requests
  work in English or Chinese. A check is read-only. For a merge, compare first,
  integrate only new material and report existing destinations. Start from
  `note-merge.py --suggest`, which proposes extending a note, a new file, a new topic
  or a new domain from the current notes, and decide after reading the closest notes.
- `content/tmp/` is an unpublished inbox. Keep sources intact and out of the
  published indexes. Leave Git staging, commits and publication to the user
  unless explicitly requested.
