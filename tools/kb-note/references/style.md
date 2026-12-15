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
| Domain      | A broad, stable area directly under `content/`                            | `systems/`                                                                        |
| Topic       | One home at `domain/topic/`, two folder levels in all                     | `systems/linux-shell/`                                                            |
| Note pair   | One aspect per pair, in the same folder                                   | `linux-dropbox-ignore-with-attr_en.md` and `linux-dropbox-ignore-with-attr_zh.md` |
| Name        | Lowercase, words joined by hyphens, underscore for the language suffix    | `ceph-overview_en.md`                                                             |
| Uniqueness  | Only `index.md` repeats. Check new names with `kb name`.                  | `kb name ceph-client-access`                                                      |
| Folder page | An `index.md` with a short introduction in every folder                   | `infrastructure/ceph/index.md`                                                    |
| Overview    | Reading order and explanations that connect several notes or topics       | `linux-handbook-overview_en.md`                                                   |
| Images      | Use descriptive lowercase names and keep the original near its main topic | `dropbox_ignore_flag.svg`                                                         |

Files live only at the third level, inside a topic folder. The domain is the most
stable level, the topic narrower and each file covers one aspect of its topic. Two
files never share a main subject: extend the existing file, or give the new aspect
a focused title and link the two. To grow the collection, add files to a topic,
add a topic to a domain or, for a new area, add a domain.

An incoming standalone note can keep a single Markdown file without a language suffix.
Write new bilingual material as pairs. Keep technical capitalization in titles and prose.
Keep the unpublished `content/tmp/` inbox outside the topic tree. Link to the final
home of a file, never to its inbox path.

## 2. Frontmatter

The English page shows its position at the start of the title.

```yaml
---
title: "VII-E-05 Dropbox Ignore Flag"
---
```

The Chinese translation shares that position. Set `unlisted: true` so the
explorer shows one entry for the pair.

```yaml
---
title: "VII-E-05 Dropbox 忽略标记"
unlisted: true
---
```

The Explorer shows each title on one line, so keep titles short. Count the code
and its space:

| Explorer entry | Example                         | Most characters |
| -------------- | ------------------------------- | --------------- |
| Domain folder  | `VII Operating systems`         | 30              |
| Topic folder   | `VII-E Linux shell`             | 28              |
| Note or page   | `VII-E-05 Dropbox Ignore Flag`  | 28              |

Name the main subject in the title and put the details in the introduction and
the index description. `kb check --style` reports titles that are too long.
Quartz cuts off a longer entry with an ellipsis.

