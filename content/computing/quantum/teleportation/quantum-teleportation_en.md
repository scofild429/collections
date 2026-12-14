---
title: "II.F.01 Quantum Teleportation"
permalink: notes/quantum_computation/quantum_teleportation_en
---

[[quantum-teleportation_zh|II.F.01 中文版]] · [[computing/quantum/teleportation/index|II.F.00 Quantum teleportation]] · [[quantum-computation-overview_en|II.E.01 Quantum Computation]]

Alice moves an unknown qubit state to Bob using one shared Bell pair and two classical bits. The protocol uses the Bell states and CNOT from [[quantum-two-qubit-gates-and-entanglement_en|II.E.04 Two-Qubit Gates and Entanglement]] and the Pauli corrections from [[quantum-single-qubit-gates-and-measurement_en#1. Pauli gates|II.E.03 Single-Qubit Gates §1]].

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

Alice holds a qubit $S$ in the unknown state

$$
|\psi\rangle_S=\alpha|0\rangle_S+\beta|1\rangle_S.
$$

Alice and Bob also share $|\varphi^{00}\rangle_{AB}$: Alice holds $A$, and Bob holds $B$. In qubit order $S,A,B$, the joint state is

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

Regrouping the same state in the Bell basis of $S,A$ gives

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

The prefactor is $1/2$ because the Bell states are already normalized. Each Bell outcome has probability $1/4$.

## 3. Measurement and correction

1. Alice measures $S,A$ in the Bell basis, obtaining the label $(i,j)$.
2. Alice sends the two classical bits $i,j$ to Bob.
3. Bob applies $Z^iX^j$ to recover $|\psi\rangle$.

Operator products act from right to left: Bob applies $X^j$ first, then $Z^i$.

| Alice's outcome $(i,j)$ | Bob's state before correction | Bob's correction |
| --- | --- | --- |
| $(0,0)$ | $\lvert\psi\rangle$ | $I$ |
| $(0,1)$ | $X\lvert\psi\rangle$ | $X$ |
| $(1,0)$ | $Z\lvert\psi\rangle$ | $Z$ |
| $(1,1)$ | $XZ\lvert\psi\rangle$ | $ZX$ |

Alice implements the Bell measurement by applying $\operatorname{CNOT}_{S\to A}$, then $H$ on $S$, then measuring both qubits in the computational basis. The outcomes on $S$ and $A$ are $i$ and $j$, respectively.

## 4. Circuit

```text
S: |ψ⟩ ──●──H──measure Z → i
         │
A: ──────⊕─────measure Z → j
B: ──────────────────────────X^j──Z^i── |ψ⟩
```

Here $A,B$ start in a shared Bell state; Bob's gates depend on the received classical bits. Teleportation consumes that entanglement and does not leave Alice with a copy of the unknown state. See [IBM Quantum Learning: Quantum teleportation](https://quantum.cloud.ibm.com/learning/en/courses/basics-of-quantum-information/entanglement-in-action/quantum-teleportation) for a circuit-based derivation.
