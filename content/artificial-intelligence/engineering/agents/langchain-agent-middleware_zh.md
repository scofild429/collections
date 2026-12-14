---
title: "I.I.02 LangChain 智能体中间件"
unlisted: true
permalink: ai/ai_engineering/langchain_agent_middleware_zh
---

[[langchain-agent-middleware_en|I.I.02 English]] · [[artificial-intelligence/engineering/agents/index|I.I.00 智能体与工具调用]] · [[ai-engineering-overview_zh|I.F.01 AI 工程总览]]

中间件（middleware）控制 LangChain 智能体的运行方式：模型调用和工具调用前后做什么，允许使用哪些工具，失败时如何重试或报告，以及记录哪些日志。本篇介绍钩子的类型、编写中间件的两种方式、各层的执行顺序，以及一个组合了七层中间件的客服示例。智能体、工具和状态见 [[langchain-agents-tools-and-state_zh|I.I.01 LangChain 智能体、工具与状态]]。

示例脚本不在这些笔记中。下面的细节按当初的记录描述这些脚本，没有重新运行。

## 1. 生命周期钩子与包装器

| 钩子或包装器 | 何时运行 | 这些演示中的例子 |
|---|---|---|
| `before_agent` | 一次调用开始时 | 记录日志、重置计数器 |
| `before_model` | 每次模型调用之前 | 裁剪消息历史 |
| `after_model` | 每次模型调用之后 | 统计模型调用次数 |
| `after_agent` | 一次调用结束时 | 记录摘要和成本估算 |
| `wrap_model_call` | 包裹一次模型调用 | 在生成前后打印信息 |
| `wrap_tool_call` | 包裹或代替一次工具调用 | 授权、限流、重试和错误处理 |

包装器接收一个 `request` 和一个 `handler`。调用 `handler(request)` 会把请求交给下一层。包装器可以在这次调用之前或之后做事情，可以再次调用 handler 来重试，也可以不调用它而直接返回结果，从而阻止这次调用。

## 2. 基于类和基于装饰器的中间件

这些小演示用两种风格编写同样的中间件：

- 继承 `AgentMiddleware` 的类，带有 `wrap_tool_call` 等方法。
- 用 `@wrap_tool_call`、`@wrap_model_call` 或 `@after_agent` 装饰的函数。

类适合可配置或有状态的策略；装饰的函数是编写单个钩子的简洁方式。

## 3. 执行顺序

两个包装器演示都先注册一个类，再注册一个装饰的函数，用来展示下面的嵌套关系：

```text
Class wrapper: before
  Function wrapper: before
    Model or tool execution
  Function wrapper: after
Class wrapper: after
```

（类包装器在外层，函数包装器在内层，中间是模型或工具的执行。）

