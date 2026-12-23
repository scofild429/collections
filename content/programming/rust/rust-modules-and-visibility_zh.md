---
title: "V-C-01 Rust 模块与可见性"
unlisted: true
permalink: program/rust_modules_and_visibility_zh
---

[[rust-modules-and-visibility_en|V-C-01 English]] · [[programming/rust/index|V-C Rust]] · [[programming/index|V 编程]]

Rust 程序变大之后，你会把它拆成一个个 **模块**（module）。模块是有名字的部分，可以放在单独的文件里，有点像一本书的各个章节。

这一篇讲模块怎么对应到文件、哪些代码能看到哪些条目，以及 `use` 和 `pub use` 怎么给东西起更短的名字。六个小项目一步步往上搭，从一个文件里的模块，一直到同时包含库和程序的包。类型与所有权见 [[rust-ownership-and-types_zh|V-C-02 Rust 所有权与类型]]。

## 1. 语法与可见性规则

| 写法 | 含义 |
|---|---|
| `mod garden { ... }` | 定义一个内联模块（直接写在这里） |
| `mod garden;` | 声明一个模块，它的内容在另一个文件里 |
| `pub mod garden;` | 声明这个模块，并让它公开可见 |
| `use path::Item;` | 让一个已有条目在这里可以用短名字访问 |
| `pub use path::Item;` | 用一条新的公开路径把条目提供给别人（重新导出，re-export） |

除非你标上 `pub`，否则一切都是 **私有的**。私有条目可以在定义它的模块里用，也可以在这个模块里面的模块里用。把一个模块设为公开，并不会让它里面的所有东西都公开。公开的重新导出让外面的人能通过一条更短的路径拿到某个条目，而它真正所在的模块仍然是私有的。参见 [Rust 可见性与私有性](https://doc.rust-lang.org/reference/visibility-and-privacy.html)。

第 2–7 节的每个例子都是一个独立的 Cargo 项目（Cargo 是 Rust 的构建工具）。每个代码块第一行的注释写着它是哪个文件。

## 2. 内联模块

```rust
// src/main.rs
mod garden {
    pub fn test() {}
}

fn main() {
    garden::test();
}
```

一个 **crate** 就是一个 Rust 库或程序，它的 **根**（root）是它开始的那个文件，这里是 `main.rs`。根能看到它的子模块 `garden`。但 `test` 是从 `garden` 外面调用的，所以需要 `pub`。完整写出来的函数和模块末尾不加分号。参见[模块语法](https://doc.rust-lang.org/reference/items/modules.html)。

## 3. 位于单独文件中的模块

```text
src/
├── main.rs
└── network.rs
```

```rust
// src/network.rs
pub fn test() {}
```

```rust
// src/main.rs
mod network;

fn main() {
    network::test();
}
```

`network.rs` 本身就已经是模块里面的内容了，所以不要再用 `mod network { ... }` 包一层。它仍然可以声明自己的模块。一个文件并不会因为存在就成为程序的一部分：是父模块里的 `mod network;` 这一行把它接进来的。模块的文件可以是 `network.rs`，也可以是 `network/mod.rs`，但不能两个都有。参见[把模块拆分到不同文件](https://doc.rust-lang.org/book/ch07-05-separating-modules-into-different-files.html)。

## 4. 同名目录中的子模块

```text
src/
├── main.rs
├── dep.rs
└── dep/
    ├── submod1.rs
    └── submod2.rs
```

```rust
// src/dep/submod1.rs
pub fn test() {}
```

```rust
// src/dep/submod2.rs
// 留给另一个子模块。
```

```rust
// src/dep.rs
pub mod submod1;
pub mod submod2;
```

```rust
// src/main.rs
mod dep;

fn main() {
    dep::submod1::test();
}
```

文件夹 `dep/` 里放着子模块，由 `dep.rs` 来声明它们。

## 5. 用 use 缩短路径

保留第 4 节的文件，把 `src/main.rs` 换成：

```rust
// src/main.rs
mod dep;
use crate::dep::submod1::test;

fn main() {
    test();
}
```

`use` 只是建一个捷径。它不会创建模块，也绕不过私有性。以 `crate::` 开头的路径从 crate 的根开始，`self::` 从当前模块开始，`super::` 从父模块开始。参见[用 use 关键字把路径引入作用域](https://doc.rust-lang.org/book/ch07-04-bringing-paths-into-scope-with-the-use-keyword.html)。

## 6. 从私有实现模块重新导出

```text
src/
├── main.rs
├── local.rs
└── local/
    ├── dep.rs
    └── dep/
        ├── submod1.rs
        └── submod2.rs
```

```rust
// src/local/dep/submod1.rs
pub fn test() {}
```

```rust
// src/local/dep/submod2.rs
// 留给另一个子模块。
```

```rust
// src/local/dep.rs
mod submod1;
mod submod2;
pub use self::submod1::test;
```

```rust
// src/local.rs
pub mod dep;
```

```rust
// src/main.rs
mod local;
use crate::local::dep::test;

fn main() {
    test();
}
```

调用方用的是 `local::dep::test`。它不能从根模块写 `local::dep::submod1::test`，因为 `submod1` 是私有的。公开的重新导出把这个函数展示给外面，却不暴露它真正定义在哪里。

## 7. 同时包含库和二进制程序的包

在普通的 Cargo 包里，`src/lib.rs`（库）和 `src/main.rs`（程序）是**两个独立 crate** 的根。这个例子从头到尾都把库叫作 `my_app`。

```toml
# Cargo.toml
[package]
name = "my_app"
version = "0.1.0"
edition = "2021"
```

```text
src/
├── main.rs
├── lib.rs
├── dep.rs
└── dep/
    ├── submod1.rs
    └── submod2.rs
```

```rust
// src/dep/submod1.rs
pub fn test() {}
```

```rust
// src/dep/submod2.rs
// 留给另一个子模块。
```

```rust
// src/dep.rs
mod submod1;
mod submod2;
pub use self::submod1::test;
```

```rust
// src/lib.rs
pub mod dep;
```

```rust
// src/main.rs
use my_app::dep::test;

fn main() {
    test();
}
```

程序是通过库的 crate 名字来用这个库的，而不是写 `mod lib;`。这个名字默认就是包名，只是把连字符换成下划线。`Cargo.toml` 里的 `[lib] name` 可以改掉它。

## 8. Edition

Rust 的 **edition** 是一套每隔几年更新一次的语言规则。这些例子是按 edition 2021 写的，第 7 节的 `Cargo.toml` 里能看到。现在 `cargo new` 会写 `edition = "2024"`，但这一篇讲的模块规则在两个 edition 里是一样的。我在 2026-12-11 用 rustc 1.98.1，分别以 edition 2021 和 edition 2024 构建并运行了全部六个项目，没有任何警告。
