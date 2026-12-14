---
title: "I.I.03 LangGraph Interrupts: Pausing for Human Input"
permalink: ai/ai_engineering/langgraph_interrupts_en
---

[[langgraph-interrupts_zh|I.I.03 中文版]] · [[artificial-intelligence/engineering/agents/index|I.I.00 Tool-using agents]] · [[ai-engineering-overview_en|I.F.01 AI Engineering Overview]]

A LangGraph graph can pause in the middle of a run, wait for a person or another system, and continue from the saved checkpoint. This note compares the three ways to pause, explains what resuming re-runs, and gives a tested approval example. Checkpointers and thread IDs are introduced in [[langchain-agents-tools-and-state_en#4. Checkpointing and the interactive loop|I.I.01 LangChain Agents, Tools and State]].

## 1. Three ways to pause

| Mechanism | Trigger | Resume | Use |
|---|---|---|---|
| Static breakpoint | `interrupt_before` / `interrupt_after` at selected nodes | Invoke or stream with `None` and the same thread configuration | Debugging and inspection |
| Dynamic interrupt | `interrupt(payload)` inside a node | `Command(resume=value)` with the same thread | Ask for approval, a correction or other external input |
| Legacy `NodeInterrupt` | Raised inside a node when a condition holds | Historically, update the state to resolve the condition before continuing | Older code; use `interrupt()` for new work |

`NodeInterrupt` is deprecated in LangGraph v1; use `interrupt()` for new human-input workflows ([LangGraph v1 migration guide](https://docs.langchain.com/oss/python/migrate/langgraph-v1)).

- A static breakpoint does not supply a custom approval question; the application state or the user interface must provide that context.
- In the legacy conditional `NodeInterrupt` pattern, resuming with unchanged state can trigger the same interruption again. `graph.update_state` (or the corresponding thread-state operation of the SDK) was used to resolve the condition before streaming again.
- Synchronous and asynchronous graph execution follow the same distinctions.

## 2. What resuming re-runs

Both resumable patterns need a checkpointer and a thread identity.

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

When a dynamic interrupt resumes, the node restarts from its beginning: code before `interrupt()` runs again. Make side effects before the interrupt idempotent, or move them after the approval. A state update is not required to resume: the value passed in `Command(resume=...)` becomes the return value of `interrupt()`. See [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts).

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

Checked with LangGraph 1.3.2 on 2026-12-11: the first `invoke` returns the state with an `__interrupt__` entry that holds the question, and after resuming with `Command(resume=True)` the script prints `True`.
