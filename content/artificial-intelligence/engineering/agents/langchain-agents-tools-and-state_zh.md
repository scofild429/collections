---
title: "I.I.01 LangChain 智能体、工具与状态"
unlisted: true
permalink: ai/ai_engineering/langchain_agents_tools_and_state_zh
---

[[langchain-agents-tools-and-state_en|I.I.01 English]] · [[artificial-intelligence/engineering/agents/index|I.I.00 智能体与工具调用]] · [[ai-engineering-overview_zh|I.F.01 AI 工程总览]]

LangChain 智能体（agent）如何调用工具、在智能体状态中保存自己的工作数据，以及如何用检查点（checkpointer）把状态带到后续轮次。贯穿全篇的例子是一个计算器智能体，它的工具会更新两个操作数。控制工具周围的执行过程（日志、授权、重试）见 [[langchain-agent-middleware_zh|I.I.02 LangChain 智能体中间件]]。

示例脚本不在这些笔记中。下面的细节按当初的记录描述这些脚本，没有重新运行。

## 1. 构建智能体与工具循环

这些示例组合了：

- `ChatOpenAI`：模型接口。
- `@tool`：把 Python 函数暴露为智能体的工具；它的 docstring 告诉模型这个工具的用途。
- `create_agent`：用模型和工具构建智能体。
- 消息：用户请求、模型回复和工具结果。
- 检查点和 `thread_id`：让状态在多次调用之间延续。

数学智能体使用 **`gpt-4o-mini`**；中间件示例使用 **`gpt-5-nano`**。

```mermaid
flowchart LR
  U["用户消息"] --> M["模型"]
  M -->|"请求调用工具"| T["工具"]
  T -->|"结果与状态更新"| M
  M -->|"不再调用工具"| A["最终回答"]
```

用户请求到达模型；模型可能请求调用某个工具；工具产生结果；智能体用这个结果继续执行或给出回答。因此，一次智能体调用可能包含多次模型调用和工具调用。工具是可选的：只给 `create_agent` 一个模型，也能构建出有效的智能体。

## 2. 数学智能体中的自定义状态

`OperationState` 在 `AgentState` 的基础上增加了两个字段：`first` 和 `second`。第一次调用时设置：

```python
first = 1000
second = 10
```

系统消息要求模型直接使用状态中的值，调用相应的算术工具，并用每次的结果更新 `first`。

| 工具 | 运算 | 对状态的影响 |
|---|---|---|
| `add_tool` | `first + second` | 用和替换 `first` |
| `subtract_tool` | `first - second` | 用差替换 `first` |
| `multiply_tool` | `first * second` | 用积替换 `first` |
| `divide_tool` | `first / second` | 用商替换 `first`，除数为零时除外 |
| `get_values` | 报告两个操作数 | 不显式更新自定义状态 |

例如：**1000 → 加 10 → 1010 → 乘以 10 → 10100**。这个序列是根据代码推出来、用于解释状态变化的，并不是实际捕获的输出。

## 3. ToolRuntime、Command 与 ToolMessage

算术工具从 `runtime.state` 读取操作数。每个工具返回一个 `Command(update=...)`，其中同时包含：

1. `first` 的新值。
2. 一条 `ToolMessage`，描述结果并带上 `runtime.tool_call_id`，把它与模型的工具请求对应起来。

因此一个返回值产生两种输出：**供程序读取的工作状态**，以及**供模型读取的工具结果**。

除以零时返回一条解释性的工具消息，`first` 保持不变。

## 4. 检查点与交互循环

数学脚本使用 `MemorySaver`，线程 ID 为 `demo-1`；中间件脚本使用 `InMemorySaver`，各自有固定的线程 ID。两者都把检查点保存在内存中，状态只在进程存活期间有效；它们不是能跨重启保存的持久存储。

第一次调用之后，`chat(message)` 只传入新的用户消息，并使用同一个线程配置。检查点中的状态把操作数和对话延续下去。循环打印最终回复和当前的操作数，输入 `quit`、`exit` 或 `q` 时退出。

工具实现业务动作和状态变化；中间件控制它们周围的执行过程。

## 5. 示例中的陷阱

| 现象 | 为什么重要 |
|---|---|
| 操作数标注为 `int`，但除法产生浮点数 | schema 不能描述状态可能保存的所有值 |
| 一些工具中 `second` 的默认回退值不一致 | 只有显式初始化的值 10 在各处相同 |
| 读取 API key 时对 `os.getenv(...)` 套用了 `str()` | 环境变量缺失时会变成字符串 `"None"`，而不是报错 |
| 脚本在模块顶层执行模型调用或交互循环 | 导入它们就可能发出模型请求或等待输入 |
