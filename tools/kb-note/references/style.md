# House style for the Quartz notes

Use a neighboring note and its index to see how these conventions fit the subject.

Start with what the reader came to find. For a procedure, give the outcome,
prerequisites, steps and a way to verify the result. For a concept, define it in
plain language, show a concrete example and explain where the model stops working.
For an incident, separate observations, diagnosis and the fix that was verified.
Use only the sections the material needs.

## 1. Files and names

| Item        | Rule                                                                      | Example                                                                           |
| ----------- | ------------------------------------------------------------------------- | --------------------------------------------------------------------------------- |
| Topic       | One home at `domain/subject/topic/`                                       | `systems/linux/shell/`                                                            |
| Note pair   | One aspect per pair, in the same folder                                   | `linux-dropbox-ignore-with-attr_en.md` and `linux-dropbox-ignore-with-attr_zh.md` |
| Name        | Lowercase, words joined by hyphens, underscore for the language suffix    | `ceph-overview_en.md`                                                             |
| Uniqueness  | Only `index.md` repeats. Check new names with `kb name`.                  | `kb name ceph-client-access`                                                      |
| Folder page | An `index.md` with a short introduction in every folder                   | `infrastructure/storage/ceph/index.md`                                            |
| Overview    | Reading order and explanations that connect several notes or topics       | `linux-handbook-overview_en.md`                                                   |
| Images      | Use descriptive lowercase names and keep the original near its main topic | `dropbox_ignore_flag.svg`                                                         |

An incoming standalone note can keep a single Markdown file without a language suffix.
Write new bilingual material as pairs. Keep technical capitalization in titles and prose.
Keep the unpublished `content/tmp/` inbox outside the topic tree. Link to the final
home of a file, never to its inbox path.

## 2. Frontmatter

The English page shows its position at the start of the title.

```yaml
---
title: "VII.E.05 Dropbox Ignore Flag with attr"
---
```

The Chinese translation shares that position. Set `unlisted: true` so the
explorer shows one entry for the pair.

```yaml
---
title: "VII.E.05 用 attr 设置 Dropbox 忽略标记"
unlisted: true
---
```

Keep existing metadata, including `org_id`, `craft_id` and `aliases`. A `permalink`
on a moved page gives Quartz the former public URL to redirect. Preserve it when
editing the note. A fresh note needs only its title and, for Chinese, `unlisted: true`.
The `kb order` command derives title prefixes from the [indexes](#12-indexmd).

## 3. Top of a note

```markdown
[[linux-dropbox-ignore-with-attr_zh|VII.E.05 中文版]] · [[systems/linux/shell/index|VII.E.00 Linux shell]] · [[linux-handbook-overview_en|VII.A.01 Linux Handbook]]

Keep a folder such as `node_modules` on this computer while Dropbox skips it.
For file watcher limits, see [[linux-inotify-watch-limit_en|VII.A.04 inotify]].

![VII.E.06 Dropbox ignore flag on Linux](dropbox_ignore_flag.svg)
```

- Quartz uses `title` as the H1. Begin the body with navigation.
- Link the partner, then the full path to the topic index. Add a link to the
  same-language overview when the reader would benefit from a broader map.
- On the Chinese page use `[[name_en|VII.E.05 English]] · [[domain/subject/topic/index|VII.E.00 主题名称]]`.
- A standalone imported note links to its topic index without a language switch.
- Introduce the question and its answer in two to four sentences. Link to a
  prerequisite or a related topic when it helps. No heading above the introduction.
- Troubleshooting records may add a result callout right after the intro:

  ```markdown
  > [!summary] Result
  > On this Mac mini, `killall useractivityd sharingd` fixed it, no reboot.
  ```

- An overall diagram goes after the intro (or after the callout).

## 4. Sections

- `## 1. Title`, `## 2. Title` … numbered from 1, no gaps. Every EN note follows this.
- Subsections: `### 3.1 Title`, `### 3.2 Title` (numbered `N.M`, no trailing dot).
- Typical order: concepts → how it works → doing it (commands) → verification →
  pitfalls (table) → other systems / variants → references. Common closing sections in the
  vault: `Pitfalls`, `Common misconceptions`, `Summary`, `References`.
- Each section answers one question. If a section grows past ~60 lines, split it.

## 5. Writing (English)

- Plain, short sentences; active voice; explain _why_ before _how_.
- Bold the key term where it is defined: "a Linux **extended attribute**".
- Exact numbers, versions, file paths and error messages.
- **(personal)** marks facts about this machine, this cluster, or a dated incident:
  `**(personal)** On 2026-12-11, …`.
- `⚠️` or `> [!warning]` for things that destroy data or are easy to get wrong.
- End with sources actually used: `See [attr(1)](https://man7.org/…) and …` or a
  `## N. References` section.

## 6. Writing (Chinese)

- Simplified Chinese, natural — not word-for-word. Same sections, order and numbering as EN.
- Full-width punctuation in prose（，。：；（））; a space between Chinese and Latin words or
  inline code: `名为 \`com.dropbox.ignored\` 的 Linux **扩展属性**`.
- Translated terms get the English once at first use: `扩展属性（extended attributes，简称 *xattr*）`.
  Keep commands, file names, options, product names and standard acronyms (OSD, PG, inode)
  in English.
- Code blocks: identical code; translate only the comments.
- `**（个人）**` for personal facts.
- Headings are translated; links to ZH notes use the ZH heading text in anchors:
  `[[netplan-vlan-interface_zh#3. vlans 配置块|IV.F.05 Netplan 第 3 节]]`.
- Translate image captions and identify English labels, e.g. `![VII.E.06 Dropbox 忽略标记（英文）](dropbox_ignore_flag.svg)`.

## 7. Tables

Use a table whenever items are compared along the same attributes: options, commands and
their purpose, pitfalls (`Situation | What happens | What to do`), versions, defaults.
Keep cells short; put long explanations in prose below the table.

## 8. Mermaid

Quartz renders ` ```mermaid ` blocks. Use one when a flow, sequence, hierarchy or
architecture is easier to see than to read:

- `flowchart TD` / `LR` for architecture and data paths; `sequenceDiagram` for protocols
  and request/response steps; `stateDiagram-v2` for states.
- Quote labels with spaces or symbols: `A["kubelet (node)"] -->|mounts| B["CephFS"]`.
- At most ~15 nodes; split larger diagrams. Translate labels in the ZH note.
- Do not use Mermaid as decoration; a table is often clearer.

## 9. Code

- Fenced blocks with a language: `bash`, `yaml`, `ini`, `python`, `text`, `console`.
- Commands are copy-pasteable; one command per line; comments explain non-obvious flags.
- Placeholders in UPPERCASE: `PATH`, `HOST`, `POOL`, `USER`. Say once what they stand for.
- Show expected output when it is how you verify success.
- To explain each part of one long command, use an annotated block: the command, then a
  tree of `│ └─` lines under it (plain ``` block, no language).

