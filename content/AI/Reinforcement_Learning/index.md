---
title: "Reinforcement Learning"
---

# Reinforcement Learning

The foundations of reinforcement learning, in the order they build on each other: the decision process and its Bellman equations, solving them with a known model, learning values from experience, and optimizing a policy directly. The notes use discrete states and actions; their use for fine-tuning language models continues in [[AI/LLM_Training/index|LLM Training]]. Every note below links to its Chinese version at the top.

## Foundations

The problem and its equations, solved with a known model.

1. [[RL_MDP_and_Bellman_Equations_EN|Markov Decision Processes and Bellman Equations]]: states, actions, rewards, returns, value functions, the advantage and the Bellman equations.
2. [[RL_Dynamic_Programming_EN|Dynamic Programming]]: value iteration, policy iteration and the truncated form between them.

## Learning from experience

Methods that need no model of the environment.

1. [[RL_Monte_Carlo_and_Temporal_Difference_EN|Monte Carlo and Temporal-Difference Learning]]: first- and every-visit Monte Carlo, exploration, TD prediction, Sarsa, Q-learning and DQN.
2. [[RL_Policy_Gradient_and_Actor_Critic_EN|Policy Gradient and Actor-Critic]]: the policy-gradient theorem, REINFORCE with a baseline, and actor-critic methods.