Keep existing metadata, including `org_id`, `craft_id` and `aliases`. A `permalink`
on a moved page gives Quartz the former public URL to redirect. Preserve it when
editing the note. A fresh note needs only its title and, for Chinese, `unlisted: true`.
The `kb order` command derives title prefixes from the [indexes](#12-indexmd).

## 3. Top of a note

```markdown
[[linux-dropbox-ignore-with-attr_zh|VII-E-05 中文版]] · [[systems/linux-shell/index|VII-E Linux shell]] · [[linux-handbook-overview_en|VII-A-01 Linux Handbook]]

Keep a folder such as `node_modules` on this computer while Dropbox skips it.
For file watcher limits, see [[linux-inotify-watch-limit_en|VII-A-04 inotify]].

![VII-E-06 Dropbox ignore flag on Linux](dropbox_ignore_flag.svg)
```

- Quartz uses `title` as the H1. Begin the body with navigation.
- Link the partner, then the full path to the topic index. Add a link to the
  same-language overview when the reader would benefit from a broader map.
- On the Chinese page use `[[name_en|VII-E-05 English]] · [[domain/topic/index|VII-E 主题名称]]`.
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

**Voice.** Write for a smart reader with no IT background, the way a colleague explains
something to a friend. It should sound natural, not like an AI or a lecture.

- Use "you" and contractions ("you'll", "doesn't"). Use "I" only for the author's own
  checks ("I didn't run it again").
- Open each note with full sentences: what it's about and why the reader should care. Don't
  open with a fragment or with "This note explores…".
- Explain every technical term in plain words where it first matters, and bold it there.
  Add an everyday comparison when it helps ("a **blob** is raw bytes", "a vector is a point
  on a map of meanings").
- Keep sentences and paragraphs short. One idea per sentence; prefer verbs to noun stacks.
- Use plain words: _use_ not _utilize_, _need_ not _require_, _so_ not _thus/hence_, _for
  example_ not _e.g._, _through_ not _via_, _to_ not _in order to_; avoid _etc._
- Avoid AI tells: _delve, crucial, robust, seamless, leverage, landscape, it's worth noting,
  In summary, Let's, not only … but also_.
- Avoid lecture tone: _we/one, note that, clearly, it follows that, obviously_.
- Plain wording never changes the facts. Keep commands, numbers, error text and caveats exact.

- Plain, short sentences; active voice; explain _why_ before _how_.
- Bold the key term where it is defined: "a Linux **extended attribute**".
- Exact numbers, versions, file paths and error messages.
- **Formulas in theory notes.** Show where each key formula comes from, so a reader can
  follow the argument without a textbook. Put the derivation in a `### N.M` subsection
  beside the result (for example `### 4.1 How the equation follows from the definitions`).
  Use a few labelled steps (`**Step 1: average over the first action.**`), each naming the
  rule it applies: a definition, the law of total expectation, the Markov property, the
  log-derivative trick. Aim for an overview, not a full proof: state the assumptions, link
  the definitions used ([[…#4.2 Matrix form|I-A-01 …]]) and keep the caveats about
  convergence or approximation. Write math in KaTeX: `$…$` inline, `$$` blocks for display.
- **(personal)** marks facts about this machine, this cluster, or a dated incident:
  `**(personal)** On 2026-12-11, …`.
- `⚠️` or `> [!warning]` for things that destroy data or are easy to get wrong.
- End with sources actually used: `See [attr(1)](https://man7.org/…) and …` or a
  `## N. References` section.

## 6. Writing (Chinese)

**Voice.** The Chinese note says what the English note says, in the same plain voice: a
reader with no IT background should follow it. It should read like Chinese written by a
person, not like a translation, an AI or a textbook.

- Translate the meaning, not the words. Keep every fact, step, caveat and everyday
  comparison of the English (钥匙卡、护照办事处、节日手环……); add nothing the English lacks.
- 用“你”，短句，一句一个意思。把长定语拆开：不写“由 SSSD 在本地缓存的用户信息”，
  写“SSSD 会把用户信息在本机存一份”。
- 少用翻译腔：_进行_、_对……进行_、_被_字句、_其_、_该_、_通过……来_、_基于_、_使得_、
  _值得注意的是_、_综上所述_、_至关重要_、_无缝_。开头不写“本文/本篇介绍……”，
  直接说读者遇到的问题和这篇能帮什么。
- 术语第一次出现时加粗、附英文，再用一句大白话解释：
  `**证书颁发机构**（certificate authority，CA）就像护照办事处……`。之后统一用同一个词。
- 用常见词：_检查_ 而不是 _校验/验证_（签名验证除外）、_作废_ 而不是 _吊销_（第一次可写
  “作废（吊销，revoke）”）、_加入域_ 而不是 _注册/纳管_、_本机存一份_ 解释 _缓存_。
- Simplified Chinese, natural — not word-for-word. Same sections, order and numbering as EN.
- Full-width punctuation in prose（，。：；（））; a space between Chinese and Latin words or
  inline code: `名为 \`com.dropbox.ignored\` 的 Linux **扩展属性**`.
- Translated terms get the English once at first use: `扩展属性（extended attributes，简称 *xattr*）`.
  Keep commands, file names, options, product names and standard acronyms (OSD, PG, inode)
  in English.
- Code blocks: identical code; translate only the comments.
- `**（个人）**` for personal facts.
- Derivation steps read `**第 1 步：对第一个动作求平均。**`; formulas are identical to EN.
- Headings are translated; links to ZH notes use the ZH heading text in anchors:
  `[[netplan-vlan-interface_zh#3. vlans 配置块|IV-G-05 Netplan 第 3 节]]`.
- Translate image captions and identify English labels, e.g. `![VII-E-06 Dropbox 忽略标记（英文）](dropbox_ignore_flag.svg)`.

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

Start every internal link label with the destination's code and a space, so the
reader sees where the link leads: `IV` is a domain, `IV-B` a topic and `IV-B-07`
the seventh file of that topic. This applies throughout the note, including the
language switch, tables, captions, references and links to a section of the
current file. Links to the home page carry no code. Keep paths, anchors, external
URLs and examples in code unchanged.

The code is written as plain text before the name, as in `IV-B-07 Name`, not in
square brackets. Quartz ends a wiki link label at a bracket, so `[IV-B-07]` would
break the link. For the same reason, do not begin an ordinary label with text
that looks like a code, such as `I-V curve`; write `the I-V curve`.

- Use `[[name_en|III-B-01 Readable title]]` or `[[name_en\|III-B-01 Readable title]]` in a table.
- Use the actual destination heading in `[[name_en#3. Heading text|III-B-01 Title §3]]`.
- Within that file, use `[[#4. Troubleshooting order|III-B-01 troubleshooting order]]`.
- Give folder indexes full paths, such as `[[infrastructure/helm/index|III-D Helm]]`
  for a topic and `[[systems/index|VII Operating systems]]` for a domain.
- Use `[III-E-02 Ceph diagram](ceph_structure.svg)` for a direct link,
  `![III-E-02 Ceph data path](ceph_structure.svg)` for an image and
  `![[ceph_structure.pdf|III-E-03 Ceph diagram]]` for a PDF embed.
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

| Level           | Destination  | Example    | How it gets its position                                                      |
| --------------- | ------------ | ---------- | ----------------------------------------------------------------------------- |
| —               | Home         | (none)     | Keep the home title plain. Links back to it carry no code.                    |
| I, II, III …    | Domain       | `III`      | Roman numerals in the order of `content/index.md`, at most XXXIX.             |
| I-A, I-B …      | Topic        | `III-B`    | Letters in the order of the domain index, Z then AA. Restart at A per domain. |
| I-A-01, I-A-02… | File         | `III-B-01` | Numbers from 01 in each topic. An English and Chinese pair shares a position. |

Read the codes from top to bottom: `III-B-01` comes before `III-B-02`, and every
file of `III-B` before `III-C`. When a topic needs a fixed reading order, place
its rows in that order and the numbers follow.

The home page lists every domain once and a domain index lists every topic once.
Inside a topic, list the English member of each pair, each standalone page and
each attachment once as a primary entry. A Chinese starting point can sit beside
its English counterpart. Place a diagram or printable file near the explanation
that uses it.

Keep `reading_order: domain-topic-file` on the home page and the `reading-index`
class on every index. Quartz hides the automatic second list for this class.
The following excerpt shows the first two entries of a topic.

```markdown
---
title: "VII-E Linux shell"
cssclasses: [reading-index]
---

Work with files, text and running processes in the terminal.

- **[[linux-file-management_en|VII-E-01 File Management]]** — Find files and inspect disk usage. If a directory watcher runs out of resources, check [[linux-inotify-watch-limit_en|VII-A-04 the file watcher limit]].
- **[[linux-text-processing_en|VII-E-02 Text Processing]]** — Search, sort and replace text across files.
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
