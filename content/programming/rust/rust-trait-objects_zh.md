---
title: "V-C-03 Rust trait 对象"
unlisted: true
permalink: program/rust_trait_objects_zh
---

[[rust-trait-objects_en|V-C-03 English]] · [[programming/rust/index|V-C Rust]] · [[programming/index|V 编程]]

有时一个列表要装下不同类型的值，比如按钮和标签，它们都有同一种能力（一个 **trait**），比如“能被画出来”。Rust 用 **trait 对象**（trait object）来处理这种情况：程序在运行时才决定调用哪个类型的代码，这叫 **动态分发**（dynamic dispatch）。

这一篇讲 trait 对象和泛型有什么不同，以及哪些 trait 能写成 `dyn Trait`（这些规则叫 dyn 兼容性，以前叫 object safety）。trait 的派生见 [[rust-ownership-and-types_zh#4. trait 不会从字段“继承”|V-C-02 所有权与类型第 4 节]]。

## 1. 泛型与动态分发

用 **泛型**（generics）时，`Vec<T>` 每次使用仍然只能装一种元素类型。像 `T: Draw` 这样的要求，只是说明哪些类型可以用。要在一个列表里放*不同*类型、但都有 `Draw` 的值，就用 `Vec<Box<dyn Draw>>`。

`dyn Draw` 的大小不确定，取决于它背后实际是什么类型。所以它通常放在一个指针后面用，比如 `&dyn Draw`、`&mut dyn Draw` 或 `Box<dyn Draw>`。`Box` 是一个拥有它所指向内容的指针，不是借来的引用。

trait 对象指针里装着两样东西：数据在哪里，以及去哪里找 **vtable**（一张表，列着这个类型要调用的各个方法）。程序运行时，调用会到这张表里查找正确的方法。vtable 包含这个 trait 以及它的父 trait（supertrait）的方法，所以说“它只装着这个 trait 的方法”并不准确。也不要依赖它在内存里具体怎么排列。参见 [trait object 类型](https://doc.rust-lang.org/reference/types/trait-object.html)。

```rust
trait Draw {
    fn draw(&self) -> &'static str;
}

struct Button;
struct Label;

impl Draw for Button {
    fn draw(&self) -> &'static str {
        "button"
    }
}

impl Draw for Label {
    fn draw(&self) -> &'static str {
        "label"
    }
}

fn main() {
    let widgets: Vec<Box<dyn Draw>> = vec![Box::new(Button), Box::new(Label)];
    let names: Vec<_> = widgets.iter().map(|widget| widget.draw()).collect();
    assert_eq!(names, ["button", "label"]);
}
```

## 2. dyn 兼容性（旧称 object safety）

不是每个 trait 都能当作 `dyn Trait` 用。“不能返回 `Self`、不能有泛型方法”只是一部分规则，不能当作完整的判断标准。主要的要求是：

- trait 不能要求 `Self: Sized`（大小已知），它所有的父 trait 也都必须是 dyn 兼容的。
- 不能有关联常量，也不能有带泛型参数的关联类型。
- 通过 trait 对象调用的方法不能有类型参数。生命周期参数没问题。
- 这些方法必须用受支持的方式接收值，比如 `&self`、`&mut self` 或 `self: Box<Self>`。它们不能在其他参数或返回类型里用 `Self`。
- 这些方法不能返回隐藏的（“不透明”，opaque）类型，比如 `async fn` 悄悄返回的 future，或者返回位置上的 `impl Trait`。

违反这些规则的方法，可以用 `where Self: Sized` 把它排除在 trait 对象之外，这样 trait 的其余部分照样能当 `dyn Trait` 用。普通的关联类型也不违反规则：`dyn Iterator<Item = i32>` 只是把它填上了。

```rust
trait Draw {
    fn draw(&self);

    fn new() -> Self
    where
        Self: Sized;
}

struct Button;

impl Draw for Button {
    fn draw(&self) {}

    fn new() -> Self {
        Self
    }
}

fn main() {
    let button = Button::new();
    let drawable: &dyn Draw = &button;
    drawable.draw();
    // new() 可以在 Button 上调用，但不能通过 trait 对象调用。
}
```

完整规则见 [Rust Reference：dyn compatibility](https://doc.rust-lang.org/reference/items/traits.html#dyn-compatibility)。

我在 2026-12-11 用 rustc 1.98.1，分别以 edition 2021 和 edition 2024 构建并运行了这两个程序，里面的检查（`assert_eq!`）都通过了。
