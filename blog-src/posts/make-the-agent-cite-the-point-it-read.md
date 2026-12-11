---
title: Make the agent cite the point it read
theme: ai
section: tools
type: problem
date: 2025-11-12
summary: An operations agent that says "the chiller supply is 6.8 °C" sounds confident whether it read that number or made it up. Give every tool result an id, make the answer cite it, and check the numbers before anyone sees them.
tags: agents, grounding, citations, guardrails, tool design, smart buildings
---
Think of a site engineer reporting to a manager. "The chiller is fine" is an opinion. "Supply water was 6.8 °C at 10:40, on the BMS trend for CH-1" is a fact you can check. Good engineers report the second way without being asked. An agent has to be made to.

**Every number in an agent's answer should point to the tool result it came from, and a check should reject any number that doesn't.**

## The problem

Language models are fluent with numbers. Ask about a building and the answer will contain values, units and times, nicely written. Most will be right. Some will be from a different point, a different hour, or nowhere at all. Nothing in the text tells the reader which is which.

## Step 1: give every reading an id

Tool results should be small, labelled and easy to point at.

```json
{
  "results": [
    { "ref": "r1", "point": "CH-1 chilled water supply temp", "value": 6.8, "unit": "°C",
      "at": "2025-11-12T10:40:00+05:30", "source": "bms" },
    { "ref": "r2", "point": "CH-1 chilled water return temp", "value": 12.1, "unit": "°C",
      "at": "2025-11-12T10:40:00+05:30", "source": "bms" }
  ]
}
```

The `ref` is short on purpose, so it costs almost nothing to cite. The full point name, unit and time go with every value, so the model never has to guess which reading it is looking at.

## Step 2: ask for citations in a fixed form

In the system prompt, keep it to one rule and one example:

> Every number you state about the site must be followed by the ref of the result it came from, like `6.8 °C [r1]`. If no result supports a number, don't state it. Say what you would need to look up instead.

A fixed form matters more than clever wording, because it makes the next step possible.

## Step 3: check before anyone reads it

A small function compares the answer with the results the tools actually returned during that conversation.

```python
import re

CITED = re.compile(r"(-?\d+(?:\.\d+)?)\s*(?:°C|%|kW|kWh|Pa|ppm)?\s*\[(r\d+)\]")

def check(answer: str, results: dict[str, dict]) -> list[str]:
    problems = []
    for ref in set(re.findall(r"\[(r\d+)\]", answer)):
        if ref not in results:
            problems.append(f"{ref} was never returned by a tool")
    for num, ref in CITED.findall(answer):
        r = results.get(ref)
        if r is None:
            continue
        decimals = len(num.split(".")[1]) if "." in num else 0
        if abs(float(num) - r["value"]) > 0.5 * 10 ** -decimals:
            problems.append(f"{num} does not match {ref} ({r['value']} {r['unit']})")
    uncited = re.sub(r"\[(r\d+)\]|\d{1,2}:\d{2}|\d{4}-\d{2}-\d{2}", "", CITED.sub("", answer))
    if re.search(r"\d+(?:\.\d+)?\s*(?:°C|%|kW|kWh|Pa|ppm)", uncited):
        problems.append("a measured value has no citation")
    return problems
```

The tolerance follows the rounding. If the answer says 7 and the reading is 6.8, that passes. If it says 7.3, it fails.

If the check finds problems, don't show the answer. Send the problems back to the model and ask it to fix them, once. If the second answer still fails, show the person the raw results with a short note, rather than a confident paragraph that might be wrong.

## Step 4: let the reader follow the trail

In the interface, turn each `[r1]` into a small link that shows the point, value and time. People rarely click them. But knowing they could changes how much they trust the answer, and the first time an answer looks odd, the trail is right there.

## What this doesn't catch

- **A right number used the wrong way.** The agent can cite the return temperature and call it the supply. Clear point names in the results help a lot here.
- **Sums and averages the model works out itself.** Better to give it a tool that does the arithmetic and returns the result with its own ref.
- **Stale data.** A cited reading from last week is still cited. Put the time in every result, and have tools say when data is older than expected, as in [teaching your agent's tools to say "I don't know"](../agent-tools-should-say-i-dont-know/).

## Things to remember

- Give every tool result a short id and its full context: point, value, unit, time and source.
- Ask for citations in one fixed form, so a plain function can check them.
- Check the numbers against what the tools really returned, and don't show an answer that fails.
- Let the agent do arithmetic through tools, not in its head, so every number has somewhere to point.
- Citations make wrong answers easy to spot. They don't make the agent right, so keep the results clear and current.
