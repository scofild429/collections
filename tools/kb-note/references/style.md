# House style for the Quartz notes

Use a neighboring note and its index to see how these conventions fit the subject.
The collection includes more than 200 English and Chinese pairs.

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

## 2. Frontmatter

EN:

```yaml
---
title: "Dropbox Ignore Flag with attr"
---
```

ZH (always `unlisted: true`, so only the EN page shows in the explorer):

```yaml
---
title: "用 attr 设置 Dropbox 忽略标记"
unlisted: true
---
```

Keep existing metadata, including `org_id`, `craft_id` and `aliases`. A `permalink`
on a moved page gives Quartz the former public URL to redirect. Preserve it when
editing the note. A fresh note needs only its title and, for Chinese, `unlisted: true`.

## 3. Top of a note

```markdown
[[linux-dropbox-ignore-with-attr_zh|中文版]] · [[systems/linux/shell/index|Linux shell]] · [[linux-handbook-overview_en|Linux Handbook]]

Keep a folder such as `node_modules` on this computer while Dropbox skips it.
For file watcher limits, see [[linux-inotify-watch-limit_en|inotify]].

![Dropbox ignore flag on Linux](dropbox_ignore_flag.svg)
```

- Quartz uses `title` as the H1. Begin the body with navigation.
- Link the partner, then the full path to the topic index. Add a link to the
  same-language overview when the reader would benefit from a broader map.
- On the Chinese page use `[[name_en|English]] · [[domain/subject/topic/index|主题名称]]`.
- A standalone imported note links to its topic index without a language switch.
- **Intro**: 2–4 sentences. What problem or topic, what the sections cover, and links to the
  notes that own neighbouring topics. No heading above it.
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
  `[[netplan-vlan-interface_zh#3. vlans 配置块|Netplan 第 3 节]]`.
- Image captions translated; if the image text is English, say so: `![Dropbox 忽略标记（英文）：① …](Dropbox_Ignore_Flag.svg)`.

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

- Link to a note with `[[name_en|Readable title]]`. In a table use `[[name_en\|Readable title]]`.
- Link to a section with `[[name_en#3. Heading text|Readable §3]]`. Use the visible heading text.
- On the same page use `[[#4. Troubleshooting order|troubleshooting order]]`.
- Folder indexes use full paths, e.g. `[[infrastructure/containers/helm/index|Helm]]`.
- Use `![caption with panels](diagram.svg)` for images and `![[poster.pdf]]` for PDF embeds.
- External: `[text](https://…)`.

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

Begin with a short description of the folder and who it helps. Give every direct
child a descriptive link. Subject and domain pages can point to useful starting
notes in addition to the child folders. The topic index lists each English or
standalone note once in reading order. Group longer lists by task.

```markdown
---
title: "Linux shell"
---

Work with files, text and running processes in the terminal.

1. [[linux-file-management_en|Files, Links and Archives]] — find files, inspect disk usage and create archives.
2. [[linux-text-processing_en|Text Processing]] — search, sort and replace text across files.

## Related

Check [[linux-inotify-watch-limit_en|the file watcher limit]] when monitoring a large directory.
```

A shared overview can provide a Chinese entry point, e.g.
`[[linux-handbook-overview_zh|Linux 手册总览]]`. Use a short explanation for each
cross-topic link so the reader knows when to follow it.
