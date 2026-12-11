---
title: Decision record: keeping time-series in Postgres with TimescaleDB
theme: arch
section: timeseries
type: decision
date: 2025-06-18
summary: Why I keep sensor history in the same Postgres database as everything else, using TimescaleDB, and when I would choose a separate time-series database instead.
tags: TimescaleDB, PostgreSQL, time-series, architecture, multi-tenant
---
Every IoT platform reaches the same fork early: put sensor readings in a dedicated time-series database, or keep them in Postgres next to everything else. I keep choosing Postgres with TimescaleDB. This is the decision record, written the way I would write it for a team.

## Context

Readings are only half of the data. The other half is what the readings mean: which site, which asset, which tenant, which unit, which alarm limits. Almost every useful question joins the two. *"Show the supply temperature for every air handler on floor 3 of this customer's buildings"* is a time-series query and a metadata query at the same time.

## Options

| Option | Strength | Cost |
|---|---|---|
| Dedicated time-series database | Very high write rates, built-in downsampling | A second database to run, secure and back up, and joins done in application code |
| Plain Postgres tables | One database, full SQL | Large tables get slow and expensive to keep |
| Postgres with TimescaleDB | Time partitioning, compression and rollups inside Postgres | You depend on the extension and its licence |

## Decision

Postgres with TimescaleDB, because:

- **Joins stay in SQL.** Readings and metadata sit in one database, so the question above is one query.
- **One security story.** Row-level security can keep each tenant to its own rows for both readings and metadata. One set of roles, one audit trail.
- **One thing to operate.** One backup, one restore drill, one monitoring setup, one set of skills on the team.
- **History stays affordable.** Compression shrinks older data a great deal, and continuous aggregates keep hourly and daily rollups up to date without a batch job.

## Consequences

- **Plan the write path.** One Postgres node has a ceiling. Batch inserts, keep indexes few and lean, and measure before you promise a number.
- **Chunk size and compression settings matter.** Choose them from how the data is queried, not from defaults.
- **Changing old data costs more.** Late or corrected readings that land in compressed chunks are slower to write. Decide how late is too late.
- **Check what your cloud offers.** Not every managed Postgres ships the extension, and some ship only the Apache-licensed edition, which leaves out compression and continuous aggregates.

## When I would choose otherwise

If the platform only ever needs metrics with labels, nobody joins them to business data, and the write rate is far beyond what a tuned Postgres node handles, a dedicated time-series database is the simpler answer. For platforms where the value is in the joins, Postgres wins.
