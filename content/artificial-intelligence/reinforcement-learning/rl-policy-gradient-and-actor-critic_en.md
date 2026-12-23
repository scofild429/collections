---
title: "I-A-04 Policy Gradients"
permalink: ai/reinforcement_learning/rl_policy_gradient_and_actor_critic_en
---

[[rl-policy-gradient-and-actor-critic_zh|I-A-04 中文版]] · [[artificial-intelligence/reinforcement-learning/index|I-A Reinforcement learning]]

The methods so far learn values first and then pick the best-looking action. **Policy-gradient** methods skip that step. The policy $\pi_\theta$ is a function with adjustable numbers $\theta$ (for example a neural network), and they tweak those numbers directly in the direction that raises the expected return.

This page covers what exactly is being maximized, the exact gradient and how it follows from the probabilities of whole runs, the REINFORCE method with a baseline, and **actor-critic** methods, which also learn a value estimate to make the updates less noisy. Value functions and the advantage are defined in [[rl-mdp-and-bellman-equations_en#3. Value functions and advantage|I-A-01 value functions and advantage]]. Using these methods to fine-tune language models is covered in [[llm-rl-fine-tuning-with-ppo_en|I-B-08 RL Fine-Tuning of LLMs with PPO]].

## 1. Discounted and average-reward objectives

The usual goal is the expected discounted return, averaged over the starting states. For a fixed starting distribution $\rho_0$:

$$
J(\theta)=\mathbb E_{S_0\sim\rho_0}[V^{\pi_\theta}(S_0)]
=\mathbb E_{\pi_\theta}\left[\sum_{t\ge0}\gamma^tR_{t+1}\right].
$$

This is a discounted value, weighted by where you start. It isn't necessarily the long-run reward per step. For tasks that never end, that long-run average is a separate goal. If the process eventually settles into a steady pattern of visiting states (an **ergodicity** assumption), it is

$$
\bar r_\pi=\sum_s d_\pi(s)r_\pi(s)
=\lim_{T\to\infty}\frac1T\mathbb E_\pi\left[\sum_{t=0}^{T-1}R_{t+1}\right].
$$

Policy-gradient results for the average-reward goal use their own kind of values (differential value functions). Don't quietly swap in the discounted $Q^\pi$.

## 2. Occupancy measure and the exact gradient

The **occupancy** counts how often the policy visits each state, with later visits discounted. Unnormalized (not scaled to add up to one), it is

$$
\eta_\pi(s)=\sum_{t\ge0}\gamma^t\Pr_\pi(S_t=s\mid S_0\sim\rho_0).
$$

Then

$$
\nabla_\theta J=\sum_s\eta_\pi(s)\sum_a\nabla_\theta\pi_\theta(a\mid s)Q^\pi(s,a).
$$

For $d_\pi^\gamma=(1-\gamma)\eta_\pi$ and $\gamma<1$:

$$
\nabla_\theta J=\frac1{1-\gamma}\mathbb E_{S\sim d_\pi^\gamma,A\sim\pi}
[\nabla_\theta\log\pi_\theta(A\mid S)Q^\pi(S,A)].
$$

This is the **policy-gradient theorem**. Changing $\theta$ also changes which states get visited, and the theorem already takes that into account. It isn't an approximation just because no $\nabla d_\pi$ term shows up. The constant in front changes if you use a normalized goal. Sampling states with a different weighting can change the goal or the estimate.

## 3. REINFORCE and the log-derivative trick

The key tool is the **log-derivative trick**. For $\pi_\theta(a\mid s)>0$, the chain rule gives

$$
\nabla\log\pi_\theta(a\mid s)=\frac{\nabla\pi_\theta(a\mid s)}{\pi_\theta(a\mid s)}.
$$

### 3.1 From the objective to the estimator

Write the goal as an average over whole runs (**trajectories**) $\tau=(S_0,A_0,R_1,\ldots,S_T)$, each with the probability

$$
P_\theta(\tau)=\rho_0(S_0)\prod_{t=0}^{T-1}\pi_\theta(A_t\mid S_t)\,p(S_{t+1},R_{t+1}\mid S_t,A_t),
\qquad J(\theta)=\sum_\tau P_\theta(\tau)R(\tau),
$$

where $R(\tau)=\sum_{t=0}^{T-1}\gamma^tR_{t+1}$.

**Step 1: move the gradient onto the probability.** The reward of a given trajectory doesn't depend on $\theta$; only how likely the trajectory is does. Using the log-derivative trick on $P_\theta(\tau)$ turns the sum back into an average, which you can estimate from sampled episodes:

$$
\nabla_\theta J=\sum_\tau\nabla_\theta P_\theta(\tau)R(\tau)
=\sum_\tau P_\theta(\tau)\nabla_\theta\log P_\theta(\tau)R(\tau)
=\mathbb E_\tau[\nabla_\theta\log P_\theta(\tau)R(\tau)].
$$

**Step 2: only the policy depends on $\theta$.** The logarithm turns the product into a sum. The starting distribution and the world's own behavior (its dynamics) don't depend on $\theta$, so they vanish from the gradient. That means you don't need a model of the world:

$$
\nabla_\theta\log P_\theta(\tau)=\sum_{t=0}^{T-1}\nabla_\theta\log\pi_\theta(A_t\mid S_t).
$$

**Step 3: an action can't change earlier rewards.** Rewards that came before $A_t$ are already fixed when $A_t$ is chosen. Also, $\mathbb E_{A\sim\pi_\theta(\cdot\mid s)}[\nabla_\theta\log\pi_\theta(A\mid s)]=0$ (§3.2). So those earlier rewards, multiplied by $\nabla_\theta\log\pi_\theta(A_t\mid S_t)$, average out to zero. Only the rewards from time $t$ on are left, $\sum_{k\ge t}\gamma^kR_{k+1}=\gamma^tG_t$:

$$
\nabla_\theta J=\mathbb E\Big[\sum_{t=0}^{T-1}\gamma^tG_t\,\nabla_\theta\log\pi_\theta(A_t\mid S_t)\Big].
$$

Since $\mathbb E[G_t\mid S_t,A_t]=Q^\pi(S_t,A_t)$, this is the same theorem as in §2, just written as a sum over time steps instead of over the occupancy.

### 3.2 Why a baseline leaves the gradient unchanged

A **baseline** $b(s)$ is any number that depends only on the state, such as the average return from there. The probabilities of all actions always add up to one, so their gradients add up to zero:

$$
\mathbb E_{A\sim\pi_\theta(\cdot\mid s)}[\nabla_\theta\log\pi_\theta(A\mid s)\,b(s)]
=b(s)\sum_a\nabla_\theta\pi_\theta(a\mid s)
=b(s)\,\nabla_\theta\sum_a\pi_\theta(a\mid s)=b(s)\,\nabla_\theta1=0.
$$

So you can replace $G_t$ with $G_t-b(S_t)$, and the gradient stays the same on average. With $b=V^\pi$, the weight estimates the advantage $Q^\pi-V^\pi$: actions that did better than usual in that state get pushed up, and worse ones get pushed down. Subtracting the part of the return that has nothing to do with the action often makes the estimate much less noisy.

### 3.3 The REINFORCE update

Putting it together, the estimate from one complete episode, and the update, are

$$
\hat g=\sum_{t=0}^{T-1}\gamma^t\nabla_\theta\log\pi_\theta(A_t\mid S_t)[G_t-b(S_t)],
\qquad \theta\leftarrow\theta+\alpha\hat g.
$$

Compute every term with the policy that played the episode, before changing anything. A baseline that depends only on the state never changes the expected gradient. A well-chosen one makes it less noisy, but a random choice won't necessarily help. Treat the baseline and the advantage as fixed while updating the policy.

Writing out the log-derivative shows what one step does to the action that was taken:

$$
\theta\leftarrow\theta+\alpha\,\beta_t\,\nabla_\theta\pi_\theta(A_t\mid S_t),\qquad
\beta_t=\frac{\gamma^t[G_t-b(S_t)]}{\pi_\theta(A_t\mid S_t)}.
$$

When $\beta_t>0$, the step makes the action more likely; when $\beta_t<0$, less likely. Dividing by $\pi_\theta(A_t\mid S_t)$ makes up for how often each action gets picked. A common action gets many small pushes and a rare one a few bigger pushes, so no action wins just because it's picked often.

So a positive advantage nudges the action up and a negative one nudges it down, at least for a small enough step. That's not a promise about bigger steps, about the total reward going up, or about what happens in other states that share the same parameters.

## 4. Actor-critic

REINFORCE has to wait until the episode ends, and its estimates are noisy. Actor-critic methods add a second learner. The **actor** is the policy, which chooses actions. The **critic** estimates values and tells the actor, after each step, whether things went better or worse than expected.

```mermaid
flowchart LR
    Actor["Actor: policy"] -->|"action"| Env["Environment"]
    Env -->|"reward, next state"| Critic["Critic: value estimate"]
    Critic -->|"TD error"| Actor
```

A critic that learns $Q$ can use a Sarsa-style semi-gradient update:

$$
\delta_t^Q=R_{t+1}+\gamma Q_w(S_{t+1},A_{t+1})-Q_w(S_t,A_t),
\qquad w\leftarrow w+\alpha_w\delta_t^Q\nabla_wQ_w(S_t,A_t).
$$

For a critic that learns state values $V$, define

$$
A^\pi(s,a)=Q^\pi(s,a)-V^\pi(s),\qquad
\delta_t=R_{t+1}+\gamma V_w(S_{t+1})-V_w(S_t).
$$

$\delta_t$ is an **estimate of the advantage from one sample**, not its definition. With the true $V^\pi$, its average for a given $(s,a)$ equals $A^\pi(s,a)$, because the first two terms average to $Q^\pi(s,a)$ by step 3 of [[rl-mdp-and-bellman-equations_en#4.1 How the equation follows from the definitions|I-A-01 the Bellman derivation]]:

$$
\mathbb E[R_{t+1}+\gamma V^\pi(S_{t+1})\mid S_t=s,A_t=a]-V^\pi(s)=Q^\pi(s,a)-V^\pi(s)=A^\pi(s,a).
$$

So the actor can use the critic's one-step TD error instead of $G_t-b(S_t)$ from §3.2. It's the same advantage weight, but available after one step instead of at the end of the episode. A critic that's only approximately right adds some error.

A basic actor update is proportional to $\delta_t\nabla_\theta\log\pi_\theta(A_t\mid S_t)$, and the critic updates with $w\leftarrow w+\alpha_w\delta_t\nabla_wV_w(S_t)$. Include whatever discounting over time or occupancy weighting your chosen goal needs. The value after the episode ends is zero.

## 5. Off-policy actor-critic

Sometimes the data comes from a different policy, the **behavior policy** $\mu$, than the one you're training. The ratio $\rho_t=\pi_\theta(A_t\mid S_t)/\mu(A_t\mid S_t)$ can correct for **which actions were chosen in a given state**, as long as $\mu$ tries every action the target policy might take. This is **importance sampling**: if $\mu(a\mid s)>0$ wherever $\pi_\theta(a\mid s)>0$, then for any function $f$ of the action

$$
\mathbb E_{A\sim\pi_\theta(\cdot\mid s)}[f(A)]=\sum_a\mu(a\mid s)\frac{\pi_\theta(a\mid s)}{\mu(a\mid s)}f(a)=\mathbb E_{A\sim\mu(\cdot\mid s)}[\rho\,f(A)].
$$

With $f=\delta\,\nabla_\theta\log\pi_\theta$, the weighted actor step is $\rho_t\delta_t\nabla_\theta\log\pi_\theta(A_t\mid S_t)=\delta_t\nabla_\theta\pi_\theta(A_t\mid S_t)/\mu(A_t\mid S_t)$.

The ratio doesn't, on its own, fix the fact that the two policies **visit different states**. Getting a gradient that's right on average for the target policy may need corrections over whole trajectories or over states, or a different goal. Training the critic on someone else's data also needs a suitable method.

## 6. Shared or separate networks

The actor and critic can share one network (a shared backbone with two outputs) or use two separate ones. When they share, the two training goals can pull the shared numbers in different directions (gradient interference). That doesn't always mean one wipes out what the other learned. Separate networks need more memory. Shared ones can still give each output its own learning rate, weight the two losses differently or train them in turns. [Phasic Policy Gradient](https://arxiv.org/abs/2009.04416) is one way to split policy training and value training into separate phases. It doesn't prove that sharing always fails.
