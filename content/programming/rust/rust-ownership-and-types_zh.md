---
title: "V-C-02 所有权与类型"
unlisted: true
permalink: program/rust_ownership_and_types_zh
---

[[rust-ownership-and-types_en|V-C-02 English]] · [[programming/rust/index|V-C Rust]] · [[programming/index|V 编程]]

Rust 是一种编程语言，它在程序运行之前就检查内存用得是否安全。它的核心思想是 **所有权**（ownership）：每个值都只有一个主人，主人一离开，值就被清理掉。

这一篇回答大多数人刚开始都会困惑的四个问题。`let b = a` 什么时候复制一个值，什么时候移动它？切片是什么？方法里的 `Self`、`self`、`&self` 和 `&mut self` 各是什么意思？为什么结构体不会自动拥有它字段的能力（trait）？模块见 [[rust-modules-and-visibility_zh|V-C-01 Rust 模块、可见性与导入]]，trait 对象见 [[rust-trait-objects_zh|V-C-03 Rust trait 对象]]。

## 1. Copy：复制与移动

**trait** 是一个类型可以拥有的、有名字的能力。`let b = a` 是复制还是移动，取决于一个 trait：`Copy`。“简单类型都复制”这个说法太粗了。整数、小数、`bool`、`char` 和共享引用 `&T` 有 `Copy`；`String`、`Vec<T>` 和可变引用 `&mut T` 没有。数组 `[T; N]` 在它的元素类型有 `Copy` 时（`T: Copy`）也有 `Copy`。**移动**（move）之后，旧的名字就不能再用了，因为这个值现在归新名字所有。

```rust
fn main() {
    let a = 42;
    let b = a; // i32 实现了 Copy
    assert_eq!(a, b); // a 仍然可用

    let first = String::from("hello");
    let second = first; // 移动所有权
    // println!("{first}"); // 会编译失败：first 已被移动
    assert_eq!(second, "hello");
}
```

`Copy` 会自动复制，不需要你写任何代码。`Clone` 只有在你自己调用 `.clone()` 时才复制。你自己的类型满足条件时也可以有 `Copy`：它必须同时有 `Clone`，所有字段都必须是 `Copy`，而且不能有 `Drop`（自定义的清理代码）。参见 [Copy 文档](https://doc.rust-lang.org/std/marker/trait.Copy.html)。

## 2. 切片 [T] 与切片引用 &[T]

| 写法 | 含义 |
|---|---|
| `[T; N]` | 数组；长度 `N` 是类型的一部分 |
| `[T]` | 切片：一串元素，要到程序运行时才知道有多长。所以它是一种动态大小类型（DST） |
| `&[T]` | 共享切片引用：元素从哪里开始，再加上一共有几个 |
| `&mut [T]` | 可变切片引用：同上，但可以修改元素 |

**切片**（slice）是看向别人拥有的一个列表中某一段的视图，就像一扇看向一排盒子的窗户。单独的 `[]` 并不是什么“父类型”。在 `[T]` 里，`T` 是元素类型。长度不是切片类型的一部分，但引用会在程序运行时带着它。切片并不拥有它的元素。

```rust
fn total(values: &[i32]) -> i32 {
    values.iter().sum()
}

fn main() {
    let values = [10, 20, 30, 40];
    let slice: &[i32] = &values[1..3];
    assert_eq!(slice.len(), 2);
    assert_eq!(total(slice), 50);
    assert_eq!(total(&values), 100);
}
```

参见 [Rust 切片类型](https://doc.rust-lang.org/reference/types/slice.html)。

## 3. Self、self、&self 与 &mut self

| 写法 | 含义 |
|---|---|
| `Self` | 在 `impl` 里，指你正在给它写方法的那个类型。在 trait 里，指拥有这个 trait 的任何类型 |
| `self` | 方法接收值本身。没有 `Copy` 的类型通常会被移动进方法，之后就不能再用了 |
| `&self` | 方法借用这个值来读它 |
| `&mut self` | 方法借用这个值来改它 |

`Self`（大写 S）是一个类型名，不是用来创建值的操作。你可以用 `Self { ... }` 构造一个结构体，或者把 `Self` 用作返回类型。`self`（小写 s）并不会“转换”什么，它只是调用方法的那个值。这个值会怎样，取决于方法本身。对于有 `Copy` 的类型，调用一个 `self` 方法可能只是复制一下这个值。

```rust
struct Counter {
    value: i32,
}

impl Counter {
    fn new() -> Self {
        Self { value: 0 }
    }

    fn value(&self) -> i32 {
        self.value
    }

    fn increment(&mut self) {
        self.value += 1;
    }

    fn into_value(self) -> i32 {
        self.value
    }
}

fn main() {
    let mut counter = Counter::new();
    counter.increment();
    assert_eq!(counter.value(), 1);
    assert_eq!(counter.into_value(), 1); // 消耗 counter
}
```

参见 [Rust 方法语法](https://doc.rust-lang.org/book/ch05-03-method-syntax.html)。

## 4. trait 不会从字段“继承”

就算每个字段都有某个 trait，外面包着它们的结构体或枚举也不会自动拥有它。

- 对 `Debug`、`Clone`、`PartialEq` 这类常见的 trait，你可以用 `#[derive(...)]` 让编译器替你写代码，只要字段满足这个 trait 的要求就行。
- 你自己的 trait 通常要手写一个 `impl`。只有当有人为某个 trait 写了派生宏，你才能对它用 `derive`。
- `Send`、`Sync` 这类 **auto trait**（自动 trait）有自己的规则，会被自动加上。这些规则不适用于其他任何 trait。

```rust
#[derive(Debug, Clone, Copy, PartialEq)]
struct Point {
    x: i32,
    y: i32,
}

fn main() {
    let first = Point { x: 1, y: 2 };
    let second = first;
    assert_eq!(first, second);
}
```

参见 [Copy 的派生条件](https://doc.rust-lang.org/std/marker/trait.Copy.html)与 [auto traits](https://doc.rust-lang.org/reference/special-types-and-traits.html#auto-traits)。

我在 2026-12-11 用 rustc 1.98.1，分别以 edition 2021 和 edition 2024 构建并运行了这四个程序，里面的检查（`assert_eq!`）都通过了。
