---
title: "II.E.04 Two-Qubit Gates and Entanglement"
permalink: notes/quantum_computation/quantum_two_qubit_gates_and_entanglement_en
---

[[quantum-two-qubit-gates-and-entanglement_zh|II.E.04 中文版]] · [[computing/quantum/qubits/index|II.E.00 Qubits and gates]] · [[quantum-computation-overview_en|II.E.01 Quantum Computation]]

How several qubits are combined with the tensor product, what makes a state entangled, the CNOT gate, and the four Bell states. Bell states are the resource that [[quantum-teleportation_en|II.F.01 Quantum Teleportation]] consumes.

## 1. Tensor products

Composite systems are described using the tensor product $\otimes$:

$$
|a\rangle\otimes|b\rangle
=
\begin{pmatrix}a_1\\a_2\end{pmatrix}
\otimes
\begin{pmatrix}b_1\\b_2\end{pmatrix}
=
\begin{pmatrix}a_1b_1\\a_1b_2\\a_2b_1\\a_2b_2\end{pmatrix}.
$$

We abbreviate $|a\rangle\otimes|b\rangle$ as $|a\rangle|b\rangle$ or $|ab\rangle$. Throughout these notes, the two-qubit basis order is

$$
|00\rangle,\ |01\rangle,\ |10\rangle,\ |11\rangle.
$$

The symbol $\oplus$ below denotes addition modulo two (XOR), not a tensor product.

## 2. Product and entangled states

A bipartite **pure state** is a product state if it can be written as $|a\rangle\otimes|b\rangle$; otherwise, it is entangled. For mixed states, classical correlations can exist without entanglement, so correlation alone does not define entanglement.

| State | Can be written as $\lvert a\rangle\otimes\lvert b\rangle$? | Kind |
|---|---|---|
| $\lvert0\rangle\otimes\lvert+\rangle$ | Yes | Product |
| $\lvert\varphi^{00}\rangle$ ([[#4. Bell states\|II.E.04 §4]]) | No | Entangled |

## 3. Controlled-NOT (CNOT)

With the first qubit as control and the second as target,

$$
\operatorname{CNOT}|x\rangle|y\rangle
=|x\rangle|y\oplus x\rangle,
\qquad x,y\in\{0,1\}.
$$

In the basis order above,

$$
\operatorname{CNOT}=
\begin{pmatrix}
1&0&0&0\\
0&1&0&0\\
0&0&0&1\\
0&0&1&0
\end{pmatrix}.
$$

```text
control: |x⟩ ──●── |x⟩
               │
target:  |y⟩ ──⊕── |y ⊕ x⟩
```

## 4. Bell states

The four Bell states form an orthonormal basis of maximally entangled two-qubit states:

$$
\begin{aligned}
|\varphi^{00}\rangle &= \frac{|00\rangle+|11\rangle}{\sqrt{2}},\\
|\varphi^{01}\rangle &= \frac{|01\rangle+|10\rangle}{\sqrt{2}},\\
|\varphi^{10}\rangle &= \frac{|00\rangle-|11\rangle}{\sqrt{2}},\\
|\varphi^{11}\rangle &= \frac{|01\rangle-|10\rangle}{\sqrt{2}}.
\end{aligned}
$$

To prepare $|\varphi^{ij}\rangle$ from $|i\rangle_A|j\rangle_B$, apply $H$ to $A$, then CNOT with control $A$ and target $B$:

$$
|\varphi^{ij}\rangle
=\operatorname{CNOT}_{A\to B}(H\otimes I)|ij\rangle.
$$

```text
A: |i⟩ ──H──●──
            │
B: |j⟩ ─────⊕──
```

Running this circuit backwards (CNOT, then $H$, then measure) is the Bell measurement used in [[quantum-teleportation_en#3. Measurement and correction|II.F.01 Teleportation §3]].
