---
title: "I.I.01 LangChain Agents, Tools and State"
permalink: ai/ai_engineering/langchain_agents_tools_and_state_en
---

[[langchain-agents-tools-and-state_zh|I.I.01 中文版]] · [[artificial-intelligence/engineering/agents/index|I.I.00 Tool-using agents]] · [[ai-engineering-overview_en|I.F.01 AI Engineering Overview]]

How a LangChain agent calls tools, keeps its own working values in the agent state, and carries that state across turns with a checkpointer. The running example is a calculator agent whose tools update two operands. Controlling the execution around the tools (logging, authorization, retries) is covered in [[langchain-agent-middleware_en|I.I.02 LangChain Agent Middleware]].

The example scripts are not part of these notes. The details below describe them as they were recorded; they were not re-run.

## 1. Agent construction and the tool loop

The examples combine:

- `ChatOpenAI`: the model interface.
- `@tool`: exposes a Python function as an agent tool; its docstring tells the model what the tool is for.
- `create_agent`: builds the agent from a model and its tools.
- Messages: user requests, model responses and tool results.
- A checkpointer and a `thread_id`: state continuity across invocations.

The math agent uses **`gpt-4o-mini`**; the middleware examples use **`gpt-5-nano`**.

```mermaid
flowchart LR
  U["User message"] --> M["Model"]
  M -->|"requests a tool"| T["Tool"]
  T -->|"result and state update"| M
  M -->|"no further tool calls"| A["Final answer"]
```

A user request reaches the model; the model may request a tool; the tool produces a result; the agent uses that result to continue or to answer. One agent invocation can therefore involve several model calls and tool calls. Tools are optional: `create_agent` also builds a valid agent from a model alone.

## 2. Custom state in the math agent

`OperationState` extends `AgentState` with two fields, `first` and `second`. The first invocation sets:

```python
first = 1000
second = 10
```

The system message tells the model to use the state values directly, call the appropriate arithmetic tool, and update `first` with each result.

| Tool | Operation | Effect on state |
|---|---|---|
| `add_tool` | `first + second` | Replaces `first` with the sum |
| `subtract_tool` | `first - second` | Replaces `first` with the difference |
| `multiply_tool` | `first * second` | Replaces `first` with the product |
| `divide_tool` | `first / second` | Replaces `first` with the quotient, unless the divisor is zero |
| `get_values` | Reports both operands | No explicit update of the custom state |

For example: **1000 → add 10 → 1010 → multiply by 10 → 10100**. This sequence is derived from the code to explain the state transitions; it is not captured output.

## 3. ToolRuntime, Command and ToolMessage

The arithmetic tools read their operands from `runtime.state`. Each returns a `Command(update=...)` that contains both:

1. The new value of `first`.
2. A `ToolMessage` that describes the result and carries `runtime.tool_call_id`, which ties it to the model's tool request.

One return value therefore produces two kinds of output: **working state that the program reads** and **a tool result that the model reads**.

Division by zero returns an explanatory tool message and leaves `first` unchanged.

## 4. Checkpointing and the interactive loop

The math script uses `MemorySaver` with the thread ID `demo-1`; the middleware scripts use `InMemorySaver` with their own fixed thread IDs. Both keep the checkpoints in memory, so the state lasts only as long as the process; they are not durable storage across restarts.

After the first invocation, `chat(message)` passes only the new user message, with the same thread configuration. The checkpointed state carries the operands and the conversation forward. The loop prints the final response and the current operands, and exits on `quit`, `exit` or `q`.

Tools implement domain actions and state changes; middleware controls the execution around them.

## 5. Pitfalls in the example

| Observation | Why it matters |
|---|---|
| The operands are annotated as `int`, but division produces a float | The schema does not describe every value the state can hold |
| The fallback values for `second` differ between some tools | Only the explicitly initialized value, 10, is the same everywhere |
| The API key is read by applying `str()` to `os.getenv(...)` | A missing variable becomes the string `"None"` instead of an error |
| The scripts run model calls or interactive loops at module level | Importing them can send model requests or wait for input |
