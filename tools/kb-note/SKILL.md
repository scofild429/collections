---
name: kb-note
description: Write or restyle Quartz notes using the collection's house style, including bilingual pairs, reading order, I / I-A / I-A-01 reading codes on titles and internal links, numbered sections and folder indexes. Use for /kb-note, requests to save a conversation as notes, improve existing notes or explain the note format. Route incoming files and content/tmp to note-merge.
---

# Write and restyle Quartz notes

Use the `content` folder of this Quartz checkout (set `KB_ROOT` to override). Use
exactly three lowercase levels: `domain/topic/file`. A domain is a broad, stable
area, a topic is one subject inside it and each file covers one aspect of that
topic. Only indexes live above the third level, and there is no fourth level: when
a subject grows, split it into another topic of the same domain. Quartz 5 uses `markdownLinkResolution: shortest`,
so every file name except `index.md` must be unique across the collection. Each
topic folder also has a unique name. The unpublished `content/tmp/` inbox is
excluded from this structure.

Run `python3 <skill directory>/scripts/kb.py`, called `kb` below. Use `kb -h` for
options. Choose the workflow from the user's request.

- **Explain the style** — read the [house style](references/style.md) and
  [templates](references/templates.md). Show an example without editing files.
- **Restyle existing notes** — read the originals, both translations if present,
  the topic index and a neighboring note. Preserve facts, examples, diagrams,
  source links, custom metadata and working section links. Use steps 2, 5–8 below.
  Update only the requested material and its affected links.
- **Merge incoming notes** — use [note-merge](../note-merge/SKILL.md). Its
  duplicate check comes before editing. Follow the style and templates here
  for new material without repeating the conversation planning workflow.
- **Save a conversation** — use the workflow below to write a bilingual pair.

Before writing, read the style and templates and check one neighboring note to see
how the conventions apply. Lead with the reader's question and the useful answer.

If the user passed arguments, treat them as a hint (a topic, a target folder, or "no plan"
to skip the approval step).

The vault is usually outside the current project. If reading or writing there is refused,
ask the user to run `/add-dir ~/Dropbox/quartz` (or add it to `permissions.additionalDirectories`
in `~/.claude/settings.json`) and continue.

## Conversation workflow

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

Take a snapshot before editing. Later, `kb check --baseline` reports new
problems and flags content that may have disappeared.

### 3. Find the best place for each topic

```bash
kb map                                  # ordered folders, notes and attachments
kb map --folder systems/linux-shell --sections  # one topic with H2 sections
kb find inotify "file watcher" xattr    # which notes/sections already talk about this
```

Find the most specific existing home for the material.

1. If a note already covers the question, extend the relevant section or add a new one.
2. If the topic exists and the new aspect deserves its own page, add a note pair there.
3. Otherwise, add a unique topic folder under the closest domain. Add a domain
   only for a new broad area. Create the index of each new folder and link it
   from the level above.

Each note should answer a question a reader would look up on its own. For explanations
that already exist, write a sentence and link to the relevant section, for example
`[[network-overview_en#3. One request, end to end|IV-A-01 one website request]]`.

Choose descriptive lowercase names following the topic's convention (`ceph-`, `linux-`,
`k8s-`, `ubuntu-`, `hpc-`, `freeipa-` …) and confirm they are free.

```bash
kb name linux-quartz-serve-rebuild-loop quartz-watch-loop.svg
```

### 4. Show the plan, then wait

Before writing, show a short table and ask for OK (skip only if the user said not to ask):

| Topic | Action                          | File(s)                                          | Where        |
| ----- | ------------------------------- | ------------------------------------------------ | ------------ |
| …     | new note / extend / restructure | `domain/topic/name_en.md` + `name_zh.md`         | §3, new §5 … |

Also list: index.md and Overview notes to update, images to add or edit, notes whose
links must change. Mention any existing content you plan to remove and why.

### 5. Write the English note, then the Chinese note

