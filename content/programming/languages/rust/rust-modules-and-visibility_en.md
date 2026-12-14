---
title: "V.C.01 Rust Modules, Visibility and Imports"
permalink: program/rust_modules_and_visibility_en
---

[[rust-modules-and-visibility_zh|V.C.01 中文版]] · [[programming/languages/rust/index|V.C.00 Rust]] · [[programming/languages/index|V.A–C.– Programming]]

How Rust code is split into modules and files, which code can see which item, and how `use` and `pub use` shorten paths. Six small projects build on one another, from an inline module to a package with a library and a binary. Types and ownership are covered in [[rust-ownership-and-types_en|V.C.02 Rust Ownership and Types]].

## 1. Syntax and visibility rules

| Syntax | Meaning |
|---|---|
| `mod garden { ... }` | Define an inline module |
| `mod garden;` | Declare a module whose body is in another file |
| `pub mod garden;` | Declare that module with public visibility |
| `use path::Item;` | Bring an existing item into the current scope |
| `pub use path::Item;` | Re-export an accessible item under a public path |

Items are private by default. A private item is accessible in its defining module and its descendants. Making a module public does not make every item inside it public. A public re-export can expose a public item through a shorter path while its implementation module stays private. See [Rust visibility and privacy](https://doc.rust-lang.org/reference/visibility-and-privacy.html).

Each example in sections 2–7 is a separate Cargo project. The comment on the first line of each code block names the file it belongs to.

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

The crate root can access its child `garden`, but `test` must be visible from outside `garden`, so it needs `pub`. Function and inline-module definitions do not end with a semicolon. See [module syntax](https://doc.rust-lang.org/reference/items/modules.html).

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

`network.rs` contains the module body, so do not wrap it in another `mod network { ... }`. It can still declare its own child modules. A file is not automatically part of the module tree: the declaration in its parent connects it. The usual alternatives are `network.rs` or `network/mod.rs`, but not both for the same module. See [separating modules into files](https://doc.rust-lang.org/book/ch07-05-separating-modules-into-different-files.html).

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

The directory `dep/` holds the child modules, and `dep.rs` declares them.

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

`use` does not declare a module or bypass privacy. `crate::` starts at the current crate root, `self::` at the current module, and `super::` refers to the parent module. See [bringing paths into scope](https://doc.rust-lang.org/book/ch07-04-bringing-paths-into-scope-with-the-use-keyword.html).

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

The caller uses `local::dep::test`. It cannot name `local::dep::submod1::test` from the root, because `submod1` is private. The public re-export exposes the function without exposing that module path.

## 7. A package with a library and a binary

In a normal Cargo package, `src/lib.rs` and `src/main.rs` are the roots of **separate crates**. This example uses the library name `my_app` throughout.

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

The binary imports through the library crate name, not with `mod lib;`. By default that name is the package name with hyphens replaced by underscores; `[lib] name` in `Cargo.toml` can override it.

## 8. Editions

The examples were written for edition 2021, as the `Cargo.toml` in section 7 shows. `cargo new` now writes `edition = "2024"`; the module rules in this note are the same in both editions. All six projects were built and run with rustc 1.98.1 on 2026-12-11, under edition 2021 and under edition 2024, without warnings.
