---
title: "V.C.03 Rust Trait Objects and dyn Compatibility"
permalink: program/rust_trait_objects_en
---

[[rust-trait-objects_zh|V.C.03 中文版]] · [[programming/languages/rust/index|V.C.00 Rust]] · [[programming/languages/index|V.A–C.– Programming]]

When one collection must hold values of different types that share a trait, Rust uses trait objects and dynamic dispatch. This note covers how trait objects differ from generics, and which traits can be used as `dyn Trait` (dyn compatibility, formerly called object safety). Deriving traits is covered in [[rust-ownership-and-types_en#4. Traits are not inherited from fields|V.C.02 Ownership and Types, section 4]].

## 1. Generics versus dynamic dispatch

In one concrete use, `Vec<T>` has a single element type; a bound such as `T: Draw` constrains that type. To keep values of different implementing types in one collection, use `Vec<Box<dyn Draw>>`.

`dyn Draw` is a dynamically sized type, so it is normally used behind a pointer such as `&dyn Draw`, `&mut dyn Draw` or `Box<dyn Draw>`. `Box` is an owning smart pointer, not a borrowed reference.

A trait-object pointer holds a data pointer and vtable information, and calls go through dynamic dispatch. The vtable covers the dispatchable methods of the trait and of its supertraits, so "it contains only that trait's methods" is not accurate; do not rely on its memory layout either. See [trait object types](https://doc.rust-lang.org/reference/types/trait-object.html).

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

"No `Self` return type and no generic methods" is only part of the rules, not a complete test. The main requirements are:

- The trait must not require `Self: Sized`, and all its supertraits must be dyn compatible.
- It must not have associated constants, nor associated types with generic parameters.
- Dispatchable methods must not have type parameters; lifetime parameters are allowed.
- Dispatchable methods must use a supported receiver such as `&self`, `&mut self` or `self: Box<Self>`, and must not use `Self` in other parameters or in the return type.
- Dispatchable methods must not return an opaque type, such as the future that an `async fn` returns implicitly, or a return-position `impl Trait`.

A method that does not meet these dispatch requirements can be excluded from the dynamic interface with `where Self: Sized`, so the whole trait stays dyn compatible. An ordinary associated type does not make a trait incompatible either: `dyn Iterator<Item = i32>` specifies the associated type.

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

Both programs were built and run with rustc 1.98.1 on 2026-12-11, under edition 2021 and edition 2024; the assertions pass.
