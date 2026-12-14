---
title: "V.C.02 Rust Ownership and Types: Copy, Slices, self and Derived Traits"
permalink: program/rust_ownership_and_types_en
---

[[rust-ownership-and-types_zh|V.C.02 中文版]] · [[programming/languages/rust/index|V.C.00 Rust]] · [[programming/languages/index|V.A–C.– Programming]]

Four questions about Rust types that come up early: when an assignment copies and when it moves, what a slice is, what `Self`, `self`, `&self` and `&mut self` mean in methods, and why a struct does not automatically get its fields' traits. Modules are covered in [[rust-modules-and-visibility_en|V.C.01 Rust Modules, Visibility and Imports]], trait objects in [[rust-trait-objects_en|V.C.03 Rust Trait Objects]].

## 1. Copy: copying versus moving

Whether an assignment copies or moves depends on whether the type implements `Copy`; "primitive types are copied" is too coarse a rule. Integers, floating-point numbers, `bool`, `char` and shared references `&T` implement `Copy`; `String`, `Vec<T>` and mutable references `&mut T` do not. An array `[T; N]` implements `Copy` when `T: Copy`.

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

`Copy` is an implicit copy; `Clone` is an explicit `.clone()` call. A custom type can implement or derive `Copy` when it qualifies: it must also implement `Clone`, all its fields must be `Copy`, and the type must not implement `Drop`. See the [Copy documentation](https://doc.rust-lang.org/std/marker/trait.Copy.html).

## 2. Slices [T] and slice references &[T]

| Syntax | Meaning |
|---|---|
| `[T; N]` | Array; the length `N` is part of the type |
| `[T]` | Slice; its size is not fixed at compile time, so it is a dynamically sized type (DST) |
| `&[T]` | Shared slice reference; holds a data pointer and the length |
| `&mut [T]` | Mutable slice reference; can modify the elements |

`[]` by itself is not a "supertype". In `[T]`, `T` is the element type. The length is not part of the slice type, but the slice reference keeps it as runtime metadata. A slice does not own its elements.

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
| `Self` | In an `impl`, the type being implemented; in a trait, the type that implements the trait |
| `self` | Takes the instance by value; a non-`Copy` type is usually moved into the method |
| `&self` | Borrows the instance (shared) |
| `&mut self` | Borrows the instance mutably |

`Self` is a type, not an operation that creates an instance. You can build a struct with `Self { ... }` or write `Self` as a return type. `self` does not necessarily "convert" the instance; it is only the receiver, and what happens depends on the method. For a `Copy` type, a by-value call can copy the receiver.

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

If every field implements a trait, the enclosing struct or enum does not automatically implement it.

- For derivable traits such as `Debug`, `Clone` and `PartialEq`, use `#[derive(...)]`, provided the generated implementation satisfies the required bounds.
- A custom trait usually needs an explicit `impl`. You cannot `derive` an arbitrary trait unless a derive macro exists for it.
- **Auto traits** such as `Send` and `Sync` have their own rules for automatic implementation; those rules do not apply to other traits.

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

All four programs were built and run with rustc 1.98.1 on 2026-12-11, under edition 2021 and edition 2024; the assertions pass.
