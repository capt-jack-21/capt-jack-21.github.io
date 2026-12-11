---
title: Write the evals before the prompt
theme: ai
section: evals
type: opinion
date: 2026-10-14
summary: Most agent projects start by polishing a prompt and test it later, if at all. Starting with a small set of graded test questions changes what you build and tells you when a change made things worse.
tags: agents, evals, testing, prompt engineering, LLM
---
The usual way to build an agent: write a prompt, try a few questions by hand, tweak the wording, try again. It feels like progress. It is guessing, because nothing tells you whether the last change helped one question and broke three others.

**Write the tests first.** Twenty real questions with known good answers, before the first line of the prompt.

## What goes in the first twenty

- **Questions people actually ask**, in their words, typos included.
- **Questions where the data is missing**, so the right answer is "I can't find that".
- **Questions that need two or three tool calls**, to check the agent finishes the job.
- **Questions it must refuse**, such as an action the user is not allowed to take.

## Grade with checks, not opinions

Most answers can be checked by code:

- Does every number in the answer appear in a tool result?
- Did the agent call the tools it needed, and none it should not?
- Did a "not found" from a tool become "not found" in the answer?

Use a second model as a judge only for what code cannot check, such as whether the answer is clear, and give it a short, specific rubric.

## Run them on every change

A prompt edit, a new tool, a model upgrade: run the set and compare the score with the last run. A drop tells you what broke before a user does.

## What changes when you start here

You find out early which questions the tools cannot answer, so you fix the tools instead of the wording. And when someone asks "is the agent good enough?", you have a number instead of an impression.
