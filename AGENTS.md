# Working with the Quartz notes

- For requests to write, organize or restyle notes, use [kb-note](tools/kb-note/SKILL.md).
- Keep each published index to one short introduction and one reading list. Put
  related links beside the step they help explain. Follow the [reading order
  conventions](tools/kb-note/references/style.md#12-indexmd) for titles and all
  internal links, including translations and sections. After manual changes,
  run `python3 tools/kb-note/scripts/kb.py order --apply` and check the result.
- For requests to merge files, process `content/tmp` or check what has already been
  imported, use [note-merge](tools/note-merge/SKILL.md). Plain-language requests
  work in English or Chinese. A check is read-only. For a merge, compare first,
  integrate only new material and report existing destinations.
- `content/tmp/` is an unpublished inbox. Keep sources intact and out of the
  published indexes. Leave Git staging, commits and publication to the user
  unless explicitly requested.
