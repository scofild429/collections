---
title: "V-C-01 Rust Modules"
permalink: program/rust_modules_and_visibility_en
---

[[rust-modules-and-visibility_zh|V-C-01 中文版]] · [[programming/rust/index|V-C Rust]] · [[programming/index|V Programming]]

As a Rust program grows, you split it into **modules**, named sections that can live in separate files, a bit like chapters in a book.

This page explains how modules map to files, which code can see which item, and how `use` and `pub use` give you shorter names for things. Six small projects build on each other, from a module inside one file to a package with both a library and a program. Types and ownership are covered in [[rust-ownership-and-types_en|V-C-02 Rust Ownership and Types]].

## 1. Syntax and visibility rules

| Syntax | Meaning |
|---|---|
| `mod garden { ... }` | Define an inline module |
| `mod garden;` | Declare a module whose body is in another file |
| `pub mod garden;` | Declare that module with public visibility |
| `use path::Item;` | Make an existing item usable here by its short name |
| `pub use path::Item;` | Offer an item to others under a new, public path (a re-export) |

Everything is **private** unless you mark it `pub`. A private item can be used in the module where it's defined and in the modules inside that one. Making a module public doesn't make everything in it public. A public re-export lets outsiders reach an item through a shorter path, while the module where it really lives stays private. See [Rust visibility and privacy](https://doc.rust-lang.org/reference/visibility-and-privacy.html).

Each example in sections 2–7 is a separate Cargo project (Cargo is Rust's build tool). The comment on the first line of each code block names its file.

## 2. Inline module

```rust
// src/main.rs
mod garden {
    pub fn test() {}
}

fn main() {
    garden::test();
}
```

A **crate** is one Rust library or program, and its **root** is the file it starts from, here `main.rs`. The root can see its child module `garden`. But `test` is used from outside `garden`, so it needs `pub`. Functions and modules written out in full don't end with a semicolon. See [module syntax](https://doc.rust-lang.org/reference/items/modules.html).

## 3. Module in a separate file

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

`network.rs` already is the inside of the module, so don't wrap it in another `mod network { ... }`. It can still declare modules of its own. A file isn't part of the program just because it exists: the `mod network;` line in its parent is what connects it. The module's file can be `network.rs` or `network/mod.rs`, but not both. See [separating modules into files](https://doc.rust-lang.org/book/ch07-05-separating-modules-into-different-files.html).

## 4. Child modules in a matching directory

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
// Reserved for another child module.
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

The folder `dep/` holds the child modules, and `dep.rs` declares them.

## 5. use shortens a path

Keep the files from section 4 and replace `src/main.rs` with:

```rust
// src/main.rs
mod dep;
use crate::dep::submod1::test;

fn main() {
    test();
}
```

`use` only creates a shortcut. It doesn't create a module, and it doesn't get around privacy. Paths starting with `crate::` begin at the crate root, `self::` at the current module, and `super::` at the parent module. See [bringing paths into scope](https://doc.rust-lang.org/book/ch07-04-bringing-paths-into-scope-with-the-use-keyword.html).

## 6. Re-export from a private implementation module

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
// Reserved for another child module.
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

The caller uses `local::dep::test`. It can't use `local::dep::submod1::test` from the root, because `submod1` is private. The public re-export shows the function to the outside without showing where it really lives.

## 7. A package with a library and a binary

In a normal Cargo package, `src/lib.rs` (the library) and `src/main.rs` (the program) are the roots of **two separate crates**. This example calls the library `my_app` throughout.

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
// Reserved for another child module.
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

The program reaches the library through the library's crate name, not with `mod lib;`. By default that name is the package name with hyphens turned into underscores. `[lib] name` in `Cargo.toml` can change it.

## 8. Editions

Rust **editions** are sets of language rules that change every few years. The examples were written for edition 2021, as the `Cargo.toml` in section 7 shows. `cargo new` now writes `edition = "2024"`, but the module rules on this page are the same in both. I built and ran all six projects with rustc 1.98.1 on 2026-12-11, under edition 2021 and under edition 2024, with no warnings.
