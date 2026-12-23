---
title: "II-B-05 Teleportation"
permalink: notes/quantum_computation/quantum_teleportation_en
---

[[quantum-teleportation_zh|II-B-05 中文版]] · [[computing/quantum-computing/index|II-B Quantum computing]] · [[quantum-computation-overview_en|II-B-01 Quantum Computation]]

Alice has a qubit in a state she doesn't know, and she wants Bob to end up with that exact state. She can't just look at it, because measuring would destroy it.

**Quantum teleportation** solves this. Alice and Bob share one entangled pair (a Bell pair) in advance, and Alice sends Bob two ordinary bits, for example by phone. Nothing travels faster than light, and no matter moves; only the state moves.

The steps use the Bell states and CNOT from [[quantum-two-qubit-gates-and-entanglement_en|II-B-04 Two-Qubit Gates and Entanglement]] and the Pauli fixes from [[quantum-single-qubit-gates-and-measurement_en#1. Pauli gates|II-B-03 Single-Qubit Gates §1]].

```mermaid
sequenceDiagram
  participant A as Alice (qubits S and A)
  participant B as Bob (qubit B)
  Note over A,B: §1 A and B start in the Bell state φ00
  A->>A: §3 Bell measurement on S, A gives bits i, j
  A->>B: send the two classical bits i, j
  B->>B: §3 apply X^j, then Z^i
  Note over B: B now holds ψ. Alice keeps no copy.
```

## 1. Setup

Alice has a qubit $S$ in an unknown state:

$$
|\psi\rangle_S=\alpha|0\rangle_S+\beta|1\rangle_S.
$$

Alice and Bob also share the Bell pair $|\varphi^{00}\rangle_{AB}$. Alice has qubit $A$ and Bob has qubit $B$. Taking the qubits in the order $S,A,B$, the state of all three is

$$
\begin{aligned}
|\Psi\rangle
&=|\psi\rangle_S\otimes|\varphi^{00}\rangle_{AB}\\
&=\frac{1}{\sqrt{2}}\left(
\alpha|000\rangle+\alpha|011\rangle
+\beta|100\rangle+\beta|111\rangle
\right).
\end{aligned}
$$

| Qubit | Held by | Starts in |
|---|---|---|
| $S$ | Alice | Unknown $\lvert\psi\rangle$ |
| $A$ | Alice | Half of $\lvert\varphi^{00}\rangle_{AB}$ |
| $B$ | Bob | Other half of $\lvert\varphi^{00}\rangle_{AB}$ |

## 2. Expansion in Alice's Bell basis

Nothing has happened yet; this is the same state, just written a different way. Grouping Alice's two qubits $S,A$ by Bell state gives

$$
\begin{aligned}
|\Psi\rangle=\frac{1}{2}\Bigl(
&|\varphi^{00}\rangle_{SA}\otimes|\psi\rangle_B\\
+{}&|\varphi^{01}\rangle_{SA}\otimes X|\psi\rangle_B\\
+{}&|\varphi^{10}\rangle_{SA}\otimes Z|\psi\rangle_B\\
+{}&|\varphi^{11}\rangle_{SA}\otimes XZ|\psi\rangle_B
\Bigr).
\end{aligned}
$$

Look at Bob's part in each line: it's already $|\psi\rangle$, or $|\psi\rangle$ with a known gate applied. The number in front is $1/2$ because the Bell states already have size 1. Each of the four Bell results has a chance of $1/4$.

## 3. Measurement and correction

1. Alice measures $S,A$ in the Bell basis and gets a result $(i,j)$.
2. Alice sends the two ordinary bits $i,j$ to Bob.
3. Bob applies $Z^iX^j$ and gets $|\psi\rangle$ back.

Gates written next to each other act from right to left, so Bob applies $X^j$ first, then $Z^i$. (A gate to the power 0 means "do nothing".)

| Alice's outcome $(i,j)$ | Bob's state before correction | Bob's correction |
| --- | --- | --- |
| $(0,0)$ | $\lvert\psi\rangle$ | $I$ |
| $(0,1)$ | $X\lvert\psi\rangle$ | $X$ |
| $(1,0)$ | $Z\lvert\psi\rangle$ | $Z$ |
| $(1,1)$ | $XZ\lvert\psi\rangle$ | $ZX$ |

To do the Bell measurement, Alice applies $\operatorname{CNOT}_{S\to A}$, then $H$ on $S$, then measures both qubits as ordinary 0/1 bits. $S$ gives $i$ and $A$ gives $j$.

## 4. Circuit

```text
S: |ψ⟩ ──●──H──measure Z → i
         │
A: ──────⊕─────measure Z → j
B: ──────────────────────────X^j──Z^i── |ψ⟩
```

$A$ and $B$ start as a shared Bell pair, and Bob's gates depend on the two bits he receives. Teleportation uses up the entanglement, and Alice doesn't keep a copy of the state. (Quantum physics forbids copying an unknown state.) See [IBM Quantum Learning: Quantum teleportation](https://quantum.cloud.ibm.com/learning/en/courses/basics-of-quantum-information/entanglement-in-action/quantum-teleportation) for a circuit-based derivation.
