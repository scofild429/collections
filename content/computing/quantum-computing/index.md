---
title: "II-B Quantum computing"
permalink: notes/quantum_computation/index
cssclasses: [reading-index]
---

Build up a circuit from single-qubit states and measurements, then follow entanglement into teleportation and an oracle into the Deutsch–Jozsa algorithm.

- **[[quantum-computation-overview_en|II-B-01 Quantum Overview]]** — Use the prerequisite map to see which concepts to study before each circuit.
- **[[quantum-qubit-states-and-dirac-notation_en|II-B-02 Qubit States]]** — Write kets and bras, compute inner products and compare the $Z$, $X$ and $Y$ bases.
- **[[quantum-single-qubit-gates-and-measurement_en|II-B-03 Single-Qubit Gates]]** — Apply Pauli, Hadamard and phase gates, then use the Born rule to predict measurement probabilities.
- **[[quantum-two-qubit-gates-and-entanglement_en|II-B-04 Two-Qubit Gates]]** — Combine qubits with tensor products and use CNOT to prepare Bell states. Use a Bell pair for [[quantum-teleportation_en|II-B-05 teleportation]], or combine several gates in [[quantum-oracles-and-hadamard-transform_en|II-B-06 a query algorithm]].
- **[[quantum-teleportation_en|II-B-05 Teleportation]]** — Review [[quantum-two-qubit-gates-and-entanglement_en|II-B-04 two-qubit gates and entanglement]], then follow the Bell pair, the two classical bits and the correction gates through the circuit.
- **[[quantum-oracles-and-hadamard-transform_en|II-B-06 Oracles and Hadamard]]** — Compare bit and phase oracles, then follow phase kickback through $H^{\otimes n}$.
- **[[quantum-deutsch-jozsa-algorithm_en|II-B-07 Deutsch–Jozsa]]** — Distinguish a constant function from a balanced one with a single oracle query. The [[quantum-computation-overview_en|II-B-01 quantum computation overview]] shows the prerequisites and the planned work on Grover’s algorithm.
