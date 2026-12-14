---
title: "I.I.02 LangChain Agent Middleware"
permalink: ai/ai_engineering/langchain_agent_middleware_en
---

[[langchain-agent-middleware_zh|I.I.02 中文版]] · [[artificial-intelligence/engineering/agents/index|I.I.00 Tool-using agents]] · [[ai-engineering-overview_en|I.F.01 AI Engineering Overview]]

Middleware controls how a LangChain agent runs: what happens around model and tool calls, which tools are allowed, how failures are retried or reported, and what gets logged. This note covers the hook types, the two ways to write middleware, the order in which layers run, and a customer-support example that combines seven layers. Agents, tools and state are covered in [[langchain-agents-tools-and-state_en|I.I.01 LangChain Agents, Tools and State]].

The example scripts are not part of these notes. The details below describe them as they were recorded; they were not re-run.

## 1. Lifecycle hooks and wrappers

| Hook or wrapper | When it runs | Example in these demonstrations |
|---|---|---|
| `before_agent` | At the start of an invocation | Logging and resetting counters |
| `before_model` | Before each model call | Trimming the message history |
| `after_model` | After each model call | Counting model calls |
| `after_agent` | When the invocation completes | Logging summaries and cost estimates |
| `wrap_model_call` | Around a model call | Printing before and after generation |
| `wrap_tool_call` | Around, or instead of, a tool call | Authorization, limits, retries and error handling |

A wrapper receives a `request` and a `handler`. Calling `handler(request)` passes the request to the next layer. A wrapper can do work before or after that call, call the handler again to retry, or return a result without calling it, which blocks the call.

## 2. Class-based and decorator-based middleware

The small demonstrations write the same middleware in two styles:

- A class that inherits from `AgentMiddleware`, with methods such as `wrap_tool_call`.
- A function decorated with `@wrap_tool_call`, `@wrap_model_call` or `@after_agent`.

Classes suit configurable or stateful policies; a decorated function is a compact way to write a single hook.

## 3. Execution order

Both wrapper demonstrations register a class first and a decorated function second, to show this nesting:

```text
Class wrapper: before
  Function wrapper: before
    Model or tool execution
  Function wrapper: after
Class wrapper: after
```

The first registered wrapper is the outer layer: requests travel inward and responses return outward. In general, before hooks run in registration order, after hooks run in reverse order, and the first wrapper is outermost ([LangChain middleware execution order](https://docs.langchain.com/oss/python/langchain/middleware/custom#execution-order)). Registration order therefore affects error handling, retry behavior and what a counter measures.

| Demonstration | What it shows |
|---|---|
| Model-call wrappers | Class and function wrappers print around model generation; the user asks for "hello world" |
| Tool-call wrappers | Class and function wrappers surround `system_error_tool`; the prompt asks the agent to report error code 500 |
| Completion hooks | Class and decorated completion hooks print `[OUTER]` and `[INNER]` labels to test the completion order |

- No output was saved for the completion-hook demonstration; its labels express the intended experiment, not an execution trace. Unlike a wrapper, an `after_agent` hook does not call a handler, so it does not nest execution.
- Asking for a tool in the prompt does not guarantee that the model calls it. The tool-wrapper demonstration prints the final reply so that you can check what actually happened.

## 4. A customer-support example

### 4.1 Business tools and access tiers

| Tool | Intended purpose | Access in this example |
|---|---|---|
| `check_order_status` | Return an order status | Basic and premium |
| `reset_password` | Return a password-reset confirmation | Basic and premium |
| `refund_order` | Return a refund confirmation | Premium only |
| `escalate_to_human` | Return a support-ticket confirmation | Premium only |
| `process_payment` | Return success, or raise an error for amounts above 1000 | Defined but not registered with the agent |

These functions return simulated responses. They do not look up orders, send emails, transfer money or create tickets.

### 4.2 Registered middleware

The agent registers these layers in this order:

1. **`LoggingMiddleware`** logs the start and end timestamps, and summarizes the retained messages and the messages that contain tool calls.
2. **`MessageTrimmingMiddleware(max_messages=20)`** removes the oldest messages with `RemoveMessage` when the history exceeds 20 messages. The class default is 10; this agent overrides it.
3. **`ToolAuthorizationMiddleware(user_tier=...)`** checks the tool name and returns an access-denied `ToolMessage` when a basic user requests a premium tool.
4. **`CostTrackingMiddleware`** keeps per-turn and cumulative counters and prints illustrative costs.
5. **`RateLimitingMiddleware`** resets at the start of each invocation and allows up to five tool calls before it returns a limit message.
6. **`handle_tool_errors`** logs tool execution and converts caught exceptions into `ToolMessage` responses, truncating the exception text to 100 characters.
7. **`retry_tool_calls`** calls the handler up to three times, waiting one second before the second attempt and two seconds before the third.

The layers that act on tool calls nest in registration order, so a tool request passes through them from the outside in:

```mermaid
flowchart LR
  M["Model requests a tool"] --> A["3. ToolAuthorizationMiddleware"]
  A --> R["5. RateLimitingMiddleware"]
  R --> E["6. handle_tool_errors"]
  E --> T["7. retry_tool_calls"]
  T --> X["Tool function"]
```

The interactive agent starts as a **basic** user and reuses the thread ID `interactive-demo-1`. It skips blank input, prints the final assistant response, and exits on `quit`, `exit` or `q`.

### 4.3 How the policies interact

- **Authorization and execution:** returning a denial message without calling `handler` prevents the protected tool from running. The retry function also skips retries for exceptions whose text contains "Access denied" or "requires premium"; however, the authorization middleware here returns a message rather than raising such an exception.
- **Retries and error conversion:** a retry only happens when an exception reaches the retry layer. If an inner layer converted the error into a normal response, the retry logic could not detect the failure through its `except` branch. Here the retry wrapper sits inside the error-handling wrapper, so exceptions reach it first; it makes at most three attempts and then returns its own tool message.
- **Limits and retries:** the limiter sits outside the retry handling, so it counts outer tool requests, not the attempts inside a retry. A limit on outer calls is not a limit on every underlying attempt.
- **State and trimming:** checkpointing preserves the conversation state, while trimming removes older messages from it. The two complement each other, but retaining state does not mean keeping the whole conversation forever.
- **Observability and cost:** logs describe the execution; counters estimate resource use. The example charges fixed amounts of `0.01` per model call and `0.001` per tool call. These are illustrative constants, not real provider pricing or token-based billing.

## 5. Pitfalls in the example

| Observation | Why it matters |
|---|---|
| Tool counters are incremented only in a method named `after_tool`, which nothing in the file calls | `after_tool` is not a documented `AgentMiddleware` lifecycle hook; count tool calls in `wrap_tool_call` or `awrap_tool_call` |
| The log counts messages that contain tool calls, not the length of each `tool_calls` list | A message with several calls counts once, and retained earlier turns may be counted too |
| `max_retries = 3` means three attempts in total | The final message says "3 retries", although only two attempts are repeats |
| `process_payment` raises on large amounts but is not registered | The intended failure case is not available to this agent |
| History is trimmed by message count, oldest first | It can drop the initial context or separate a tool-call message from its result; a message count is not a token count |
| A comment in the model-wrapper demonstration says a tool is needed for a valid agent | Tools are optional in `create_agent`; a model-only agent is valid |
| The support script prints "Production-ready" | That is a string in the source, not evidence of production validation |
| The middleware counters live on object instances | The examples show serial interactive use; they do not show the counters isolated across concurrent invocations |
