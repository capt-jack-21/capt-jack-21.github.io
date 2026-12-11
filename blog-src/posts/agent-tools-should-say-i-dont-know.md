---
title: Teach your agent's tools to say "I don't know"
theme: ai
section: tools
type: opinion
date: 2024-08-20
summary: When a tool returns an empty list, an AI agent fills the gap with a guess. Tools that report what they could not find are the cheapest guardrail you can add.
tags: agents, tool use, Claude, grounding, evals, building automation
---
An operator asks a building agent: *"Any alarms on AHU-3?"* The agent calls a tool, the tool returns an empty list, and the agent answers: *"No, AHU-3 has no active alarms."*

The answer sounds right. It is wrong. The point is named `AHU-03` in the system, so the tool found nothing to look at. An empty list meant *"I don't know"*, and the model read it as *"all clear"*.

**The tool decides what is true. The model decides how to say it.** So the tool has to be honest about what it could not find.

## Return a status, not just data

Instead of `[]`, the tool returns why it is empty:

```json
{
  "status": "not_found",
  "asked_for": "AHU-3",
  "reason": "no equipment with that name",
  "near_matches": ["AHU-03"]
}
```

Now the agent can say what really happened, or try again with `AHU-03`.

A small set of statuses covers most cases:

| Status | Meaning |
|---|---|
| `ok` | Found it, here is the data |
| `not_found` | Nothing by that name or in that range |
| `stale` | Found it, but the last value is old, with its age |
| `no_access` | It exists, but this user may not see it |
| `partial` | Some sources answered and some did not |

## Back it up in two places

- **In the instructions:** if a tool says `not_found`, `stale` or `partial`, say so plainly and never fill the gap with an assumption.
- **In the evals:** write test cases where the data is missing on purpose, and fail any answer that sounds sure of itself. A guardrail you never test is a hope.

## Why it matters

A wrong answer from an agent costs more than no answer, because people act on it. Making every tool report what it could not do takes an afternoon. It removes a whole class of confident wrong answers before anyone has to write a clever prompt.
