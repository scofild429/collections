# House style for the Quartz notes

Taken from the ~190 existing note pairs in `~/Dropbox/quartz/content`. When this file and
the existing notes disagree, follow the notes in the target folder.

## 1. Files and names

| Item        | Rule                                                                                                 | Example                                                              |
|-------------|------------------------------------------------------------------------------------------------------|----------------------------------------------------------------------|
| Note pair   | `Name_EN.md` + `Name_ZH.md`, same folder                                                             | `Linux_Dropbox_Ignore_with_attr_EN.md`                               |
| Name        | Words joined by `_`, ASCII letters/digits, folder prefix where the folder uses one                   | `Ceph_`, `K8s_`, `Linux_`, `Ubuntu_`, `HPC_`, `FreeIPA_`, `Quantum_` |
| Uniqueness  | Every file name is unique in the whole vault (Quartz resolves by bare name); only `index.md` repeats | check with `kb name`                                                 |
| Folder page | `index.md` in every folder that holds notes                                                          | `Ceph/index.md`                                                      |
| Hub note    | Larger folders have `Topic_Overview_EN/ZH`: big picture, map of the notes, reading order             | `Ceph_Overview_EN.md`                                                |
| Images      | In the same folder as the notes that embed them; descriptive unique names; SVG preferred             | `Dropbox_Ignore_Flag.svg`                                            |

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

Optional on EN notes only: `aliases:` (a YAML list of other names people search for). Use
no other keys. Keep existing keys of notes you edit (some old notes have `org_id`, `craft_id`).

## 3. Top of a note

```markdown
# Dropbox Ignore Flag with attr

中文版：[[Linux_Dropbox_Ignore_with_attr_ZH]] · Overview: [[Linux_Handbook_Overview_EN|Linux Handbook]]

How to keep a folder such as `node_modules` on this computer while Dropbox stops syncing it. …
This note explains …, … and …. inotify is covered in [[Linux_inotify_Watch_Limit_EN|inotify: File Watcher Limit]].

![Dropbox ignore flag: ① what a file carries, ② how Dropbox learns about the flag, ③ ignore compared with selective sync](Dropbox_Ignore_Flag.svg)
```

- `# H1` = the frontmatter title.
- **Language line** = the first line after the H1:
  - EN: `中文版：[[Name_ZH]]`, then ` · Overview: [[Folder_Overview_EN|Folder]]` when the folder
    has an Overview note, else ` · Index: [[Path/To/Folder/index|Folder]]`. Overview notes
    themselves use `· Index: …` or nothing.
  - ZH: `English version: [[Name_EN]]`, then ` · 总览：[[Folder_Overview_ZH|文件夹]]` or
    ` · 索引：[[Path/To/Folder/index|文件夹]]`.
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

- Plain, short sentences; active voice; explain *why* before *how*.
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
  `[[Netplan_VLAN_Interface_ZH#3. vlans 配置块|Netplan 第 3 节]]`.
- Image captions translated; if the image text is English, say so: `![Dropbox 忽略标记（英文）：① …](Dropbox_Ignore_Flag.svg)`.

## 7. Tables

Use a table whenever items are compared along the same attributes: options, commands and
their purpose, pitfalls (`Situation | What happens | What to do`), versions, defaults.
Keep cells short; put long explanations in prose below the table.

## 8. Mermaid

Quartz renders ```` ```mermaid ```` blocks. Use one when a flow, sequence, hierarchy or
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

- Another note: `[[Name_EN|Readable title]]`; inside a table escape the pipe: `[[Name_EN\|Readable title]]`.
- A section: `[[Name_EN#3. Heading text|Readable §3]]` — the heading text exactly as written, not a slug.
- Same note: `[[#4. Troubleshooting order|troubleshooting order]]`.
- Another folder's index: `[[Infra/helm/index|Helm]]` (a path, because `index` is not unique).
- Image: `![caption with panels](File_Name.svg)`. PDF embed: `![[File_Name.pdf]]`.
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

```markdown
---
title: "Linux Handbook"
---

# Linux Handbook

One paragraph: what this folder is about and who it is for. Start with
[[Linux_Handbook_Overview_EN|Linux Handbook Overview]], which …. Every note below links to
its Chinese version at the top.

中文：从 [[Linux_Handbook_Overview_ZH|Linux 手册总览]] 开始；每篇笔记顶部都有中文版链接。

## Group name

One line saying what this group covers.

1. [[Note_A_EN|Title A]]: what the reader finds there, in one line.
2. [[Note_B_EN|Title B]]: ….

## Related

- [[Infra/helm/index|Helm]]: why it is related.
- [[Other_Note_EN|Other note]]: why it is related.
```

- Index pages are English and link EN notes; the `中文：` line points Chinese readers to the
  ZH overview (only when an Overview note exists).
- Groups follow the reader's tasks ("Install and boot", "Run it", "Reuse it"), not the
  order notes were written.
- Every EN note in the folder appears in exactly one group.
