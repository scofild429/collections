---
title: "I.I.03 LangGraph 中断：暂停以等待人工输入"
unlisted: true
permalink: ai/ai_engineering/langgraph_interrupts_zh
---

[[langgraph-interrupts_en|I.I.03 English]] · [[artificial-intelligence/engineering/agents/index|I.I.00 智能体与工具调用]] · [[ai-engineering-overview_zh|I.F.01 AI 工程总览]]

LangGraph 图可以在运行中途暂停，等待人或其他系统的输入，然后从保存的检查点继续。本篇比较三种暂停方式，说明恢复时会重新运行什么，并给出一个经过测试的审批示例。检查点和线程 ID 的介绍见 [[langchain-agents-tools-and-state_zh#4. 检查点与交互循环|I.I.01 LangChain 智能体、工具与状态]]。

## 1. 三种暂停方式

| 机制 | 触发方式 | 恢复方式 | 用途 |
|---|---|---|---|
| 静态断点 | 在选定节点上设置 `interrupt_before` / `interrupt_after` | 用 `None` 和同一个线程配置再次 invoke 或 stream | 调试与检查 |
| 动态中断 | 在节点内调用 `interrupt(payload)` | 用同一个线程传入 `Command(resume=value)` | 请求审批、修正或其他外部输入 |
| 旧式 `NodeInterrupt` | 条件满足时在节点内抛出 | 过去的做法是先更新状态以消除触发条件，再继续 | 旧代码；新工作请用 `interrupt()` |

`NodeInterrupt` 在 LangGraph v1 中已被弃用；新的人工输入流程请使用 `interrupt()`（[LangGraph v1 迁移指南](https://docs.langchain.com/oss/python/migrate/langgraph-v1)）。

- 静态断点本身不会提供自定义的审批问题；需要由应用状态或用户界面提供这些上下文。
- 在旧式的条件型 `NodeInterrupt` 模式中，状态不变就恢复，可能会再次触发同一个中断。过去的做法是用 `graph.update_state`（或 SDK 中相应的线程状态操作）消除触发条件，再重新 stream。
- 同步和异步的图执行遵循同样的区别。

## 2. 恢复时会重新运行什么

两种可恢复的模式都需要检查点和线程标识。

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

动态中断恢复时，节点会从头重新开始：`interrupt()` 之前的代码会再运行一次。所以中断之前的副作用要做成幂等的，或者把它们移到审批之后。恢复并不一定需要更新状态：通过 `Command(resume=...)` 传入的值会成为 `interrupt()` 的返回值。参见 [LangGraph 中断](https://docs.langchain.com/oss/python/langgraph/interrupts)。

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

2026-12-11 用 LangGraph 1.3.2 验证过：第一次 `invoke` 返回的状态中有一个 `__interrupt__` 条目，里面是那个问题；用 `Command(resume=True)` 恢复后，脚本打印 `True`。
