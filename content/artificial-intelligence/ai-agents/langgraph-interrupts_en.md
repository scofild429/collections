---
title: "I-F-03 LangGraph Interrupts"
permalink: ai/ai_engineering/langgraph_interrupts_en
---

[[langgraph-interrupts_zh|I-F-03 中文版]] · [[artificial-intelligence/ai-agents/index|I-F AI agents]] · [[ai-engineering-overview_en|I-C-01 AI Engineering Overview]]

**LangGraph** describes an agent's work as a **graph**: a set of steps (**nodes**) joined by arrows saying what runs next. A graph can stop in the middle of a run, wait for a person or another system (for example, to approve an action), and carry on from where it left off, using its saved state.

This page compares the three ways to pause, explains what gets run again when you resume, and gives a tested example of an approval step. Checkpointers and thread IDs are introduced in [[langchain-agents-tools-and-state_en#4. Checkpointing and the interactive loop|I-F-01 LangChain Agents, Tools and State]].

## 1. Three ways to pause

| Mechanism | Trigger | Resume | Use |
|---|---|---|---|
| Static breakpoint | `interrupt_before` / `interrupt_after` on chosen nodes | Call again with `None` and the same thread settings | Debugging and looking at the state |
| Dynamic interrupt | `interrupt(payload)` inside a node | `Command(resume=value)` with the same thread | Ask for approval, a correction or other outside input |
| Old-style `NodeInterrupt` | Raised inside a node when some condition is true | In the past: change the state so the condition no longer holds, then continue | Older code only; use `interrupt()` for anything new |

`NodeInterrupt` is deprecated (on its way out) in LangGraph v1. Use `interrupt()` when you need input from a person ([LangGraph v1 migration guide](https://docs.langchain.com/oss/python/migrate/langgraph-v1)).

- A static breakpoint can't ask a question of its own, such as "Approve this?". Your app's state or screen has to show the person what they're deciding.
- With the old `NodeInterrupt`, resuming without changing the state can just stop at the same place again. People used `graph.update_state` (or the matching call in the SDK) to change the state before carrying on.
- All of this works the same whether the graph runs normally or asynchronously.

## 2. What resuming re-runs

Both ways of pausing and resuming need a checkpointer (to save the state) and a thread ID (to say which run to resume).

```mermaid
sequenceDiagram
  participant App as Application
  participant G as Graph
  participant CP as Checkpointer
  App->>G: invoke(input, thread_id)
  G->>G: node runs until interrupt(payload)
  G->>CP: save state
  G-->>App: result with __interrupt__ payload
  App->>G: invoke(Command(resume=value), same thread_id)
  CP-->>G: load saved state
  G->>G: node restarts and interrupt() returns value
  G-->>App: final state
```

When a dynamic interrupt resumes, the node starts again from the top: any code before `interrupt()` runs a second time. So anything before the interrupt that changes the outside world (sends an email, writes to a database) must be safe to do twice, or should move after the approval. You don't have to change the state to resume: the value you pass in `Command(resume=...)` simply becomes what `interrupt()` returns. See [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts).

## 3. Example: an approval step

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
# In a real application, obtain this boolean from the user.
result = graph.invoke(Command(resume=True), config=config)
print(result["approved"])
```

Checked with LangGraph 1.3.2 on 2026-12-11: the first `invoke` returns the state with an `__interrupt__` entry holding the question. After resuming with `Command(resume=True)`, the script prints `True`.
