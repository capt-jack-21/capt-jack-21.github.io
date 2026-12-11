---
title: Late data and continuous aggregates in TimescaleDB
theme: arch
section: timeseries
type: problem
date: 2024-11-19
summary: Your hourly rollup said one thing yesterday and the raw data says another today. Usually it is late data landing outside the refresh window. Here is how to measure it and size the window properly.
tags: TimescaleDB, continuous aggregates, late data, PostgreSQL, time-series
---
Think of a shop that closes its books every evening. A delivery note for Monday turns up on Thursday. If the shop never reopens Monday's books, Monday's total is wrong forever, and nobody will know unless they add up the receipts by hand.

Continuous aggregates in TimescaleDB work the same way. A policy refreshes a window of time on a schedule. Data that arrives late and lands outside that window doesn't make it into the rollup until something refreshes that range again.

**Measure how late your data really arrives, then make the refresh window cover it.**

## How the refresh window works

```sql
CREATE MATERIALIZED VIEW readings_hourly
WITH (timescaledb.continuous) AS
SELECT time_bucket('1 hour', time) AS bucket,
       point_id,
       avg(value) AS avg_value,
       min(value) AS min_value,
       max(value) AS max_value,
       count(*)   AS samples
FROM readings
GROUP BY bucket, point_id;

SELECT add_continuous_aggregate_policy('readings_hourly',
  start_offset      => INTERVAL '2 days',
  end_offset        => INTERVAL '1 hour',
  schedule_interval => INTERVAL '30 minutes');
```

Every 30 minutes, the policy refreshes the range from two days ago up to one hour ago. A reading that arrives three days late changes the raw table, and TimescaleDB notes that the range has changed, but this policy never looks that far back. The hourly view keeps the old numbers.

## Where late data comes from

In IoT it is normal, not rare.

- A gateway loses its internet link for a weekend and uploads everything on Monday.
- A device buffers to flash and drains the buffer slowly after it reconnects.
- Someone backfills a month of history for a newly connected site.
- A device's clock was wrong and gets corrected.

## Step 1: measure it

You can only measure lateness if you store when each row arrived as well as when it was measured. Add a column if you don't have one:

```sql
ALTER TABLE readings ADD COLUMN ingested_at timestamptz NOT NULL DEFAULT now();
```

After a week, look at the gap:

```sql
SELECT percentile_cont(ARRAY[0.5, 0.99, 0.999])
         WITHIN GROUP (ORDER BY ingested_at - time) AS lateness
FROM readings
WHERE ingested_at > now() - INTERVAL '7 days';
```

The median tells you about normal network delay. The 99.9th percentile tells you about the outages. That last number is the one that should size your window.

## Step 2: size the window

| What you found | What to do |
|---|---|
| Almost everything arrives within an hour | Keep a short `start_offset`, a day or two, and refresh often |
| Outages of a few days are normal | Set `start_offset` past your worst normal outage, for example 7 days |
| Occasional backfills months back | Don't stretch the policy for them. Refresh that range by hand after the backfill |

A wider window costs more work on every run, so don't set it to a year just to be safe. Cover the normal case with the policy and handle the rare case on purpose.

## Step 3: refresh by hand after a backfill

```sql
CALL refresh_continuous_aggregate('readings_hourly',
  '2024-10-01 00:00+05:30', '2024-11-01 00:00+05:30');
```

Make this part of your backfill script, not something a person has to remember. A second policy that runs nightly over a wider range, say 30 days, is another option if late data is common but not urgent.

## A note on real-time aggregates

With real-time aggregation turned on (`materialized_only = false`), a query against the view also reads raw rows newer than what has been materialized. That helps with the most recent hour. It does nothing for late data in older buckets, which is the problem here. Recent versions of TimescaleDB turn real-time aggregation off by default, so check which one you have before you rely on it.

## Check that it worked

Pick an hour you know had late data and compare the rollup with the raw table:

```sql
SELECT h.samples AS in_rollup, count(r.*) AS in_raw
FROM readings_hourly h
JOIN readings r
  ON r.point_id = h.point_id
 AND r.time >= h.bucket AND r.time < h.bucket + INTERVAL '1 hour'
WHERE h.point_id = 1234 AND h.bucket = '2024-11-11 10:00+05:30'
GROUP BY h.samples;
```

If the two counts differ, that bucket hasn't been refreshed since the late rows arrived.

## Things to remember

- Store when each row arrived, not just when it was measured. Without it you are guessing about lateness.
- Size `start_offset` from your real outages, not from a round number that felt safe.
- Backfills should refresh their own range as the last step of the job.
- Real-time aggregation helps with the newest data, not with late data in old buckets.
- Keep a sample count in the rollup. It is the quickest way to spot a bucket that is missing rows.
