---
title: Governing an operations agent: approvals, audit trail and least privilege
theme: ai
section: safety
type: opinion
date: 2025-09-23
summary: An agent that can read a building is a search tool. An agent that can change a setpoint is a colleague with a key. Here is how to give it the key without losing sleep.
tags: agents, governance, approvals, audit, least privilege, smart buildings
---
Think of a new facilities technician on their first week. They can walk every floor and read every gauge. They can't open the plant room on their own, every job they do goes in the logbook, and anything unusual needs a supervisor to sign it off. Nobody thinks this is a lack of trust. It is just how you let someone useful near expensive equipment.

An operations agent deserves exactly the same treatment.

**Let the agent read almost anything, let it change a few things with a person's yes, and write every action down.**

## Sort the tools into three piles

Before you write a single prompt, list every tool the agent could have and put each one in a pile.

| Pile | Examples | What the agent may do |
|---|---|---|
| Read | Current values, trends, alarms, equipment lists, schedules | Call it freely |
| Change, with approval | Change a setpoint, override a schedule, acknowledge an alarm | Propose it, wait for a named person to approve |
| Never | Life safety systems, fire and smoke control, access control, firmware updates | The tool does not exist for the agent |

The third pile matters most. "Never" should not be a sentence in the system prompt asking the model to be careful. It should be the absence of a tool. A model can't call what it was never given.

## Approvals that mean something

An approval is only useful if the person approving knows what they are saying yes to. So the agent should produce a proposal that a tired person can read in ten seconds:

```json
{
  "action": "set_point",
  "target": "AHU-2 supply air temperature setpoint",
  "from": 14.0,
  "to": 15.5,
  "unit": "°C",
  "until": "2025-09-23T18:00:00+05:30",
  "reason": "Floor 4 has been below 21 °C since 09:10 with the AHU at minimum load."
}
```

Three things make this work.

- **The current value is in the proposal.** People approve changes, not absolute numbers.
- **Every override has an end time.** An agent's change that quietly lasts forever is how a building ends up running a temporary fix for a year.
- **The tool checks the request again when it runs.** If the setpoint moved since the proposal was made, or the new value is outside the allowed range for that point, the tool refuses. The approval was for a specific change, not a blank cheque.

## Least privilege, in practice

The model never holds credentials. Each tool runs with its own service identity, and that identity can do exactly what the tool needs and nothing more.

- The read tools use a read-only database role that sees a small set of views.
- The setpoint tool can write to a list of points, and each point has a minimum and maximum written next to it.
- Each site or customer gets its own scope, so a prompt about one building can never touch another.

If someone manages to talk the model into trying something odd, the worst it can do is what its tools allow. That is the whole point.

## An audit trail people will actually read

Write one row for every tool call that changes something, and for every proposal, approved or not.

```sql
CREATE TABLE agent_audit (
  id           bigserial PRIMARY KEY,
  at           timestamptz NOT NULL DEFAULT now(),
  conversation text        NOT NULL,
  tool         text        NOT NULL,
  request      jsonb       NOT NULL,
  approved_by  text,
  approved_at  timestamptz,
  result       text        NOT NULL,   -- proposed, done, refused, expired
  detail       jsonb
);
```

Two habits make the log worth having. Keep the agent's stated reason next to the action, because "why did it do that?" is always the first question. And make the log something the agent can't write to except through the tools, so the record can't be edited after the fact.

## Start small and widen it

On day one, every change goes through approval, even the boring ones. After a few weeks you will see which proposals people approve every single time without a second look. Those are the candidates for running on their own, with tight limits and the same audit row. Widen one kind of action at a time, and only because the log shows it is safe, not because it feels safe.

## Things to remember

- Decide what the agent can never do first, and make that true by leaving the tool out, not by asking nicely in the prompt.
- A good proposal shows the old value, the new value, the reason and when it ends. If it doesn't fit on a phone screen, it is too long.
- The tool should check the request again at the moment it runs. Approvals go stale quickly.
- Give each tool its own narrow credentials. The model should never see a password or a key.
- Log every proposal and every action with the reason attached. You will be glad of it the first time something odd happens at 3 am.
