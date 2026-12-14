---
title: "V.C.02 Rust 所有权与类型：Copy、切片、self 与派生 trait"
unlisted: true
permalink: program/rust_ownership_and_types_zh
---

[[rust-ownership-and-types_en|V.C.02 English]] · [[programming/languages/rust/index|V.C.00 Rust]] · [[programming/languages/index|V.A–C.– 编程]]

刚接触 Rust 类型时常见的四个问题：赋值什么时候复制、什么时候移动，切片是什么，方法里的 `Self`、`self`、`&self` 和 `&mut self` 分别表示什么，以及为什么结构体不会自动获得其字段的 trait。模块见 [[rust-modules-and-visibility_zh|V.C.01 Rust 模块、可见性与导入]]，trait 对象见 [[rust-trait-objects_zh|V.C.03 Rust trait 对象]]。

## 1. Copy：复制与移动

赋值是复制还是移动，取决于类型是否实现了 `Copy`，不能简单概括为“基本类型都复制”。整数、浮点数、`bool`、`char` 和共享引用 `&T` 实现了 `Copy`；`String`、`Vec<T>` 和可变引用 `&mut T` 没有实现。数组 `[T; N]` 在 `T: Copy` 时也实现 `Copy`。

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

`Copy` 是隐式复制；`Clone` 是显式调用 `.clone()`。自定义类型满足条件时可以实现或派生 `Copy`：必须同时实现 `Clone`，所有字段都必须是 `Copy`，且该类型不能实现 `Drop`。参见 [Copy 文档](https://doc.rust-lang.org/std/marker/trait.Copy.html)。

## 2. 切片 [T] 与切片引用 &[T]

| 写法 | 含义 |
|---|---|
| `[T; N]` | 数组；长度 `N` 是类型的一部分 |
| `[T]` | 切片；大小在编译时不固定，是动态大小类型（DST） |
| `&[T]` | 共享切片引用；包含数据指针和长度信息 |
| `&mut [T]` | 可变切片引用，可以修改元素 |

`[]` 本身不是“超类型”。`[T]` 中的 `T` 表示元素类型。长度不是切片类型的一部分，但切片引用会把它作为运行时元数据保存。切片不拥有底层元素。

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
| `Self` | 在 `impl` 中表示被实现的类型；在 trait 中表示实现该 trait 的类型 |
| `self` | 按值接收实例；非 `Copy` 类型通常会被移动进方法 |
| `&self` | 共享借用实例 |
| `&mut self` | 可变借用实例 |

`Self` 是类型，不是自动生成实例的操作。可以用 `Self { ... }` 构造结构体，也可以在返回类型中写 `Self`。`self` 并不一定“转换”实例；它只是接收者，具体行为由方法决定。对于 `Copy` 类型，按值调用可以复制接收者。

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

字段都实现了某个 trait，并不代表外层的结构体或枚举会自动实现它。

- 对支持派生的 trait，例如 `Debug`、`Clone`、`PartialEq`，可以用 `#[derive(...)]`，前提是生成的实现满足所需约束。
- 普通的自定义 trait 通常需要显式 `impl`；除非有对应的派生宏，否则不能对任意 trait 写 `derive`。
- `Send`、`Sync` 等 **auto trait** 有专门的自动实现规则，这些规则不适用于其他 trait。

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

2026-12-11 用 rustc 1.98.1 分别以 edition 2021 和 edition 2024 构建并运行了这四个程序，断言均通过。
