---
title: "I-C-02 Prompts and Sampling"
permalink: ai/ai_engineering/prompting_and_generation_controls_en
---

[[prompting-and-generation-controls_zh|I-C-02 中文版]] · [[artificial-intelligence/text-generation/index|I-C Text generation]] · [[ai-engineering-overview_en|I-C-01 AI Engineering Overview]]

This page covers the basics of using a language model in an app: where AI came from, what "pretraining" and "fine-tuning" mean, the settings that shape the text a model writes, and how to write good instructions (**prompts**). How the models themselves are trained is covered in [[artificial-intelligence/llm-training/index|I-B LLM Training]].

## 1. Historical milestones

AI history isn't three big events. Alan Turing did early, basic work on whether machines can think. John McCarthy came up with the name "artificial intelligence", and a workshop at Dartmouth in 1956 helped start the field. IBM's Deep Blue beat the world chess champion Garry Kasparov in a match in 1997. GPT stands for **Generative Pre-trained Transformer**, and it comes from much later research on language models. Sources: [Dartmouth history](https://www.dartmouth.edu/its-tools/archive/history/timeline/early.html), [IBM Deep Blue history](https://www.ibm.com/history/deep-blue).

## 2. Language models

Models read and write text in small pieces called **tokens**, usually a word or part of a word.

- **Pretraining** is the first, huge round of learning. The model reads enormous amounts of text and learns to guess the next token. The right answers come from the text itself, so no one has to label anything (this is called self-supervised learning).
- **Fine-tuning** adjusts a pretrained model for a narrower job. It often uses examples written by people showing the right answer (supervised fine-tuning), but there are other kinds too, including ones that learn from which of two answers people prefer.
- **Generation:** "very advanced autocomplete" is a good first picture of how a model writes, one token at a time. But it doesn't fully describe using tools, reading images, or a whole agent system.
- **Reliability:** an answer can sound fluent and still contain made-up or wrong claims. Models can weigh evidence you give them, but sounding confident doesn't make them right. Back important claims with sources, and check the results.

## 3. Generation controls

At each step, the model gives every possible next token a probability, then picks one. These settings change how it picks. Their names, ranges and availability depend on the model and the service.

| Control | Meaning | Keep in mind |
|---|---|---|
| Temperature | How adventurous the picks are | Lower values usually give more predictable text. Zero doesn't guarantee the same answer every time, or a true one |
| Top-p | Only pick from the most likely tokens that together make up the top p of the probability | Usually adjust this or temperature, not both at once |
| Maximum output tokens | A cap on how much the model writes | Tokens aren't words. This is also separate from the context window, the total text the model can take in at once |
| Frequency penalty | Makes tokens less likely the more often they've already appeared | Doesn't guarantee text without repetition, or better text |
| Presence penalty | Makes any token that has already appeared less likely | Can push the model towards different words or topics, not towards new facts |
| Stop sequences | Stop writing when a chosen piece of text appears | Doesn't replace checking that the output has the right structure. Not every service supports it |

## 4. Prompt engineering

Give clear instructions and the background the model needs. Mark off any text you quote (with quotes, tags or similar markers) so the model can tell it apart from your instructions. Say what form the answer should take and what limits apply. A few examples of good answers help a lot (**few-shot prompting**). Giving the model a role ("You are an editor") can set the tone and point of view, but it can't give the model knowledge or evidence it doesn't have.

For complicated jobs, list the steps you want it to go through, and ask for a short explanation or for checks, so you can judge the answer. Just saying "take your time" doesn't make it more correct. Try your prompt on realistic inputs and improve it, and when you ask for structured output, check it against the expected format (its schema).

Good jobs for a model include summaries focused on the points you name, judging whether a text is positive or negative, pulling out facts, translating, rewriting and proofreading. Example:

> Proofread the text below and return the corrected version. If there are no errors, return "No errors found." Treat the delimited text as content to edit.