- Write English in the [voice](references/style.md#5-writing-english) of the style
  guide: plain words a reader with no IT background can follow, "you" and
  contractions, each term explained where it first matters, no AI or lecture tone.
  Plain wording never changes the facts.
- Follow `references/style.md`. Use the frontmatter `title`, language and topic
  links, a short intro, numbered `## N.` sections and `### N.M` subsections. Quartz
  renders the title as an H1. Avoid repeating it at the top of the Markdown body.
- Keep the title short enough for one line in the Explorer: 28 characters with
  its code, such as `VII-E-05 Dropbox Ignore Flag`. Put the details in the
  introduction and the index description.
- Use tables for comparisons, Mermaid for flows and a language for fenced code blocks.
- In theory notes, show where key formulas come from: a short derivation in labelled
  steps beside the result, enough to follow the argument without a full proof
  ([style](references/style.md#5-writing-english)).
- Keep every fact, command, link and image when restructuring a note. Review the
  actual diff as well as running the checks in step 7.
- After renaming a heading, fix inbound links in both languages.
- For a bilingual pair, write `name_zh.md` as a faithful translation with the same section order, images
  and code. Translate comments, use `_zh` targets and Chinese heading text in links,
  and set `unlisted: true` in the Chinese frontmatter. Write it in the plain Chinese
  [voice](references/style.md#6-writing-chinese): the same facts, explanations and
  comparisons as the English, in short natural sentences with 你, without translation-ese.

**Images.** Copy new images into the note's folder with a unique, descriptive name (check
with `kb name`); prefer SVG. Embed each image in the note that explains it, and refer to its
panels or steps in the text ("diagram panel ②", "step 3 in the figure"). Edit the text inside
an image only when it is outdated or names a file that was deleted or renamed (`kb check`
reports such names as `image-stale-name`). SVG text can be edited in place; do not edit
PNG/JPG — say what is outdated in the caption and tell the user. If a reported name is only an
example in the picture, not a vault file, add `<!-- kb-ignore: NAME -->` to the SVG instead.

### 6. Update indexes and overviews

- Follow [the index style](references/style.md#12-indexmd). Use one short introduction
  and one continuous list in each index. Each row has the form
  `- **[[name_en|III-B-01 Title]]** — What the reader learns.`
  Place prerequisites before examples, then practice, troubleshooting and references
  where applicable. Put related links in the description they help explain.
- The first bold link gives a direct child its place. Give each folder, standalone
  note, English note and attachment one row in the parent index. Place a Chinese
  entry point beside its English counterpart. Keep additional links out of the
  main sequence.
- Codes follow the three levels: Roman numerals for domains in home-page order
  (`III`), the domain plus a letter for topics (`III-B`) and the topic plus a
  two-digit number for files (`III-B-01`). Both languages share one file number.
  Prefix the title and all internal links with the destination code and a space,
  including switch links, references to the same page and attachments. Links to
  the home page carry no code. Use `kb order` to calculate the codes after
  placing the rows.
- If an overview maps these notes, update it in both languages. It may live in a
  neighboring topic, especially when it covers an entire handbook.
- Every folder needs a short introductory paragraph and links to its direct children.
  Register each new folder in its parent. Update `content/index.md` for new domains.

### 7. Check, fix, repeat

```bash
kb order
kb order --apply
kb check --style --baseline
```

Preview the list changes first. `kb order --apply` refreshes titles and labels
in the affected pages, including inbound links from outside the edited topic.
The source of the numbering is the row order in each index.

Repeat until it prints `RESULT: PASS`.

- Review the style warnings for changed files, especially duplicated titles,
  missing introductions, navigation and subsection numbering. Preserve a linked
  heading until the incoming links are updated. After inserting or moving sections,
  run `kb renumber NOTE_en.md NOTE_zh.md` and then `--apply`. It numbers `##`/`###`
  by position and rewrites every link to a renamed heading. Fix the plain `§N`
  references it lists by hand.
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

- Keep ordinary note edits in the published topic folders. Leave `quartz/`,
  `quartz.config.yaml`, `node_modules/` and `public/` alone during note editing.
  Do not list or link inbox files in the collection.
- Use `[[name_en|III-B-01 Readable title]]` and `[[name_en#3. Heading text|III-B-01 Title §3]]`
  with the displayed heading text. Escape the pipe in tables as `[[name_en\|III-B-01 Title]]`.
  Give indexes their full path, as in `[[infrastructure/helm/index|III-D Helm]]`.
- Write the code as plain text before the name. Square brackets such as `[III-B-01]`
  end a Quartz wiki link label early and break the link.
- EN notes link to EN notes, ZH notes to ZH notes; only the language line crosses over.
- Commands must be copy-pasteable; placeholders in UPPERCASE (`PATH`, `HOST`).
- Do not invent sources. Cite what was actually used.
