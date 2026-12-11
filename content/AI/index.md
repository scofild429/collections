---
title: "AI"
---

# AI

How large language models are trained and aligned, the reinforcement learning behind that alignment, and how applications are built on top of LLMs with embeddings, vector search and agents. These are older single-file notes, without the English/Chinese note pairs used in the other folders.

## Training language models

From the tokenizer to alignment: how an LLM is built, and the reinforcement learning used to tune it.

1. [[LLM|LLM Training]]: BPE tokenizers, embedding and hidden width, position encodings, Flash Attention, the training objective, policy-gradient methods from VPG through TRPO and PPO to GRPO and DPO, on-policy distillation, and Tensor Cores with mixed precision.
2. [[RL|RL]]: Markov decision processes, the Bellman equation, dynamic programming, Monte Carlo and temporal-difference methods, policy gradients and actor-critic, then RL for LLMs, GRPO, mixture of experts and multi-token training.

## Building AI applications

Using language models in software: prompts, embeddings, vector databases and agents.

1. [[TuringCollege|AI Engineering]]: prompting, embeddings and semantic similarity, vector search and recommendation, storing embeddings in SQLite, choosing and deploying a vector database, agents with tools and persistent conversation state, middleware, and LangGraph pauses and resumption.
