---
title: "I-F AI agents"
cssclasses: [reading-index]
---

Follow a tool call through a LangChain agent. Then add middleware to the loop and use LangGraph to pause for input and resume with saved state.

- **[[langchain-agents-tools-and-state_en|I-F-01 LangChain Agents]]** — Follow one tool call, update custom state with `Command` and save a checkpoint. Compare agent state, checkpoints and vector storage in [[ai-engineering-overview_en#2. Three kinds of memory|I-C-01 three kinds of memory]].
- **[[langchain-agent-middleware_en|I-F-02 LangChain Middleware]]** — Trace the execution order of hooks and wrappers through seven layers of a customer support example.
- **[[langgraph-interrupts_en|I-F-03 LangGraph Interrupts]]** — Compare breakpoints with `interrupt()` and check which operations run again on resume.
