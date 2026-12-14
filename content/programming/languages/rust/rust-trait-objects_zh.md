---
title: "V.C.03 Rust trait 对象与 dyn 兼容性"
unlisted: true
permalink: program/rust_trait_objects_zh
---

[[rust-trait-objects_en|V.C.03 English]] · [[programming/languages/rust/index|V.C.00 Rust]] · [[programming/languages/index|V.A–C.– 编程]]

当一个集合需要保存实现了同一 trait 的不同类型的值时，Rust 使用 trait 对象和动态分发。本篇介绍 trait 对象与泛型的区别，以及哪些 trait 可以写成 `dyn Trait`（dyn 兼容性，旧称 object safety）。trait 的派生见 [[rust-ownership-and-types_zh#4. trait 不会从字段“继承”|V.C.02 所有权与类型第 4 节]]。

## 1. 泛型与动态分发

`Vec<T>` 在一次具体使用中只有一种元素类型；`T: Draw` 这样的约束限定该类型。要在一个集合中保存不同的实现类型，可以使用 `Vec<Box<dyn Draw>>`。

`dyn Draw` 是动态大小类型，通常放在指针后面使用，例如 `&dyn Draw`、`&mut dyn Draw`、`Box<dyn Draw>`。`Box` 是拥有所有权的智能指针，不是借用引用。

trait 对象指针包含数据指针和 vtable 信息，调用通过动态分发完成。vtable 涉及该 trait 及其 supertrait 的可分发方法，所以“只包含该 trait 的方法”并不准确；也不应依赖它的具体内存布局。参见 [trait object 类型](https://doc.rust-lang.org/reference/types/trait-object.html)。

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

“不能返回 `Self`、不能有泛型方法”只是部分规则，不能作为完整的判断标准。主要要求包括：

- trait 不能要求 `Self: Sized`，且所有 supertrait 都必须是 dyn 兼容的。
- 不能包含关联常量，也不能有带泛型参数的关联类型。
- 可动态调用的方法不能有类型参数，但允许生命周期参数。
- 可动态调用的方法必须使用受支持的接收者，例如 `&self`、`&mut self` 或 `self: Box<Self>`；不能在其他参数或返回类型中使用 `Self`。
- 可动态调用的方法不能返回不透明类型（opaque type），例如 `async fn` 隐式返回的 future，或返回位置的 `impl Trait`。

不满足这些分发要求的方法，可以用 `where Self: Sized` 排除在动态调用接口之外，整个 trait 仍然保持 dyn 兼容。普通的关联类型也不会让 trait 变得不兼容，例如 `dyn Iterator<Item = i32>` 就指定了关联类型。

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

2026-12-11 用 rustc 1.98.1 分别以 edition 2021 和 edition 2024 构建并运行了这两个程序，断言均通过。
