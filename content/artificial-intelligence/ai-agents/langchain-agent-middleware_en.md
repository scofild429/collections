---
title: "I-F-02 LangChain Middleware"
permalink: ai/ai_engineering/langchain_agent_middleware_en
---

[[langchain-agent-middleware_zh|I-F-02 中文版]] · [[artificial-intelligence/ai-agents/index|I-F AI agents]] · [[ai-engineering-overview_en|I-C-01 AI Engineering Overview]]

**Middleware** is code that sits between a LangChain agent and the things it calls, a bit like a security guard and a receptionist at a front desk. It decides what happens around each call to the model or a tool: which tools a user may use, how failures are retried or reported, and what gets written to the log.

This page covers the kinds of hooks, the two ways to write middleware, the order in which the layers run, and a customer-support example with seven layers. Agents, tools and state are covered in [[langchain-agents-tools-and-state_en|I-F-01 LangChain Agents, Tools and State]].

The example scripts aren't included in these notes. What follows describes them as they were written down at the time; I didn't run them again.

## 1. Lifecycle hooks and wrappers

| Hook or wrapper | When it runs | Example in these demonstrations |
|---|---|---|
| `before_agent` | When a request to the agent starts | Logging and resetting counters |
| `before_model` | Before each model call | Shortening the message history |
| `after_model` | After each model call | Counting model calls |
| `after_agent` | When the request to the agent is finished | Logging summaries and cost estimates |
| `wrap_model_call` | Around a model call | Printing before and after the model writes its reply |
| `wrap_tool_call` | Around, or instead of, a tool call | Permission checks, limits, retries and error handling |

A **hook** is a function that runs at a fixed moment. A **wrapper** goes further: it gets a `request` and a `handler`. Calling `handler(request)` passes the request on to the next layer. A wrapper can do work before or after that call, call the handler again to retry, or return a result without calling it at all, which blocks the call.

## 2. Class-based and decorator-based middleware

The small demos write the same middleware in two ways:

- A class based on `AgentMiddleware`, with methods such as `wrap_tool_call`.
- A plain function marked with `@wrap_tool_call`, `@wrap_model_call` or `@after_agent`.

A class is the better fit when the rule has settings or needs to remember things; a marked function is a short way to write a single hook.

## 3. Execution order

Both wrapper demos add a class first and a marked function second, to show how they nest inside each other:

```text
Class wrapper: before
  Function wrapper: before
    Model or tool execution
  Function wrapper: after
Class wrapper: after
```

