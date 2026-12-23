---
title: "I-F-01 LangChain 智能体"
unlisted: true
permalink: ai/ai_engineering/langchain_agents_tools_and_state_zh
---

[[langchain-agents-tools-and-state_en|I-F-01 English]] · [[artificial-intelligence/ai-agents/index|I-F AI 智能体]] · [[ai-engineering-overview_zh|I-C-01 AI 工程总览]]

**AI 智能体**（AI agent）是一个不只会聊天的语言模型：它可以决定去调用 **工具**（tool），也就是你程序里的普通函数，并使用它们的结果。**LangChain** 是一个用来搭建这种智能体的 Python 库。

这一篇讲智能体怎么调用工具、怎么保存自己的工作数据（它的 **状态**，state），以及怎么用 **检查点**（checkpointer）把状态从一条消息带到下一条。全篇用一个计算器智能体做例子，它的工具会修改两个数。控制工具周围发生的事情（日志、权限检查、重试）见 [[langchain-agent-middleware_zh|I-F-02 LangChain 智能体中间件]]。

示例脚本没有放进这些笔记。下面按当时记下来的内容描述它们；我没有再运行一遍。

## 1. 构建智能体与工具循环

这些示例用到了：

- `ChatOpenAI`：和模型的连接。
- `@tool`：把一个 Python 函数变成智能体能调用的工具。函数的说明（它的 docstring）告诉模型这个工具是干什么的。
- `create_agent`：用模型和它的工具搭出智能体。
- 消息：用户问了什么、模型回了什么、工具返回了什么。
- 检查点和 `thread_id`：让状态从一次调用延续到下一次，就像一个对话编号。

数学智能体使用 **`gpt-4o-mini`**；中间件示例使用 **`gpt-5-nano`**。

```mermaid
flowchart LR
  U["用户消息"] --> M["模型"]
  M -->|"请求调用工具"| T["工具"]
  T -->|"结果与状态更新"| M
  M -->|"不再调用工具"| A["最终回答"]
```

用户的请求先到模型。模型可能要求运行某个工具。工具返回一个结果，智能体根据结果继续工作，或者直接给出回答。所以对智能体的一次请求，可能包含好几次模型调用和好几次工具调用。工具是可选的：只给 `create_agent` 一个模型，它也能用。

## 2. 数学智能体中的自定义状态

`OperationState` 在标准的 `AgentState` 上加了两个字段：`first` 和 `second`。第一次调用时设置它们：

```python
first = 1000
second = 10
```

**系统消息**（给模型的固定指示）告诉它使用状态里的值，调用正确的算术工具，并把每次的结果存进 `first`。

| 工具 | 运算 | 对状态的影响 |
|---|---|---|
| `add_tool` | `first + second` | 把 `first` 换成和 |
| `subtract_tool` | `first - second` | 把 `first` 换成差 |
| `multiply_tool` | `first * second` | 把 `first` 换成积 |
| `divide_tool` | `first / second` | 把 `first` 换成商，除数为零时除外 |
| `get_values` | 报告两个数 | 不改 `first` 也不改 `second` |

例如：**1000 → 加 10 → 1010 → 乘以 10 → 10100**。这是我根据代码推出来的，用来说明状态怎么变化；它不是运行时保存下来的输出。

## 3. ToolRuntime、Command 与 ToolMessage

算术工具从 `runtime.state` 读出它们的两个数。每个工具返回一个 `Command(update=...)`，里面同时装着：

1. `first` 的新值。
2. 一条描述结果的 `ToolMessage`。它带着 `runtime.tool_call_id`，把它和模型对这个工具的请求对上号。

所以一个返回值给出两种输出：**给程序用的工作数据**，以及 **给模型读的工具结果**。

除以零时，返回一条说明问题的消息，`first` 保持原样。

## 4. 检查点与交互循环

数学脚本用 `MemorySaver`，线程 ID 是 `demo-1`；中间件脚本用 `InMemorySaver`，各有自己固定的线程 ID。两者都只把保存的状态（**检查点**，checkpoint）放在内存里，所以程序一停，它就没了。

第一次调用之后，`chat(message)` 只发新的用户消息，用的是同一个线程 ID。保存的状态会把那两个数和到目前为止的对话带过来。循环打印最终回答和当前的两个数，输入 `quit`、`exit` 或 `q` 时停止。

简单说：工具做实际的工作、改变状态；中间件控制它们周围发生的事情。

## 5. 示例中的陷阱

| 看到了什么 | 为什么重要 |
|---|---|
| 两个数声明为 `int`，但除法会得到小数（浮点数） | 声明的类型没法覆盖状态可能装的所有值 |
| 一些工具给 `second` 用了不同的后备值 | 只有开头设定的值 10 在各个工具里都一致 |
| 读取 API key 时在 `os.getenv(...)` 外面套了 `str()` | 如果 key 不存在，你会拿到文字 `"None"`，而不是一个报错 |
| 脚本一加载就调用模型或开始输入循环 | 光是导入它们，就可能向模型发请求，或者停下来等你打字 |
