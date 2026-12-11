---
title: Fewer databases, smaller bill: consolidating time-series stores
theme: arch
section: cloud
type: decision
date: 2025-01-21
summary: Platforms tend to collect databases the way kitchens collect gadgets. Folding your time-series stores into one well-run Postgres cuts the bill, and the bigger saving is the work you stop doing.
tags: TimescaleDB, PostgreSQL, cloud cost, consolidation, architecture
---
Think of a kitchen where every new dish came with its own appliance. A bread maker, a rice cooker, a yoghurt maker, a slow cooker. Each one made sense on the day it was bought. Now the counter is full, half of them need descaling, and you pay for the space whether you cook or not.

Platforms grow the same way. One team picks a time-series database for telemetry. Another keeps metadata in Postgres. A third adds a separate store for alarms, and someone puts a cache in front of all of it. Each choice was reasonable. Together they cost far more than they should.

**If your data fits in one well-run Postgres with TimescaleDB, keep it in one. Split only when a workload really needs its own home.**

## Where the money actually goes

The storage line on the bill is rarely the problem. These are.

| Cost | Why it multiplies |
|---|---|
| Minimum instance size | Every managed database has a floor you pay even when it is idle |
| High availability | Each store needs its own standby, so every database is paid for twice |
| Backups and restores | Each one has its own schedule, retention and restore drill, or none at all |
| Moving data between them | Sync jobs, queues and network transfer to join data that lives apart |
| People's time | Upgrades, alerts, tuning and security patches, once per engine |

The last row is the one teams underestimate. Two database engines means two sets of skills, two upgrade calendars and two kinds of 2 am incident.

## What one store gives you

- **Joins instead of sync jobs.** Readings, devices, sites and tenants sit side by side, so a dashboard query is one SQL statement, not a pipeline.
- **One backup, one restore test, one standby.**
- **One security model.** Row-level security keeps tenants apart in one place (see [one policy that keeps tenants apart](../one-policy-that-keeps-tenants-apart-postgres-row-level-security/)).
- **Compression where it counts.** Old readings shrink a lot with [the right segment and order columns](../timescaledb-compression-choosing-segment-and-order-columns/), which takes care of most of the storage worry.

## How to move without a big bang

1. **Make a list.** Every store, what it holds, who reads it, how big it is and what it costs each month.
2. **Pick the first one to fold in.** Choose the one with the most joins to Postgres data. That is where you win back the most work.
3. **Write to both.** New data goes to the old store and the new hypertable at the same time.
4. **Backfill history**, then refresh any rollups over that range.
5. **Compare.** Run the same questions against both for a week. Counts per day, sums per device, the first and last reading. Any difference gets explained before you move on.
6. **Move the readers**, one service at a time, behind a setting you can flip back.
7. **Stop writing to the old store, keep it read-only for a few weeks, then switch it off.**

Then pick the next one. Doing them one by one is slower on paper and much faster in practice, because each move teaches you something for the next.

## The risks, and what to do about them

| Risk | What helps |
|---|---|
| One heavy query slows everyone | Statement timeouts, a connection pooler, and a read replica for reports and exports |
| A bigger blast radius | Tested restores, a standby in another zone, and alerts on replication lag |
| Upgrades touch everything at once | Upgrade a copy first and replay real queries against it |
| Teams step on each other's tables | One schema per service and clear ownership of each one |

## When not to consolidate

- A workload with very different needs, like full-text search over logs or a huge analytical scan engine.
- Data that rules or a customer contract say must live apart.
- A store that a separate team owns end to end and runs well. Merging it saves money and costs goodwill.

## Things to remember

- The bill grows with the number of databases, not just the amount of data. Count the standbys, backups and people's time, not only storage.
- Joins are the quiet reason to consolidate. Every sync job you delete is one less thing that can break at night.
- Move one store at a time, write to both, compare, then switch the readers.
- Plan for the noisy neighbour from day one with timeouts, a pooler and a replica for heavy reads.
- Some data really does need its own home. Consolidate by default, not by rule.
