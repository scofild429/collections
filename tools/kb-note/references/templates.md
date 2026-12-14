# Templates

Replace the placeholders, including the example paths. Use lowercase file names,
one title in frontmatter and no duplicate H1. Keep numbering continuous. The
Chinese note mirrors the English one section for section. The codes show sample
positions. Place the primary rows first and run `kb order --apply` to derive the
actual codes for each title, internal link, language switch and section link.

## EN note — `name_en.md`

````markdown
---
title: "III.B.01 TITLE"
---

[[name_zh|III.B.01 中文版]] · [[domain/subject/topic/index|III.B.00 TOPIC]] · [[subject-overview_en|III.C.01 OVERVIEW]]

WHAT THIS IS ABOUT, IN ONE OR TWO SENTENCES. THIS NOTE COVERS X, Y AND Z. RELATED TOPIC W IS
COVERED IN [[other-note_en#2. HEADING|III.B.02 OTHER TITLE §2]].

![III.B.03 WHAT THE DIAGRAM SHOWS](image-name.svg)

## 1. CONCEPT OR SYMPTOM

SHORT EXPLANATION. **KEY TERM** DEFINED HERE.

| Item | Meaning |
| ---- | ------- |
| …    | …       |

## 2. HOW IT WORKS

```mermaid
flowchart LR
    A["STEP ONE"] --> B["STEP TWO"] --> C["RESULT"]
```

## 3. DO IT

```bash
COMMAND --option VALUE PATH      # what this does
COMMAND --check PATH             # verify: prints …
```

### 3.1 VARIANT

…

## 4. PITFALLS

| Situation | What happens | What to do |
| --------- | ------------ | ---------- |
| …         | …            | …          |

**(personal)** ON DATE, ON THIS MACHINE, … .

See [SOURCE TITLE](https://…) and [SOURCE TITLE](https://…).
````

Without a shared overview, end the navigation line after the topic link.

## Standalone note

For imported material in one language, use `name.md` and keep the original
language. The topic index links to this page directly.

```markdown
---
title: "III.B.04 TITLE"
---

[[domain/subject/topic/index|III.B.00 TOPIC]]

THE READER'S QUESTION AND THE SHORT ANSWER.

## 1. FIRST QUESTION

THE EXPLANATION AND WORKED EXAMPLE.

## 2. VERIFICATION

WHAT TO CHECK AND HOW TO INTERPRET THE RESULT.
```

## ZH note — `name_zh.md`

````markdown
---
title: "III.B.01 中文标题"
unlisted: true
---

[[name_en|III.B.01 English]] · [[domain/subject/topic/index|III.B.00 主题名称]] · [[subject-overview_zh|III.C.01 中文总览]]

一两句话说明主题。本篇介绍 X、Y 和 Z。相关主题 W 见 [[other-note_zh#2. 标题|III.B.02 其他笔记第 2 节]]。

![III.B.03 图示内容（英文）](image-name.svg)

## 1. 概念或现象

……**关键术语**（key term）……

## 2. 工作原理

```mermaid
flowchart LR
    A["第一步"] --> B["第二步"] --> C["结果"]
```

## 3. 操作步骤

```bash
COMMAND --option VALUE PATH      # 作用说明
COMMAND --check PATH             # 验证：输出 …
```

### 3.1 变体

……

## 4. 常见陷阱

| 情形 | 结果 | 处理办法 |
| ---- | ---- | -------- |
| …    | …    | …        |

**（个人）** 某日，在本机上……

参见 [来源标题](https://…)。
````

## Topic index — `index.md`

```markdown
---
title: "III.B.00 TOPIC"
cssclasses: [reading-index]
---

WHAT THE TOPIC COVERS AND WHO WILL FIND IT USEFUL.

- **[[name_en|III.B.01 TITLE A]]** — THE FIRST CONCEPT OR PREREQUISITE. [[name_zh|III.B.01 中文标题]]
- **[[other-note_en|III.B.02 TITLE B]]** — THE NEXT EXAMPLE. Use [[domain/subject/another-topic/index|III.C.00 OTHER TOPIC]] for RELATED TASK.
- **[III.B.03 DIAGRAM](image-name.svg)** — WHAT TO TRACE IN THE DIAGRAM.
- **[[standalone|III.B.04 STANDALONE TITLE]]** — WHAT TO CHECK WHEN SOMETHING GOES WRONG.
```

Use the first bold link for a child of this folder. Put further links in the
description of the row where they are useful. If a local overview introduces
the whole topic, give it the first row. Link a shared overview from the
description of the relevant entry.

## Subject index — `index.md`

```markdown
---
title: "III.B–C.– SUBJECT"
cssclasses: [reading-index]
---

INTRODUCTION TO THE SUBJECT AND HOW THE TOPICS FIT TOGETHER.

- **[[domain/subject/topic/index|III.B.00 TOPIC]]** — WHAT TO START WITH. See [[subject-overview_en|III.C.01 OVERVIEW]] for THE SHARED EXAMPLE.
- **[[domain/subject/another-topic/index|III.C.00 OTHER TOPIC]]** — WHAT TO TRY NEXT.
```

Use the same form on the domain and home pages. A domain links to each subject
with `[[domain/subject/index|III.B–C.– SUBJECT]]`. The home page links to each
domain with `[[domain/index|III.–.– DOMAIN]]`. Only the home page carries
`reading_order: domain-topic-file` and has a plain title. Every index uses
`cssclasses: [reading-index]`. Keep a single introductory paragraph and a
single list in reading order.

## Plan table (step 4 of the workflow)

```markdown
| Topic                     | Action   | File(s)                                                                             | Where        |
| ------------------------- | -------- | ----------------------------------------------------------------------------------- | ------------ |
| Quartz serve rebuild loop | new pair | `systems/linux/shell/linux-quartz-serve-rebuild-loop_en.md` and its Chinese partner | new          |
| Dropbox ignore flag       | extend   | `systems/linux/shell/linux-dropbox-ignore-with-attr_en.md` and its Chinese partner  | §4, new §4.1 |

Add the new pair to `systems/linux/shell/index.md` and the troubleshooting table
in both Linux Handbook overviews. Copy `loop.svg` as `quartz-watch-loop.svg`.
Keep the existing examples and the diagram.
```
