---
title: "I-F-03 LangGraph 中断"
unlisted: true
permalink: ai/ai_engineering/langgraph_interrupts_zh
---

[[langgraph-interrupts_en|I-F-03 English]] · [[artificial-intelligence/ai-agents/index|I-F AI 智能体]] · [[ai-engineering-overview_zh|I-C-01 AI 工程总览]]

**LangGraph** 把一个智能体的工作描述成一张 **图**（graph）：一组步骤（**节点**，node），用箭头连起来，表示下一步运行什么。图可以在运行到一半时停下来，等一个人或另一个系统（比如等人批准一个操作），然后凭着保存下来的状态，从停下的地方接着跑。这一篇比较三种暂停方式，讲清楚恢复时会重新运行什么，并给出一个测试过的审批步骤示例。检查点（checkpointer）和线程 ID 的介绍见 [[langchain-agents-tools-and-state_zh#4. 检查点与交互循环|I-F-01 LangChain 智能体、工具与状态]]。

## 1. 三种暂停方式

| 机制 | 触发方式 | 恢复方式 | 用途 |
|---|---|---|---|
| 静态断点 | 在选定的节点上设置 `interrupt_before` / `interrupt_after` | 用 `None` 和同样的线程设置再调用一次 | 调试，查看状态 |
| 动态中断 | 在节点里调用 `interrupt(payload)` | 用同一个线程传入 `Command(resume=value)` | 请人批准、修改，或者要其他外部输入 |
| 旧式 `NodeInterrupt` | 某个条件成立时在节点里抛出 | 过去的做法：先改状态，让条件不再成立，再继续 | 只用于旧代码；新写的东西都用 `interrupt()` |

`NodeInterrupt` 在 LangGraph v1 里已经弃用（正在被淘汰）。需要人来输入时，请用 `interrupt()`（[LangGraph v1 迁移指南](https://docs.langchain.com/oss/python/migrate/langgraph-v1)）。

- 静态断点自己没法提问，比如问“批准这个吗？”。得由你的应用状态或界面告诉那个人，他要决定的是什么。
- 用旧式 `NodeInterrupt` 时，不改状态就恢复，可能又停在同一个地方。过去人们用 `graph.update_state`（或 SDK 里对应的调用）先改状态，再继续。
- 不管图是正常运行还是异步运行，这些都一样。

## 2. 恢复时会重新运行什么

这两种暂停再恢复的方式，都需要一个检查点（用来保存状态）和一个线程 ID（用来说明要恢复哪一次运行）。

```mermaid
sequenceDiagram
  participant App as 应用
  participant G as 图
  participant CP as 检查点
  App->>G: invoke(input, thread_id)
  G->>G: 节点运行到 interrupt(payload)
  G->>CP: 保存状态
  G-->>App: 返回带 __interrupt__ 内容的结果
  App->>G: invoke(Command(resume=value), 同一个 thread_id)
  CP-->>G: 读取保存的状态
  G->>G: 节点重新开始，interrupt() 返回 value
  G-->>App: 最终状态
```

动态中断恢复时，节点会从头开始：`interrupt()` 之前的代码会再跑一遍。所以中断之前任何会改变外部世界的操作（发邮件、写数据库），都必须做两次也没问题，或者干脆挪到批准之后。恢复时不一定要改状态：你在 `Command(resume=...)` 里传进去的值，就直接成为 `interrupt()` 的返回值。参见 [LangGraph 中断](https://docs.langchain.com/oss/python/langgraph/interrupts)。

## 3. 示例：审批步骤

```python
from typing import TypedDict
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt

class ApprovalState(TypedDict):
    approved: bool

def approve(state: ApprovalState):
    answer = interrupt({"question": "Approve this action?"})
    return {"approved": answer is True}

builder = StateGraph(ApprovalState)
builder.add_node("approve", approve)
builder.add_edge(START, "approve")
builder.add_edge("approve", END)
graph = builder.compile(checkpointer=InMemorySaver())
config = {"configurable": {"thread_id": "approval-demo"}}
paused = graph.invoke({"approved": False}, config=config)
print(paused.get("__interrupt__"))
# 在实际应用中，这个布尔值应由用户提供。
result = graph.invoke(Command(resume=True), config=config)
print(result["approved"])
```

2026-12-11 用 LangGraph 1.3.2 检查过：第一次 `invoke` 返回的状态里有一个 `__interrupt__` 条目，里面装着那个问题。用 `Command(resume=True)` 恢复后，脚本打印 `True`。