第一个注册的包装器是最外层：请求由外向内传递，响应由内向外返回。一般规律是：before 钩子按注册顺序运行，after 钩子按相反顺序运行，第一个包装器在最外层（[LangChain 中间件执行顺序](https://docs.langchain.com/oss/python/langchain/middleware/custom#execution-order)）。因此注册顺序会影响错误处理、重试行为以及计数器统计的内容。

| 演示 | 展示的内容 |
|---|---|
| 模型调用包装器 | 类和函数包装器在模型生成前后打印信息；用户请求输出 "hello world" |
| 工具调用包装器 | 类和函数包装器包裹 `system_error_tool`；提示词要求智能体报告错误码 500 |
| 完成钩子 | 类和装饰器形式的完成钩子打印 `[OUTER]` 和 `[INNER]` 标签，用来检验完成时的顺序 |

- 完成钩子的演示没有保存输出；那些标签表达的是预期的实验设计，而不是执行记录。与包装器不同，`after_agent` 钩子不会调用 handler，所以它不会形成嵌套执行。
- 在提示词中要求使用某个工具，并不保证模型真的会调用它。工具包装器演示会打印最终回复，方便检查实际发生了什么。

## 4. 客服示例

### 4.1 业务工具与访问等级

| 工具 | 预期用途 | 本例中的访问权限 |
|---|---|---|
| `check_order_status` | 返回订单状态 | 基础用户和高级用户 |
| `reset_password` | 返回密码重置确认 | 基础用户和高级用户 |
| `refund_order` | 返回退款确认 | 仅高级用户 |
| `escalate_to_human` | 返回客服工单确认 | 仅高级用户 |
| `process_payment` | 返回成功；金额超过 1000 时抛出错误 | 已定义，但没有注册到智能体 |

这些函数返回的是模拟的响应。它们并不会真正查询订单、发送邮件、转账或创建工单。

### 4.2 注册的中间件

智能体按以下顺序注册这些层：

1. **`LoggingMiddleware`** 记录开始和结束的时间戳，并汇总保留的消息以及包含工具调用的消息。
2. **`MessageTrimmingMiddleware(max_messages=20)`** 在历史超过 20 条消息时，用 `RemoveMessage` 删除最早的消息。类的默认值是 10；这个智能体覆盖了它。
3. **`ToolAuthorizationMiddleware(user_tier=...)`** 检查工具名称；基础用户请求高级工具时，返回一条拒绝访问的 `ToolMessage`。
4. **`CostTrackingMiddleware`** 维护每轮和累计的计数器，并打印示意性的成本。
5. **`RateLimitingMiddleware`** 在每次调用开始时重置，最多允许五次工具调用，之后返回限流消息。
6. **`handle_tool_errors`** 记录工具执行情况，把捕获的异常转换成 `ToolMessage` 响应，并把异常文本截断为 100 个字符。
7. **`retry_tool_calls`** 最多调用 handler 三次，第二次尝试前等待一秒，第三次尝试前等待两秒。

作用于工具调用的各层按注册顺序嵌套，所以一次工具请求会由外向内依次经过它们：

```mermaid
flowchart LR
  M["模型请求调用工具"] --> A["3. ToolAuthorizationMiddleware"]
  A --> R["5. RateLimitingMiddleware"]
  R --> E["6. handle_tool_errors"]
  E --> T["7. retry_tool_calls"]
  T --> X["工具函数"]
```

交互式智能体以**基础**用户身份启动，并复用线程 ID `interactive-demo-1`。它跳过空白输入，打印助手的最终回复，输入 `quit`、`exit` 或 `q` 时退出。

### 4.3 各项策略如何相互作用

- **授权与执行：**不调用 `handler` 而直接返回拒绝消息，可以阻止受保护的工具运行。重试函数对文本中包含 "Access denied" 或 "requires premium" 的异常也不会重试；不过，这里的授权中间件返回的是消息，而不是抛出这类异常。
- **重试与错误转换：**只有异常到达重试层时才会发生重试。如果内层已经把错误转换成正常的响应，重试逻辑就无法通过它的 `except` 分支发现失败。这里重试包装器位于错误处理包装器的内层，所以异常会先到达它；它最多尝试三次，然后返回自己的工具消息。
- **限流与重试：**限流器位于重试处理的外层，所以它统计的是外层的工具请求，而不是一次重试内部的各次尝试。对外层调用次数的限制，并不等于对每次底层尝试的限制。
- **状态与裁剪：**检查点保存对话状态，裁剪则从这个状态中删除较早的消息。两者相互补充，但保存状态并不意味着永远保留整段对话。
- **可观测性与成本：**日志描述执行过程；计数器估算资源用量。示例按固定金额计费：每次模型调用 `0.01`，每次工具调用 `0.001`。这些是示意性的常数，不是真实的服务商价格，也不是按 token 计费。

## 5. 示例中的陷阱

| 现象 | 为什么重要 |
|---|---|
| 工具计数器只在名为 `after_tool` 的方法中递增，而文件中没有任何地方调用它 | `after_tool` 不是文档中的 `AgentMiddleware` 生命周期钩子；应在 `wrap_tool_call` 或 `awrap_tool_call` 中统计工具调用 |
| 日志统计的是包含工具调用的消息条数，而不是每条消息中 `tool_calls` 列表的长度 | 一条消息里有多个调用也只算一次，而且保留下来的早期轮次也可能被算进去 |
| `max_retries = 3` 表示总共尝试三次 | 最后的消息说 "3 retries"，但其中只有两次是重复尝试 |
| `process_payment` 在金额较大时抛出异常，但没有被注册 | 预期的失败场景在这个智能体中无法触发 |
| 按消息条数裁剪历史，先删最早的 | 可能丢掉最初的上下文，或者把工具调用消息和它的结果拆开；消息条数也不等于 token 数 |
| 模型包装器演示中的注释说，智能体必须有工具才有效 | 在 `create_agent` 中工具是可选的；只有模型的智能体也是有效的 |
| 客服脚本打印 "Production-ready" | 这只是源代码中的一个字符串，不能证明经过了生产验证 |
| 中间件的计数器保存在对象实例上 | 示例展示的是串行的交互使用；并没有展示并发调用时计数器彼此隔离 |
