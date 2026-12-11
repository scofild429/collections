---
title: "Quantum Computation Overview"
aliases:
  - QutuamComputation
id: 41A504A9-DFF6-4CA8-9531-E56BCFDFC1C7
---

# Quantum Computation Overview

中文版：[[Quantum_Computation_Overview_ZH]] · Index: [[Notes/Quantum_Computation/index|Quantum Computation]]

These notes build up quantum computation from a single qubit to a first algorithm: qubit states, gates and measurement, entanglement, quantum teleportation, oracles, and the Deutsch–Jozsa algorithm. This overview shows how the notes depend on each other and in which order to read them.

## 1. Map of the notes

```mermaid
flowchart TD
  S["Qubit States and Dirac Notation"] --> G["Single-Qubit Gates and Measurement"]
  G --> E["Two-Qubit Gates and Entanglement"]
  E --> T["Quantum Teleportation"]
  G --> O["Oracles and Hadamard Transform"]
  E --> O
  O --> D["Deutsch–Jozsa Algorithm"]
  D -.-> GR["Grover's algorithm (not yet written)"]
```

## 2. Reading order

| # | Note | What it adds |
|---|---|---|
| 1 | [[Quantum_Qubit_States_and_Dirac_Notation_EN\|Qubit States and Dirac Notation]] | Kets, bras, inner products; the $Z$, $X$ and $Y$ bases |
| 2 | [[Quantum_Single_Qubit_Gates_and_Measurement_EN\|Single-Qubit Gates and Measurement]] | Pauli, Hadamard and phase gates; the Born rule |
| 3 | [[Quantum_Two_Qubit_Gates_and_Entanglement_EN\|Two-Qubit Gates and Entanglement]] | Tensor products, CNOT, Bell states |
| 4 | [[Quantum_Teleportation_EN\|Quantum Teleportation]] | Moving an unknown state with one Bell pair and two classical bits |
| 5 | [[Quantum_Oracles_and_Hadamard_Transform_EN\|Oracles and Hadamard Transform]] | Bit and phase oracles, phase kickback, $H^{\otimes n}$ |
| 6 | [[Quantum_Deutsch_Jozsa_Algorithm_EN\|Deutsch–Jozsa Algorithm]] | Constant versus balanced with one oracle query |

## 3. Not yet written: Grover's algorithm

*To be developed: the original notes contained only a heading for this topic.*
