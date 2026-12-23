---
title: "II-B-01 Quantum Overview"
aliases:
  - QutuamComputation
id: 41A504A9-DFF6-4CA8-9531-E56BCFDFC1C7
permalink: notes/quantum_computation/quantum_computation_overview_en
---

[[quantum-computation-overview_zh|II-B-01 中文版]] · [[computing/quantum-computing/index|II-B Quantum computing]]

An ordinary computer stores information in **bits**, each either 0 or 1. A quantum computer uses **qubits**, which can be in a blend of 0 and 1 at the same time until you look at them. That, plus a link between qubits called **entanglement**, lets some problems be solved in fewer steps.

These notes start from a single qubit and build up to a first quantum algorithm: qubit states, the operations (gates) that change them, measurement, entanglement, quantum teleportation, oracles and the Deutsch–Jozsa algorithm. This page shows how the notes build on each other and the order to read them in.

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

Each note uses ideas from the ones before it, so read them in this order:

| # | Note | What it adds |
|---|---|---|
| 1 | [[quantum-qubit-states-and-dirac-notation_en\|II-B-02 Qubit States and Dirac Notation]] | The shorthand for writing qubit states (kets, bras, inner products) and the three standard sets of states ($Z$, $X$ and $Y$ bases) |
| 2 | [[quantum-single-qubit-gates-and-measurement_en\|II-B-03 Single-Qubit Gates and Measurement]] | The basic operations on one qubit (Pauli, Hadamard and phase gates) and the rule that turns a state into measurement odds (the Born rule) |
| 3 | [[quantum-two-qubit-gates-and-entanglement_en\|II-B-04 Two-Qubit Gates and Entanglement]] | How to describe two qubits together (tensor products), the CNOT gate and the simplest entangled pairs (Bell states) |
| 4 | [[quantum-teleportation_en\|II-B-05 Quantum Teleportation]] | Moving an unknown qubit state to someone else, using one entangled pair and two ordinary bits |
| 5 | [[quantum-oracles-and-hadamard-transform_en\|II-B-06 Oracles and Hadamard Transform]] | How a quantum computer asks a question of a function (bit and phase oracles, phase kickback), and the Hadamard gate on many qubits ($H^{\otimes n}$) |
| 6 | [[quantum-deutsch-jozsa-algorithm_en\|II-B-07 Deutsch–Jozsa Algorithm]] | Telling a "constant" function from a "balanced" one with a single question |

## 3. Not yet written: Grover's algorithm

*Still to be written. The original notes only had a heading for this topic.*
