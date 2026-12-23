---
title: "V-C-03 Rust Trait Objects"
permalink: program/rust_trait_objects_en
---

[[rust-trait-objects_zh|V-C-03 中文版]] · [[programming/rust/index|V-C Rust]] · [[programming/index|V Programming]]

Sometimes one list has to hold values of different types, say buttons and labels, that all share an ability (a **trait**) such as "can be drawn". Rust handles this with **trait objects**: the program works out at run time which type's code to call, which is called **dynamic dispatch**.

This page explains how trait objects differ from generics, and which traits can be used as `dyn Trait` (the rules are called dyn compatibility, formerly object safety). Deriving traits is covered in [[rust-ownership-and-types_en#4. Traits are not inherited from fields|V-C-02 Ownership and Types, section 4]].

## 1. Generics versus dynamic dispatch

With **generics**, `Vec<T>` still holds only one element type each time you use it. A requirement such as `T: Draw` just says which types are allowed. To keep values of *different* types that all have `Draw` in one list, use `Vec<Box<dyn Draw>>`.

`dyn Draw` could be any size, depending on the actual type behind it. So it's normally used through a pointer, such as `&dyn Draw`, `&mut dyn Draw` or `Box<dyn Draw>`. `Box` is a pointer that owns what it points to, not a borrowed reference.

A trait-object pointer holds two things: where the data is, and where to find the **vtable**, a table of the methods to call for that type. Calls look up the right method in that table while the program runs. The vtable covers the methods of the trait and of its parent traits (supertraits), so "it only holds that trait's methods" isn't accurate. Don't rely on how it's laid out in memory either. See [trait object types](https://doc.rust-lang.org/reference/types/trait-object.html).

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

## 2. Dyn compatibility (formerly object safety)

Not every trait can be used as `dyn Trait`. "No `Self` return type and no generic methods" is only part of the rules, not a full test. The main requirements are:

- The trait must not require `Self: Sized` (a known size), and all its parent traits must be dyn compatible too.
- It must not have associated constants, or associated types that take generic parameters.
- Methods called through the trait object must not have type parameters. Lifetime parameters are fine.
- Those methods must take the value in a supported way, such as `&self`, `&mut self` or `self: Box<Self>`. They must not use `Self` in other parameters or in the return type.
- Those methods must not return a hidden ("opaque") type, such as the future that an `async fn` quietly returns, or `impl Trait` in the return position.

A method that breaks these rules can be left out of the trait object with `where Self: Sized`, so the rest of the trait still works as `dyn Trait`. An ordinary associated type doesn't break the rules either: `dyn Iterator<Item = i32>` just fills it in.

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
    // new() is available on Button, not through the trait object.
}
```

The full rules are in the [Rust Reference: dyn compatibility](https://doc.rust-lang.org/reference/items/traits.html#dyn-compatibility).

I built and ran both programs with rustc 1.98.1 on 2026-12-11, under both edition 2021 and edition 2024, and the checks (`assert_eq!`) pass.
