---
title: "I-F-01 LangChain Agents"
permalink: ai/ai_engineering/langchain_agents_tools_and_state_en
---

[[langchain-agents-tools-and-state_zh|I-F-01 中文版]] · [[artificial-intelligence/ai-agents/index|I-F AI agents]] · [[ai-engineering-overview_en|I-C-01 AI Engineering Overview]]

An **AI agent** is a language model that can do more than talk: it can decide to call **tools**, which are ordinary functions in your program, and use their results. **LangChain** is a Python library for building such agents.

This page shows how an agent calls tools, keeps its own working values (its **state**) and remembers that state from one message to the next with a **checkpointer**. The running example is a calculator agent whose tools change two numbers. Controlling what happens around the tools (logging, permission checks, retries) is covered in [[langchain-agent-middleware_en|I-F-02 LangChain Agent Middleware]].

The example scripts aren't included in these notes. What follows describes them as they were written down at the time; I didn't run them again.

## 1. Agent construction and the tool loop

The examples put together:

- `ChatOpenAI`: the connection to the model.
- `@tool`: turns a Python function into a tool the agent can call. The function's description (its docstring) tells the model what the tool is for.
- `create_agent`: builds the agent from a model and its tools.
- Messages: what the user asks, what the model replies and what the tools return.
- A checkpointer and a `thread_id`: these let the state carry over from one call to the next, like a conversation ID.

The math agent uses **`gpt-4o-mini`**; the middleware examples use **`gpt-5-nano`**.

```mermaid
flowchart LR
  U["User message"] --> M["Model"]
  M -->|"requests a tool"| T["Tool"]
  T -->|"result and state update"| M
  M -->|"no further tool calls"| A["Final answer"]
```

The user's request goes to the model. The model may ask for a tool to be run. The tool returns a result, and the agent uses it to carry on or to answer. So one request to the agent can involve several model calls and several tool calls. Tools are optional: `create_agent` also works with just a model.

## 2. Custom state in the math agent

`OperationState` adds two fields, `first` and `second`, to the standard `AgentState`. The first call sets them:

```python
first = 1000
second = 10
```

The **system message** (standing instructions for the model) tells it to use the values in the state, call the right arithmetic tool and store each result in `first`.

| Tool | Operation | Effect on state |
|---|---|---|
| `add_tool` | `first + second` | Replaces `first` with the sum |
| `subtract_tool` | `first - second` | Replaces `first` with the difference |
| `multiply_tool` | `first * second` | Replaces `first` with the product |
| `divide_tool` | `first / second` | Replaces `first` with the quotient, unless the divisor is zero |
| `get_values` | Reports both numbers | Doesn't change `first` or `second` |

For example: **1000 → add 10 → 1010 → multiply by 10 → 10100**. I worked this out from the code to show how the state changes; it isn't saved output from a run.

## 3. ToolRuntime, Command and ToolMessage

The arithmetic tools read their two numbers from `runtime.state`. Each one returns a `Command(update=...)` that holds both:

1. The new value of `first`.
2. A `ToolMessage` that describes the result. It carries `runtime.tool_call_id`, which links it to the model's request for this tool.

So one return value gives two kinds of output: **working values for the program** and **a tool result for the model to read**.

Dividing by zero returns a message explaining the problem and leaves `first` as it was.

## 4. Checkpointing and the interactive loop

The math script uses `MemorySaver` with the thread ID `demo-1`; the middleware scripts use `InMemorySaver` with their own fixed thread IDs. Both keep the saved state (the **checkpoints**) in memory only, so it's gone when the program stops.

After the first call, `chat(message)` sends only the new user message, with the same thread ID. The saved state brings along the numbers and the conversation so far. The loop prints the final answer and the current numbers, and stops when you type `quit`, `exit` or `q`.

In short: tools do the actual work and change the state; middleware controls what happens around them.

## 5. Pitfalls in the example

| Observation | Why it matters |
|---|---|
| The numbers are declared as `int`, but division gives a decimal (float) | The declared types don't cover every value the state can hold |
| Some tools use different fallback values for `second` | Only the value set at the start, 10, is the same everywhere |
| The API key is read with `str()` around `os.getenv(...)` | If the key is missing, you get the text `"None"` instead of an error |
| The scripts call the model or start the input loop as soon as the file is loaded | Just importing them can send requests to the model or wait for typing |
