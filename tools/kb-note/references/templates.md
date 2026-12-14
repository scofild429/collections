# Templates

Replace the placeholders, including the example paths. Use lowercase file names,
one title in frontmatter and no duplicate H1. Keep numbering continuous. The
Chinese note mirrors the English one section for section.

## EN note — `name_en.md`

````markdown
---
title: "TITLE"
---

[[name_zh|中文版]] · [[domain/subject/topic/index|TOPIC]] · [[subject-overview_en|OVERVIEW]]

WHAT THIS IS ABOUT, IN ONE OR TWO SENTENCES. THIS NOTE COVERS X, Y AND Z. RELATED TOPIC W IS
COVERED IN [[other-note_en|OTHER TITLE]].

![WHAT THE DIAGRAM SHOWS](image-name.svg)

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

## ZH note — `name_zh.md`

````markdown
---
title: "中文标题"
unlisted: true
---

[[name_en|English]] · [[domain/subject/topic/index|主题名称]] · [[subject-overview_zh|中文总览]]

一两句话说明主题。本篇介绍 X、Y 和 Z。相关主题 W 见 [[other-note_zh|其他笔记标题]]。

![图示内容（英文）：① …，② …，③ …](image-name.svg)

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
title: "TOPIC"
---

WHAT THE TOPIC COVERS AND WHO WILL FIND IT USEFUL.

## GROUP ONE

ONE LINE ON WHAT THIS GROUP COVERS.

1. [[note-a_en|TITLE A]] — WHAT THE READER FINDS THERE.
2. [[note-b_en|TITLE B]] — WHAT TO TRY NEXT.

## Related

Use [[domain/subject/another-topic/index|OTHER TOPIC]] for RELATED TASK.
```

If there is a shared overview, give readers a starting point after the introduction.

```markdown
Start with [[subject-overview_en|OVERVIEW]] ([[subject-overview_zh|中文总览]]) for READING ORDER.
```

## Subject index — `index.md`

```markdown
---
title: "SUBJECT"
---

INTRODUCTION TO THE SUBJECT AND HOW THE TOPICS FIT TOGETHER.

## Topics

1. **[[domain/subject/topic/index|TOPIC]]** — WHAT TO START WITH.
2. **[[domain/subject/another-topic/index|OTHER TOPIC]]** — WHAT TO TRY NEXT.
```

A domain page links to each `[[domain/subject/index|SUBJECT]]`. The home page
links to each `[[domain/index|DOMAIN]]`.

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
