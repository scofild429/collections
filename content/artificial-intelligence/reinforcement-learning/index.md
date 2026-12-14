---
title: "I-A Reinforcement learning"
permalink: ai/reinforcement_learning/index
cssclasses: [reading-index]
---

Study how an agent chooses actions in examples with discrete states and actions. Work through a known decision process first, then learn from sampled experience. Each note derives its main formulas in a few short steps.

- **[[rl-mdp-and-bellman-equations_en|I-A-01 MDPs and Bellman]]** — Define states, actions, rewards and returns. Derive the Bellman equations from the return recursion, write them in matrix form and calculate the advantage of an action.
- **[[rl-dynamic-programming_en|I-A-02 Dynamic Programming]]** — See why the iterations converge, compare value iteration and policy iteration with the policy improvement theorem, then try the truncated method between them. When the agent only sees samples, continue with [[rl-monte-carlo-and-temporal-difference_en|I-A-03 model-free learning]].
- **[[rl-monte-carlo-and-temporal-difference_en|I-A-03 Monte Carlo and TD]]** — Compare first-visit and every-visit Monte Carlo. Derive TD prediction as a Robbins–Monro root search, then see which Bellman equation Sarsa, Q-learning and DQN each sample.
- **[[rl-policy-gradient-and-actor-critic_en|I-A-04 Policy Gradients]]** — Derive the policy gradient from trajectory probabilities and see why a baseline keeps it unbiased. Apply it to REINFORCE, then move to actor-critic methods. See how a generated token becomes an action in [[llm-rl-fine-tuning-with-ppo_en|I-B-08 LLM fine-tuning with PPO]]. For an application to language models, continue with [[artificial-intelligence/llm-training/index|I-B LLM training]].
