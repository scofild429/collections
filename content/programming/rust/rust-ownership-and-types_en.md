---
title: "V-C-02 Ownership and Types"
permalink: program/rust_ownership_and_types_en
---

[[rust-ownership-and-types_zh|V-C-02 中文版]] · [[programming/rust/index|V-C Rust]] · [[programming/index|V Programming]]

Rust is a programming language that checks, before the program ever runs, that memory is used safely. Its key idea is **ownership**: every value has exactly one owner, and the value is cleaned up when its owner goes away.

This page answers four questions that confuse most people early on. When does `let b = a` copy a value, and when does it move it? What's a slice? What do `Self`, `self`, `&self` and `&mut self` mean in methods? And why doesn't a struct automatically get the abilities (traits) of its fields? Modules are covered in [[rust-modules-and-visibility_en|V-C-01 Rust Modules, Visibility and Imports]], and trait objects in [[rust-trait-objects_en|V-C-03 Rust Trait Objects]].

## 1. Copy: copying versus moving

A **trait** is a named ability that a type can have. Whether `let b = a` copies or moves depends on one trait, `Copy`. "Simple types are copied" is too rough a rule. Integers, decimal numbers, `bool`, `char` and shared references `&T` have `Copy`. `String`, `Vec<T>` and mutable references `&mut T` don't. An array `[T; N]` has `Copy` when its element type does (`T: Copy`). After a **move**, the old name can't be used any more, because the value now belongs to the new one.

```rust
fn main() {
    let a = 42;
    let b = a; // i32: Copy
    assert_eq!(a, b); // a remains usable

    let first = String::from("hello");
    let second = first; // Move ownership
    // println!("{first}"); // Would fail: first has moved
    assert_eq!(second, "hello");
}
```

`Copy` copies quietly, without you asking. `Clone` only copies when you call `.clone()` yourself. Your own type can have `Copy` if it qualifies: it must also have `Clone`, all its fields must be `Copy`, and it must not have `Drop` (custom clean-up code). See the [Copy documentation](https://doc.rust-lang.org/std/marker/trait.Copy.html).

## 2. Slices [T] and slice references &[T]

| Syntax | Meaning |
|---|---|
| `[T; N]` | Array; the length `N` is part of the type |
| `[T]` | Slice: a run of elements whose length isn't known until the program runs. That makes it a dynamically sized type (DST) |
| `&[T]` | Shared slice reference: where the elements start, plus how many there are |
| `&mut [T]` | Mutable slice reference: the same, but it can change the elements |

A **slice** is a view into part of a list that someone else owns, like a window onto a row of boxes. `[]` on its own isn't some "parent type". In `[T]`, `T` is the element type. The length isn't part of the slice type, but the reference carries it along while the program runs. A slice doesn't own its elements.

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

See [Rust slice types](https://doc.rust-lang.org/reference/types/slice.html).

## 3. Self, self, &self and &mut self

| Syntax | Meaning |
|---|---|
| `Self` | Inside an `impl`, the type you're writing methods for. Inside a trait, whatever type has the trait |
| `self` | The method takes the value itself. A type without `Copy` is usually moved into the method and can't be used afterwards |
| `&self` | The method borrows the value to read it |
| `&mut self` | The method borrows the value to change it |

`Self` (capital S) is a type name, not something that creates a value. You can build a struct with `Self { ... }` or use `Self` as a return type. `self` (small s) doesn't "convert" anything. It's simply the value the method is called on, and what happens to it depends on the method. For a `Copy` type, calling a `self` method can just copy the value.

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
    assert_eq!(counter.into_value(), 1); // Consumes counter
}
```

See [Rust method syntax](https://doc.rust-lang.org/book/ch05-03-method-syntax.html).

## 4. Traits are not inherited from fields

Even if every field has a trait, the struct or enum around them doesn't get it automatically.

- For common traits such as `Debug`, `Clone` and `PartialEq`, you can ask the compiler to write the code for you with `#[derive(...)]`, as long as the fields meet the trait's requirements.
- Your own traits usually need a hand-written `impl`. You can only `derive` a trait if someone has written a derive macro for it.
- **Auto traits** such as `Send` and `Sync` follow their own rules and are added automatically. Those rules don't apply to any other trait.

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

See [when Copy can be derived](https://doc.rust-lang.org/std/marker/trait.Copy.html) and [auto traits](https://doc.rust-lang.org/reference/special-types-and-traits.html#auto-traits).

I built and ran all four programs with rustc 1.98.1 on 2026-12-11, under both edition 2021 and edition 2024, and the checks (`assert_eq!`) pass.
