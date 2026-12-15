---
title: "II-B-04 Two-Qubit Gates"
permalink: notes/quantum_computation/quantum_two_qubit_gates_and_entanglement_en
---

[[quantum-two-qubit-gates-and-entanglement_zh|II-B-04 中文版]] · [[computing/quantum-computing/index|II-B Quantum computing]] · [[quantum-computation-overview_en|II-B-01 Quantum Computation]]

Things get interesting with two or more qubits. This page shows how to write down the state of several qubits together (with the tensor product), what it means for qubits to be **entangled**, the CNOT gate that creates entanglement, and the four Bell states, the simplest entangled pairs. [[quantum-teleportation_en|II-B-05 Quantum Teleportation]] uses up one Bell pair to do its job.

## 1. Tensor products

To describe two qubits together, you combine their states with the **tensor product** $\otimes$. Each entry of the result is one entry of the first state times one entry of the second:

$$
|a\rangle\otimes|b\rangle
=
\begin{pmatrix}a_1\\a_2\end{pmatrix}
\otimes
\begin{pmatrix}b_1\\b_2\end{pmatrix}
=
\begin{pmatrix}a_1b_1\\a_1b_2\\a_2b_1\\a_2b_2\end{pmatrix}.
$$

$|a\rangle\otimes|b\rangle$ is often shortened to $|a\rangle|b\rangle$ or $|ab\rangle$. In these notes, the four basic two-qubit states always come in this order:

$$
|00\rangle,\ |01\rangle,\ |10\rangle,\ |11\rangle.
$$

The symbol $\oplus$ below means adding bits where 1 + 1 = 0 (addition modulo two, also called XOR). It isn't a tensor product.

## 2. Product and entangled states

Take a (pure) state of two qubits. If you can write it as one qubit's state $\otimes$ the other's, $|a\rangle\otimes|b\rangle$, it's a **product state**: each qubit has a state of its own. If you can't, the qubits are **entangled**. Neither has a state of its own any more, only the pair does. (For "mixed" states, which include ordinary randomness, two qubits can be correlated without being entangled. So correlation alone doesn't prove entanglement.)

| State | Can be written as $\lvert a\rangle\otimes\lvert b\rangle$? | Kind |
|---|---|---|
| $\lvert0\rangle\otimes\lvert+\rangle$ | Yes | Product |
| $\lvert\varphi^{00}\rangle$ ([[#4. Bell states\|II-B-04 §4]]) | No | Entangled |

## 3. Controlled-NOT (CNOT)

CNOT is a two-qubit gate. It flips the second qubit (the **target**) only when the first qubit (the **control**) is 1:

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

The four Bell states are the most strongly entangled states two qubits can have. Together they also form a complete basis, so any two-qubit state can be written as a mix of them:

$$
\begin{aligned}
|\varphi^{00}\rangle &= \frac{|00\rangle+|11\rangle}{\sqrt{2}},\\
|\varphi^{01}\rangle &= \frac{|01\rangle+|10\rangle}{\sqrt{2}},\\
|\varphi^{10}\rangle &= \frac{|00\rangle-|11\rangle}{\sqrt{2}},\\
|\varphi^{11}\rangle &= \frac{|01\rangle-|10\rangle}{\sqrt{2}}.
\end{aligned}
$$

To make $|\varphi^{ij}\rangle$, start with two qubits in $|i\rangle_A|j\rangle_B$. Apply $H$ to qubit $A$, then a CNOT with $A$ as control and $B$ as target:

$$
|\varphi^{ij}\rangle
=\operatorname{CNOT}_{A\to B}(H\otimes I)|ij\rangle.
$$

```text
A: |i⟩ ──H──●──
            │
B: |j⟩ ─────⊕──
```

Running this circuit backwards (CNOT, then $H$, then measure) tells you which Bell state you had. That's the **Bell measurement** used in [[quantum-teleportation_en#3. Measurement and correction|II-B-05 Teleportation §3]].
