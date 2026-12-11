---
title: Text-to-SQL on time-series: give the agent views, not tables
theme: ai
section: tools
type: decision
date: 2025-03-18
summary: Pointing an AI agent at raw time-series tables gets you slow, wrong and sometimes dangerous queries. A few well-described views make its job small enough to get right.
tags: text-to-SQL, agents, TimescaleDB, PostgreSQL, guardrails
---
Ask an agent *"what was the average supply temperature on floor 3 last week?"* and let it write SQL against your raw tables. It has to find the right table, join points to equipment to floors, guess which column holds the unit, and remember to bucket by time. Every step is a chance to be wrong, and a query that scans a year of raw readings can slow the database for everyone.

**Give the agent a small set of views, each built for one kind of question, and nothing else.**

## What a good view looks like

```sql
CREATE VIEW agent.point_hourly AS
SELECT s.name AS site, e.name AS equipment, p.name AS point, p.unit,
       h.bucket AS hour, h.avg_value, h.min_value, h.max_value
FROM   readings_hourly h
JOIN   points p    ON p.id = h.point_id
JOIN   equipment e ON e.id = p.equipment_id
JOIN   sites s     ON s.id = e.site_id;

COMMENT ON VIEW agent.point_hourly IS
  'Hourly average, min and max per point. Use for any question over more than a day.';
```

The joins are done once, by a person. Names and units come along for free. The hourly data comes from a rollup, so even a year-long question is cheap. The comment tells the agent when to use it.

## The rules around it

- **A read-only role** that can see the `agent` schema and nothing else.
- **A statement timeout and a row limit**, so one bad query cannot hurt anyone.
- **Three to six views**, not thirty. Fewer choices, fewer wrong choices.
- **Descriptions on every column**, written for someone who has never seen the schema.

## What you give up

Some questions will not fit the views. That is fine: the agent should say it cannot answer, and the question goes on the list for the next view. A growing list of unanswered questions is a better design input than an agent that guesses.
