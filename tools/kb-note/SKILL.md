---
name: kb-note
description: File what was solved or learned in this conversation into the user's Quartz knowledge base (~/Dropbox/quartz/content) as English and Chinese note pairs, organized under a unique domain/subject/topic path, indexed and checked for missing content and broken links. Use for /kb-note or requests to save, summarize or add what we learned to the user's notes, knowledge base, Quartz or Dropbox notes.
---

# Turn what we learned into Quartz notes

The vault is `~/Dropbox/quartz/content` (set `KB_ROOT` to override). Use lowercase
`domain/subject/topic/` folders. Only indexes live above the third level. Quartz 5
uses `markdownLinkResolution: shortest`, so every file name except `index.md` must
be unique across the collection. Each third-level topic also has a unique name.

Run `python3 <skill directory>/scripts/kb.py`, called `kb` below. Use `kb -h` for
options. For existing Markdown files, see the [import workflow](README.md#import-files).
Use a batch plan when importing several topics with links between them.

Before writing, read the [house style](references/style.md) and
[templates](references/templates.md). Check a neighboring note in the target
topic to see how these conventions apply.

If the user passed arguments, treat them as a hint (a topic, a target folder, or "no plan"
to skip the approval step).

The vault is usually outside the current project. If reading or writing there is refused,
ask the user to run `/add-dir ~/Dropbox/quartz` (or add it to `permissions.additionalDirectories`
in `~/.claude/settings.json`) and continue.

## Workflow

### 1. Collect what was learned

From this conversation, list each thing that was actually learned or solved. For each
one, gather:

- the problem or question, the symptom and the exact error text;
- the cause and the explanation (the _why_, not just the fix);
- the commands, configs and code that worked, **exactly as verified**, plus how it was verified;
- pitfalls and dead ends worth warning about (skip other dead ends);
- personal context: this machine, versions, dates → marked **(personal)**;
- sources: URLs and man pages that were used;
- images: files the user attached or named, images made in this session, and images
  already in the target folder that explain the topic.

Do not add facts that were not established in the session. If something is uncertain,
say so in the note or leave it out.

### 2. Snapshot the vault

```bash
kb snapshot
```

Always take a snapshot before editing. Later, `kb check --baseline` reports new
problems and flags content that may have disappeared.

### 3. Find the best place for each topic

```bash
kb map                                  # all folders, their index, every EN note
kb map --folder systems/linux --sections  # one subject with H2 sections and index groups
kb find inotify "file watcher" xattr    # which notes/sections already talk about this
```

Find the most specific existing home for the material.

1. If a note already covers the question, extend the relevant section or add a new one.
2. If the topic exists and the new aspect deserves its own page, add a note pair there.
3. Otherwise, add a unique third-level topic under the closest domain and subject.
   If a parent is also new, create its index and link it from the level above.

Each note should answer a question a reader would look up on its own. For explanations
that already exist, write a sentence and link to the relevant section, for example
`[[other-note_en#3. Heading|…]]`.

Choose descriptive lowercase names following the topic's convention (`ceph-`, `linux-`,
`k8s-`, `ubuntu-`, `hpc-`, `freeipa-` …) and confirm they are free.

```bash
kb name linux-quartz-serve-rebuild-loop quartz-watch-loop.svg
```

### 4. Show the plan, then wait

Before writing, show a short table and ask for OK (skip only if the user said not to ask):

| Topic | Action                          | File(s)                                          | Where        |
| ----- | ------------------------------- | ------------------------------------------------ | ------------ |
| …     | new note / extend / restructure | `domain/subject/topic/name_en.md` + `name_zh.md` | §3, new §5 … |

Also list: index.md and Overview notes to update, images to add or edit, notes whose
links must change. Mention any existing content you plan to remove and why.

### 5. Write the English note, then the Chinese note

- Follow `references/style.md`. Use the frontmatter `title`, language and topic
  links, a short intro, numbered `## N.` sections and `### N.M` subsections. Quartz
  renders the title as an H1. Avoid repeating it at the top of the Markdown body.
- Use tables for comparisons, Mermaid for flows and a language for fenced code blocks.
- Keep every fact, command, link and image when restructuring a note. Review the
  actual diff as well as running the checks in step 7.
- After renaming a heading, fix inbound links in both languages.
- Write `name_zh.md` as a faithful translation with the same section order, images
  and code. Translate comments, use `_zh` targets and Chinese heading text in links,
  and set `unlisted: true` in the Chinese frontmatter.

**Images.** Copy new images into the note's folder with a unique, descriptive name (check
with `kb name`); prefer SVG. Embed each image in the note that explains it, and refer to its
panels or steps in the text ("diagram panel ②", "step 3 in the figure"). Edit the text inside
an image only when it is outdated or names a file that was deleted or renamed (`kb check`
reports such names as `image-stale-name`). SVG text can be edited in place; do not edit
PNG/JPG — say what is outdated in the caption and tell the user. If a reported name is only an
example in the picture, not a vault file, add `<!-- kb-ignore: NAME -->` to the SVG instead.

### 6. Update indexes and overviews

- Add each new English note to its topic's `index.md` with a one-line description
  in the appropriate group. An imported standalone note gets its own entry too.
- If an overview maps these notes, update it in both languages. It may live in a
  neighboring topic, especially when it covers an entire handbook.
- Every folder needs a short introductory paragraph and links to its direct children.
  Register each new folder in its parent. Update `content/index.md` for new domains.

### 7. Check, fix, repeat

```bash
kb check --baseline
```

Repeat until it prints `RESULT: PASS`.

- **NEW ERRORS** — fix all of them (broken links/anchors/images, missing pair, missing
  language line, `unlisted`, duplicate names).
- **NEW WARNS** — fix them, or tell the user why one stays.
- **CONTENT LOST** — every listed item (code line, inline code, URL, number, image) existed
  before and is now in no note of that language. Put it back where it belongs, or — only
  if it is wrong or outdated — list it in the report as removed on purpose, with the reason.
- **HEADINGS NO LONGER PRESENT** — for each one, know where its content went.

Then search once more for duplicated topics: `kb find` the key terms of each new note and
make sure no other note explains the same thing (link instead).

After a build, check the rendered links with `kb check --site public`. To preview
the site, run `cd ~/Dropbox/quartz && npx quartz build --serve`.

### 8. Report

Keep it short:

- notes created and changed (paths), and for each topic where it went;
- index and overview entries added; images added or edited;
- anything removed on purpose and why; warnings that remain;
- `git -C ~/Dropbox/quartz status --short content` — do **not** commit or push unless the
  user asks.

## Rules that are easy to forget

- Never touch `quartz/`, `quartz.config.yaml`, `node_modules/` or `public/`.
- Use `[[name_en|Readable title]]` and `[[name_en#3. Heading text|…]]` with the
  displayed heading text. Escape the pipe inside tables, e.g. `[[name_en\|title]]`.
  Index links need the full path, e.g. `[[infrastructure/containers/helm/index|Helm]]`.
- EN notes link to EN notes, ZH notes to ZH notes; only the language line crosses over.
- Commands must be copy-pasteable; placeholders in UPPERCASE (`PATH`, `HOST`).
- Do not invent sources. Cite what was actually used.
