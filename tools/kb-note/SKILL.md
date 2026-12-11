---
name: kb-note
description: File what was solved or learned in this conversation into the user's Quartz knowledge base (~/Dropbox/quartz/content) as English + Chinese note pairs — one note per topic, placed in the best folder, merged into existing notes instead of duplicating them, listed in index.md, and checked for broken links, anchors, images and lost content. Use when the user runs /kb-note or asks to save, write up, summarize, note down or add what we learned to their notes, knowledge base, Quartz or Dropbox notes.
---

# kb-note: turn what we learned into Quartz notes

**Vault:** `~/Dropbox/quartz/content` (set `KB_ROOT` to override). Quartz 5 with
`markdownLinkResolution: shortest`: a bare link or image name must match exactly one
file in the whole vault, so every file name is unique (except `index.md`).

**Helper:** `python3 <this skill's base directory>/scripts/kb.py` — called `kb` below.
Standard library only; run `kb -h` for options.

**Read before writing:** [references/style.md](references/style.md) (the house style, taken
from the existing notes) and [references/templates.md](references/templates.md) (note, ZH
note and index skeletons). The existing notes are the final authority: when unsure, open a
neighbouring note in the target folder and match it.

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
- the cause and the explanation (the *why*, not just the fix);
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

Always do this before changing any file. `kb check --baseline` later compares against it,
reports only *new* problems (the legacy notes in `AI/` and `Program/` have known issues)
and finds content that disappeared.

### 3. Find the best place for each topic

```bash
kb map                                  # all folders, their index, every EN note
kb map --folder Notes/Linux_Handbook --sections    # one folder with H2 sections and index groups
kb find inotify "file watcher" xattr    # which notes/sections already talk about this
```

Decide per topic, in this order of preference:

1. **An existing note owns the topic** (its title or a section is about it) → extend that
   section or add a section to that note. Never write a second note on the same topic.
2. **A folder fits** → new note pair in that folder.
3. **Nothing fits** → new folder under the closest existing parent (`Notes/`, `Infra/`, or
   a top-level subject folder like `Ceph/`), with its own `index.md`.

Split rule: one note = one topic a reader would look up on its own. If topic B is
already explained elsewhere, the new note gets one sentence and a link to the section
that holds the detail (`[[Other_Note_EN#3. Heading|…]]`), never a second explanation.

Pick names that fit the folder's prefix convention (`Ceph_`, `K8s_`, `Linux_`, `Ubuntu_`,
`HPC_`, `FreeIPA_` …) and confirm they are free:

```bash
kb name Linux_Quartz_Serve_Rebuild_Loop Quartz_Watch_Loop.svg
```

### 4. Show the plan, then wait

Before writing, show a short table and ask for OK (skip only if the user said not to ask):

| Topic | Action | File(s) | Where |
|---|---|---|---|
| … | new note / extend / restructure | `Folder/Name_EN.md` + `_ZH` | §3, new §5 … |

Also list: index.md and Overview notes to update, images to add or edit, notes whose
links must change. Mention any existing content you plan to remove and why.

### 5. Write the English note, then the Chinese note

- Follow `references/style.md`: frontmatter `title`, `# Title`, language line, short intro,
  numbered `## N.` sections, `### N.M` subsections, tables for comparisons, Mermaid where a
  flow or structure is easier to see than to read, code blocks with a language.
- Restructuring an existing note is allowed and expected when new material changes its
  shape — but keep every fact, command, link and image (step 7 verifies this).
- Renumbering or renaming a heading breaks `[[Note#N. Heading]]` links in other notes;
  step 7 lists them; fix every one, in both languages.
- Then write `Name_ZH.md` as a faithful section-by-section translation: same sections in
  the same order, same images, same code (comments translated), links pointing at the
  `_ZH` notes and ZH headings, plus `unlisted: true` in the frontmatter.

**Images.** Copy new images into the note's folder with a unique, descriptive name (check
with `kb name`); prefer SVG. Embed each image in the note that explains it, and refer to its
panels or steps in the text ("diagram panel ②", "step 3 in the figure"). Edit the text inside
an image only when it is outdated or names a file that was deleted or renamed (`kb check`
reports such names as `image-stale-name`). SVG text can be edited in place; do not edit
PNG/JPG — say what is outdated in the caption and tell the user. If a reported name is only an
example in the picture, not a vault file, add `<!-- kb-ignore: NAME -->` to the SVG instead.

### 6. Update indexes and overviews

- Add every new note to its folder's `index.md`, in the right group, with a one-line
  description, in the same format as the other entries. Create the group if needed.
- If the folder has an `*_Overview_EN/ZH` note that maps or lists the notes (reading order,
  "map of the handbook", "troubleshooting by symptom", "where each panel is explained"),
  add the new note there too, in both languages.
- New folder: create `index.md` from the template. Do not edit the root `content/index.md`
  unless the user asks; mention the new folder in the report instead.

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

If the user wants to see the site: `cd ~/Dropbox/quartz && npx quartz build --serve`.

### 8. Report

Keep it short:

- notes created and changed (paths), and for each topic where it went;
- index and overview entries added; images added or edited;
- anything removed on purpose and why; warnings that remain;
- `git -C ~/Dropbox/quartz status --short content` — do **not** commit or push unless the
  user asks.

## Rules that are easy to forget

- Never touch `quartz/`, `quartz.config.yaml`, `node_modules/` or `public/`.
- Links: `[[Name_EN|Readable title]]` and `[[Name_EN#3. Heading text|…]]` (Obsidian-style
  heading text, not a slug). Inside tables escape the pipe: `[[Name_EN\|title]]`. Links to
  another folder's index use the path: `[[Infra/helm/index|Helm]]`.
- EN notes link to EN notes, ZH notes to ZH notes; only the language line crosses over.
- Commands must be copy-pasteable; placeholders in UPPERCASE (`PATH`, `HOST`).
- Do not invent sources. Cite what was actually used.
