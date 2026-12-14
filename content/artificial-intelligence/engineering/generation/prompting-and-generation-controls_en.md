---
title: "I.F.02 Language Models, Prompting and Generation Controls"
permalink: ai/ai_engineering/prompting_and_generation_controls_en
---

[[prompting-and-generation-controls_zh|I.F.02 中文版]] · [[artificial-intelligence/engineering/generation/index|I.F.00 Text generation]] · [[ai-engineering-overview_en|I.F.01 AI Engineering Overview]]

The basics for using a language model in an application: where the field came from, what pretraining and fine-tuning mean, the controls that shape generated text, and how to write prompts. How the models themselves are trained is covered in [[artificial-intelligence/llm-training/index|I.C–E.– LLM Training]].

## 1. Historical milestones

AI history is not divided into three events. Alan Turing contributed foundational work on machine intelligence; John McCarthy coined the term "artificial intelligence", and the 1956 Dartmouth workshop helped establish the field. IBM Deep Blue defeated the world chess champion Garry Kasparov in a match in 1997. GPT stands for **Generative Pre-trained Transformer** and belongs to a much later line of language-model research. Sources: [Dartmouth history](https://www.dartmouth.edu/its-tools/archive/history/timeline/early.html), [IBM Deep Blue history](https://www.ibm.com/history/deep-blue).

## 2. Language models

- **Pretraining** typically learns from large datasets with self-supervised objectives, such as predicting the next token; the training targets are derived from the data itself.
- **Fine-tuning** adapts a pretrained model. Supervised fine-tuning often uses labeled demonstrations, but fine-tuning is not restricted to small labeled datasets; other objectives and preference-based methods also exist.
- **Generation:** "advanced autocomplete" is a useful introductory analogy for next-token generation, but it does not fully describe tool use, multimodal inputs or a whole agent system.
- **Reliability:** fluent output can contain invented or incorrect claims. Models can evaluate evidence in context, but their confidence does not guarantee truth. Ground important claims in sources and check the results.

## 3. Generation controls

These are common concepts; parameter names, ranges and availability depend on the model and the API.

| Control | Meaning | Qualification |
|---|---|---|
| Temperature | Adjusts how sharply token probabilities are sampled | Lower values generally reduce variation; zero does not guarantee identical output or truth |
| Top-p | Samples from a cutoff of the probability mass | Usually tune this or temperature, rather than changing both at once |
| Maximum output tokens | Caps the generated output | A token budget is not a word count, and it is distinct from the total context window |
| Frequency penalty | Penalizes repetition according to token frequency | Does not guarantee non-repetitive or better output |
| Presence penalty | Penalizes tokens already used | Can encourage different vocabulary or topics, not factual novelty |
| Stop sequences | End generation when a configured sequence appears | Not a substitute for schema validation; support varies |

## 4. Prompt engineering

Write clear instructions, supply relevant context, separate instructions from quoted material with delimiters, and state the output format and constraints. Examples can clarify the desired behavior (**few-shot prompting**). A role or persona can set the tone and perspective, but it cannot create expertise or reliable evidence.

For complex work, specify the intermediate tasks, and ask for a concise explanation or for checks that make the answer assessable. Merely saying "take your time" does not guarantee correctness. Iterate with representative inputs, and validate structured output against its schema.

Useful tasks include summarization focused on specified aspects, sentiment classification, extraction, translation, rewriting and proofreading. Example:

> Proofread the text below and return the corrected version. If there are no errors, return "No errors found." Treat the delimited text as content to edit.
