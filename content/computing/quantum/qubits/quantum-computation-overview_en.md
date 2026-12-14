---
title: "II.E.01 Quantum Computation Overview"
aliases:
  - QutuamComputation
id: 41A504A9-DFF6-4CA8-9531-E56BCFDFC1C7
permalink: notes/quantum_computation/quantum_computation_overview_en
---

[[quantum-computation-overview_zh|II.E.01 中文版]] · [[computing/quantum/qubits/index|II.E.00 Qubits and gates]] · [[computing/quantum/index|II.E–G.– Quantum Computation]]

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
| 1 | [[quantum-qubit-states-and-dirac-notation_en\|II.E.02 Qubit States and Dirac Notation]] | Kets, bras, inner products; the $Z$, $X$ and $Y$ bases |
| 2 | [[quantum-single-qubit-gates-and-measurement_en\|II.E.03 Single-Qubit Gates and Measurement]] | Pauli, Hadamard and phase gates; the Born rule |
| 3 | [[quantum-two-qubit-gates-and-entanglement_en\|II.E.04 Two-Qubit Gates and Entanglement]] | Tensor products, CNOT, Bell states |
| 4 | [[quantum-teleportation_en\|II.F.01 Quantum Teleportation]] | Moving an unknown state with one Bell pair and two classical bits |
| 5 | [[quantum-oracles-and-hadamard-transform_en\|II.G.01 Oracles and Hadamard Transform]] | Bit and phase oracles, phase kickback, $H^{\otimes n}$ |
| 6 | [[quantum-deutsch-jozsa-algorithm_en\|II.G.02 Deutsch–Jozsa Algorithm]] | Constant versus balanced with one oracle query |

## 3. Not yet written: Grover's algorithm

*To be developed: the original notes contained only a heading for this topic.*
