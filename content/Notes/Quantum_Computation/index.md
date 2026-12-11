---
title: "Quantum Computation"
---

# Quantum Computation

An introduction to quantum computation, from a single qubit to the first quantum algorithm. Each note builds on the previous ones, so read them in order; [[Quantum_Computation_Overview_EN|Quantum Computation Overview]] shows how they depend on each other. Every note below links to its Chinese version at the top.

中文：从 [[Quantum_Computation_Overview_ZH|量子计算总览]] 开始；每篇笔记顶部都有中文版链接。

## Foundations

The states, gates and measurements that every later note uses.

1. [[Quantum_Qubit_States_and_Dirac_Notation_EN|Qubit States and Dirac Notation]]: kets, bras, inner products, and the $Z$, $X$ and $Y$ bases.
2. [[Quantum_Single_Qubit_Gates_and_Measurement_EN|Single-Qubit Gates and Measurement]]: Pauli, Hadamard and phase gates, and the Born rule.
3. [[Quantum_Two_Qubit_Gates_and_Entanglement_EN|Two-Qubit Gates and Entanglement]]: tensor products, CNOT, and the Bell states.

## Protocols

Using entanglement as a resource.

1. [[Quantum_Teleportation_EN|Quantum Teleportation]]: moving an unknown state with one Bell pair and two classical bits.

## Algorithms

Query algorithms built from oracles and Hadamard transforms. Grover's algorithm is planned but not yet written.

1. [[Quantum_Oracles_and_Hadamard_Transform_EN|Oracles and the Hadamard Transform]]: bit and phase oracles, phase kickback, and $H^{\otimes n}$.
2. [[Quantum_Deutsch_Jozsa_Algorithm_EN|Deutsch–Jozsa Algorithm]]: constant or balanced with a single oracle query.
