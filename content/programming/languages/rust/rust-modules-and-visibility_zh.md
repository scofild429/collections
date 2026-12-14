---
title: "V.C.01 Rust 模块、可见性与导入"
unlisted: true
permalink: program/rust_modules_and_visibility_zh
---

[[rust-modules-and-visibility_en|V.C.01 English]] · [[programming/languages/rust/index|V.C.00 Rust]] · [[programming/languages/index|V.A–C.– 编程]]

Rust 代码如何拆分成模块和文件，哪些代码能看到哪些条目，以及 `use` 和 `pub use` 如何缩短路径。六个小项目逐步递进，从内联模块一直到同时包含库和二进制程序的包。类型与所有权见 [[rust-ownership-and-types_zh|V.C.02 Rust 所有权与类型]]。

## 1. 语法与可见性规则

| 写法 | 含义 |
|---|---|
| `mod garden { ... }` | 定义内联模块 |
| `mod garden;` | 声明一个模块，其内容在另一个文件中 |
| `pub mod garden;` | 以公开可见性声明该模块 |
| `use path::Item;` | 把已有条目引入当前作用域 |
| `pub use path::Item;` | 以公开路径重新导出（re-export）一个可访问的条目 |

条目默认是私有的。私有条目可以在定义它的模块及其后代模块中访问。把模块设为公开，并不会让其中每个条目都变成公开。公开的重新导出可以通过更短的路径暴露一个公开条目，而实现它的模块仍保持私有。参见 [Rust 可见性与私有性](https://doc.rust-lang.org/reference/visibility-and-privacy.html)。

第 2–7 节的每个例子都是一个独立的 Cargo 项目。每个代码块第一行的注释写明它属于哪个文件。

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

crate 根可以访问它的子模块 `garden`，但 `test` 必须对 `garden` 外部可见，所以需要 `pub`。函数和内联模块的定义末尾不加分号。参见[模块语法](https://doc.rust-lang.org/reference/items/modules.html)。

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

`network.rs` 本身就是模块的内容，所以不要再用 `mod network { ... }` 包一层。它仍然可以声明自己的子模块。文件不会自动成为模块树的一部分：是父模块中的声明把它接入模块树。常见的两种写法是 `network.rs` 或 `network/mod.rs`，但同一个模块不能两者并存。参见[把模块拆分到不同文件](https://doc.rust-lang.org/book/ch07-05-separating-modules-into-different-files.html)。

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

目录 `dep/` 存放子模块，由 `dep.rs` 声明它们。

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

`use` 既不声明模块，也不能绕过私有性。`crate::` 从当前 crate 的根开始，`self::` 从当前模块开始，`super::` 指父模块。参见[用 use 关键字把路径引入作用域](https://doc.rust-lang.org/book/ch07-04-bringing-paths-into-scope-with-the-use-keyword.html)。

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

调用方使用 `local::dep::test`。它不能从根模块写出 `local::dep::submod1::test`，因为 `submod1` 是私有的。公开的重新导出暴露了这个函数，却没有暴露那条模块路径。

## 7. 同时包含库和二进制程序的包

在普通的 Cargo 包中，`src/lib.rs` 和 `src/main.rs` 是**两个独立 crate** 的根。本例始终使用库名 `my_app`。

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

二进制程序通过库 crate 的名字导入，而不是写 `mod lib;`。这个名字默认取包名，并把连字符换成下划线；`Cargo.toml` 中的 `[lib] name` 可以改写它。

## 8. Edition

这些例子是为 edition 2021 写的，见第 7 节的 `Cargo.toml`。现在 `cargo new` 会写入 `edition = "2024"`；本篇的模块规则在两个 edition 中相同。2026-12-11 用 rustc 1.98.1 分别以 edition 2021 和 edition 2024 构建并运行了全部六个项目，没有警告。