## 10. Links

Use the destination's three-part code and a space at the start of every internal
link label. This applies throughout the note, including the language switch,
tables, captions, references and links to a section of the current file.
Keep paths, anchors, external URLs and examples in code unchanged.

- Use `[[name_en|III.B.01 Readable title]]` or `[[name_en\|III.B.01 Readable title]]` in a table.
- Use the actual destination heading in `[[name_en#3. Heading text|III.B.01 Title §3]]`.
- Within that file, use `[[#4. Troubleshooting order|III.B.01 troubleshooting order]]`.
- Give folder indexes full paths, such as `[[infrastructure/containers/helm/index|III.D.00 Helm]]`.
- Use `[III.E.02 Ceph diagram](ceph_structure.svg)` for a direct link,
  `![III.E.02 Ceph data path](ceph_structure.svg)` for an image and
  `![[ceph_structure.pdf|III.E.03 Ceph diagram]]` for a PDF embed.
- Keep external links in ordinary Markdown, such as `[text](https://…)`.
- EN notes link only to EN notes, ZH notes only to ZH notes (the language line is the only
  crossing).
- Prefer linking to the exact section that holds the detail.
- After renumbering or renaming headings, fix every inbound anchor link (`kb check` lists them).

## 11. Images

- Embed each image once, in the note that explains it; refer to its panels/steps in the text:
  "(diagram panel ①)", "（图中面板 ①）".
- Both EN and ZH embed the same image file.
- Caption = what the image shows, listing its panels.
- Update text inside an image only when it is outdated or names a deleted or renamed file.
  SVG: edit the `<text>` content. PNG/JPG: do not edit; note it in the caption and report it.

## 12. index.md

Open with a brief paragraph describing the folder. Follow it with **one list in
reading order**. Use one line per entry. Give each direct child a bold link and
explain what the reader will learn there. Start with prerequisites, progress
through examples and place troubleshooting or references where readers need them.
Fold related links, overviews, language options and shortcuts into the description
of the appropriate entry. Omit separate headings, side lists and extra directions.

The indexes are the source of the reading order. The first bold link in each row
assigns the place. Extra links point to that place from anywhere in the collection.

| Destination | Example     | How it gets its position                                                                    |
| ----------- | ----------- | ------------------------------------------------------------------------------------------- |
| Home        | `–.–.–`     | Keep the home title plain. Use this code on links back to it.                               |
| Domain      | `III.–.–`   | Use Roman numerals in the order of `content/index.md`.                                      |
| Subject     | `III.B–D.–` | Show the range of topics in the subject. One topic uses a single letter as in `III.A.–`.    |
| Topic index | `III.B.00`  | Assign letters across the domain, continuing from Z to AA. Restart at A in the next domain. |
| File        | `III.B.01`  | Restart at 01 in each topic. An English and Chinese pair shares a position.                 |

At the top three folder levels, list every child index once. Inside a topic, list
the English member of each pair, each standalone page and each attachment once as
a primary entry. A Chinese starting point can sit beside its English counterpart.
Place a diagram or printable file near the explanation that uses it.

Keep `reading_order: domain-topic-file` on the home page and the `reading-index`
class on every index. Quartz hides the automatic second list for this class.
The following excerpt shows the first two entries of a topic.

```markdown
---
title: "VII.E.00 Linux shell"
cssclasses: [reading-index]
---

Work with files, text and running processes in the terminal.

- **[[linux-file-management_en|VII.E.01 Files, Links and Archives]]** — Find files and inspect disk usage. If a directory watcher runs out of resources, check [[linux-inotify-watch-limit_en|VII.A.04 the file watcher limit]].
- **[[linux-text-processing_en|VII.E.02 Text Processing]]** — Search, sort and replace text across files.
```

Move entire rows to change the order. Preview with `kb order`, refresh with
`kb order --apply`, then run `kb check --style --all`. This updates titles and
inbound links, including links from other domains. The merge tool performs the
same refresh during import. Never put reading codes in filenames or anchors.

## 13. Editing imported material

Read the source and the destination together. Keep exact commands, code, error text,
paths, units, dates and qualifications. Preserve the wording of direct quotations
and their attribution. Keep personal observations distinct from general instructions.
Retain source metadata, diagrams and attachment bytes.

If a note adds one example to an existing explanation, place it with that explanation.
Update the corresponding section of its translation. If the example deserves its own
page, give it a focused title and a one-line description in the topic index.
Use [the standalone template](templates.md#standalone-note) for a single
language. Keep the originals in the inbox and verify incoming and outgoing links.