Think of the layers as an onion. The first wrapper you add is the outer skin: requests travel inwards through the layers, and replies come back outwards. In general, "before" hooks run in the order you added them, "after" hooks run in reverse order, and the first wrapper is the outermost ([LangChain middleware execution order](https://docs.langchain.com/oss/python/langchain/middleware/custom#execution-order)). So the order you add them in changes how errors are handled, how retries behave and what a counter actually counts.

| Demonstration | What it shows |
|---|---|
| Model-call wrappers | A class wrapper and a function wrapper print before and after the model replies; the user asks for "hello world" |
| Tool-call wrappers | A class wrapper and a function wrapper surround `system_error_tool`; the prompt asks the agent to report error code 500 |
| Completion hooks | A class hook and a marked function print `[OUTER]` and `[INNER]` labels, to test which finishes first |

- No output was saved for the completion-hook demo. The labels show what the experiment was meant to test, not what actually ran. Unlike a wrapper, an `after_agent` hook doesn't call a handler, so nothing runs "inside" it.
- Asking for a tool in the prompt doesn't guarantee the model will call it. The tool-wrapper demo prints the final reply so you can check what really happened.

## 4. A customer-support example

### 4.1 Business tools and access tiers

| Tool | Intended purpose | Access in this example |
|---|---|---|
| `check_order_status` | Reply with an order's status | Basic and premium |
| `reset_password` | Confirm a password reset | Basic and premium |
| `refund_order` | Confirm a refund | Premium only |
| `escalate_to_human` | Confirm a support ticket for a person to handle | Premium only |
| `process_payment` | Report success, or fail for amounts above 1000 | Written but never given to the agent |

These functions only pretend. They don't look up orders, send emails, move money or create tickets.

### 4.2 Registered middleware

The agent adds these layers in this order:

1. **`LoggingMiddleware`** logs the start and end times, and summarizes the messages kept and the ones that contain tool calls.
2. **`MessageTrimmingMiddleware(max_messages=20)`** deletes the oldest messages with `RemoveMessage` once the history is longer than 20 messages. The class would use 10 by default; this agent sets 20.
3. **`ToolAuthorizationMiddleware(user_tier=...)`** checks which tool is being called and returns an "access denied" `ToolMessage` when a basic user asks for a premium tool.
4. **`CostTrackingMiddleware`** keeps counters for each turn and in total, and prints made-up costs.
5. **`RateLimitingMiddleware`** starts from zero on every request and allows up to five tool calls before it answers with a "limit reached" message.
6. **`handle_tool_errors`** logs tool calls and turns any error it catches into a `ToolMessage`, cutting the error text to 100 characters.
7. **`retry_tool_calls`** tries the call up to three times, waiting one second before the second try and two seconds before the third.

The layers that handle tool calls nest in the order they were added, so a tool request passes through them from the outside in:

```mermaid
flowchart LR
  M["Model requests a tool"] --> A["3. ToolAuthorizationMiddleware"]
  A --> R["5. RateLimitingMiddleware"]
  R --> E["6. handle_tool_errors"]
  E --> T["7. retry_tool_calls"]
  T --> X["Tool function"]
```

The interactive agent starts you as a **basic** user and always uses the thread ID `interactive-demo-1`. It ignores empty input, prints the agent's final answer and stops when you type `quit`, `exit` or `q`.

### 4.3 How the policies interact

- **Permission checks and running the tool:** returning a "denied" message without calling `handler` stops the protected tool from running at all. The retry function also doesn't retry errors whose text contains "Access denied" or "requires premium". But the permission layer here returns a message; it never raises such an error.
- **Retries and catching errors:** a retry only happens when an error actually reaches the retry layer. If a layer further in had already turned the error into a normal reply, the retry code's `except` branch would never see it. Here the retry wrapper sits inside the error-handling wrapper, so errors reach it first. It tries at most three times and then returns its own tool message.
- **Limits and retries:** the limiter sits outside the retry layer, so it counts tool requests from the outside, not each try inside a retry. Five allowed calls can mean more than five actual attempts.
- **Saved state and trimming:** the checkpointer keeps the conversation, and trimming deletes older messages from it. They work together, but keeping state doesn't mean keeping the whole conversation forever.
- **Logs and costs:** logs describe what happened; counters estimate how much was used. The example charges a fixed `0.01` per model call and `0.001` per tool call. These are made-up numbers, not a provider's real prices, which depend on the amount of text.

## 5. Pitfalls in the example

| Observation | Why it matters |
|---|---|
| The tool counters only go up in a method called `after_tool`, which nothing in the file ever calls | `after_tool` isn't one of the documented `AgentMiddleware` hooks; count tool calls in `wrap_tool_call` or `awrap_tool_call` instead |
| The log counts messages that contain tool calls, not how many calls each `tool_calls` list holds | A message with several calls counts once, and earlier turns still in the history may be counted again |
| `max_retries = 3` means three tries in total | The final message says "3 retries", but only two of the tries are repeats |
| `process_payment` fails on large amounts, but is never given to the agent | The failure it was meant to show can't happen with this agent |
| The history is trimmed by number of messages, oldest first | It can drop the opening instructions, or split a tool request from its result; and a message count isn't a count of text (tokens) |
| A comment in the model-wrapper demo says an agent needs a tool | Tools are optional in `create_agent`; an agent with just a model works |
| The support script prints "Production-ready" | That's just text in the code, not proof that it was tested for real use |
| The middleware counters are stored on the middleware objects themselves | The examples only show one conversation at a time; they don't show what happens to the counters when several run at once |
