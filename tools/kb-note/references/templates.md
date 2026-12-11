# Templates

Replace the UPPERCASE parts. Delete sections that have nothing to say; keep the numbering
continuous. The ZH note mirrors the EN note section for section.

## EN note — `NAME_EN.md`

````markdown
---
title: "TITLE"
---

# TITLE

中文版：[[NAME_ZH]] · Overview: [[FOLDER_Overview_EN|FOLDER TITLE]]

WHAT THIS IS ABOUT, IN ONE OR TWO SENTENCES. THIS NOTE COVERS X, Y AND Z. RELATED TOPIC W IS
COVERED IN [[OTHER_NOTE_EN|OTHER TITLE]].

![WHAT THE DIAGRAM SHOWS: ① …, ② …, ③ …](IMAGE_NAME.svg)

## 1. CONCEPT OR SYMPTOM

SHORT EXPLANATION. **KEY TERM** DEFINED HERE.

| Item | Meaning |
|---|---|
| … | … |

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
|---|---|---|
| … | … | … |

**(personal)** ON DATE, ON THIS MACHINE, … .

See [SOURCE TITLE](https://…) and [SOURCE TITLE](https://…).
````

Without an Overview note in the folder, the language line is
`中文版：[[NAME_ZH]] · Index: [[FOLDER/PATH/index|FOLDER TITLE]]`.

## ZH note — `NAME_ZH.md`

````markdown
---
title: "中文标题"
unlisted: true
---

# 中文标题

English version: [[NAME_EN]] · 总览：[[FOLDER_Overview_ZH|文件夹中文名]]

一两句话说明主题。本篇介绍 X、Y 和 Z。相关主题 W 见 [[OTHER_NOTE_ZH|其他笔记标题]]。

![图示内容（英文）：① …，② …，③ …](IMAGE_NAME.svg)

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
|---|---|---|
| … | … | … |

**（个人）** 某日，在本机上……

参见 [来源标题](https://…)。
````

Without an Overview note: `English version: [[NAME_EN]] · 索引：[[FOLDER/PATH/index|文件夹中文名]]`.

## Folder index — `index.md`

````markdown
---
title: "FOLDER TITLE"
---

# FOLDER TITLE

WHAT THIS FOLDER COVERS AND FOR WHOM, IN TWO TO FOUR SENTENCES. Every note below links to
its Chinese version at the top.

## GROUP ONE

ONE LINE ON WHAT THIS GROUP COVERS.

1. [[NOTE_A_EN|TITLE A]]: WHAT THE READER FINDS THERE.
2. [[NOTE_B_EN|TITLE B]]: ….

## Related

- [[OTHER/FOLDER/index|OTHER FOLDER]]: WHY IT IS RELATED.
````

When the folder gets an Overview note, add after the intro:

```markdown
中文：从 [[FOLDER_Overview_ZH|中文总览标题]] 开始；每篇笔记顶部都有中文版链接。

Start with [[FOLDER_Overview_EN|FOLDER Overview]]: WHAT IT GIVES THE READER.
```

## Plan table (step 4 of the workflow)

```markdown
| Topic | Action | File(s) | Where |
|---|---|---|---|
| Quartz serve rebuild loop | new note | `Notes/Linux_Handbook/Linux_Quartz_Serve_Rebuild_Loop_EN/ZH` | new |
| Dropbox ignore flag | extend | `Notes/Linux_Handbook/Linux_Dropbox_Ignore_with_attr_EN/ZH` | §4, new §4.1 |

Index: Linux_Handbook/index.md → "Shell and command line" #6.
Overview: Linux_Handbook_Overview_EN/ZH → "Troubleshooting by symptom".
Images: copy `loop.svg` as `Quartz_Watch_Loop.svg`.
Removing: nothing.
```
