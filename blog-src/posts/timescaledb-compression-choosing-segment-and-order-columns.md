---
title: TimescaleDB compression: choosing the segment and order columns
theme: arch
section: timeseries
type: teardown
date: 2024-09-10
summary: Compression is where TimescaleDB saves the most storage, and two settings decide how well it works. Here is how to pick them for sensor data, and how to check you picked well.
tags: TimescaleDB, PostgreSQL, compression, time-series, cost
---
Sensor data piles up. A platform that keeps years of readings spends most of its database bill on rows nobody has looked at since last month. TimescaleDB's compression turns those old rows into compact, column-by-column batches, and queries can still read them with plain SQL.

How well it works comes down to two settings: **what you segment by** and **what you order by**. Get them right and old data becomes small and still fast to query. Get them wrong and you save little, or make your common queries slower.

## How compression lays out the data

A hypertable is split into chunks, one per time range. When a chunk is compressed, TimescaleDB groups its rows into batches of up to a thousand. Inside a batch, each column is stored together and compressed with a method suited to its type.

The two settings decide how the batches are built:

- **Segment by:** rows with the same value in these columns go into the same batches. Think of it as *"keep each sensor's readings together"*.
- **Order by:** the order of rows inside each batch. TimescaleDB also keeps the minimum and maximum of this column for each batch, so a query can skip batches that cannot match.

## The setup

For a readings table with one row per point per timestamp:

```sql
ALTER TABLE readings SET (
  timescaledb.compress,
  timescaledb.compress_segmentby = 'point_id',
  timescaledb.compress_orderby   = 'ts DESC'
);

SELECT add_compression_policy('readings', INTERVAL '7 days');
```

Chunks older than seven days are compressed in the background.

## Choosing the segment column

Pick the column your queries filter on with an exact match, nearly always the sensor or point ID. A question like *"this point, last month"* then opens only that point's batches.

Two ways to get it wrong:

- **Too many distinct values.** Segmenting by something close to unique, such as a reading ID, leaves one or two rows per batch. There is nothing to compress.
- **Too few.** Segmenting by a site with only a handful of values makes huge, mixed batches, and a query for one point has to open all of them.

In a multi-tenant table, segment by tenant and point together, since every query filters on both anyway.

## Choosing the order column

For sensor data this is almost always time, newest first. Readings from one sensor change slowly over time, so sorting by time puts similar values next to each other, which is what the compression methods are good at. It also makes the stored minimum and maximum useful for skipping batches in time-range queries.

## When to compress

Compress a chunk once it stops getting writes. Set the policy longer than your chunk interval plus the longest delay you expect for late data. Writing into compressed chunks works, but it costs more, so it should be the exception.

## Check what you got

```sql
SELECT pg_size_pretty(before_compression_total_bytes) AS before,
       pg_size_pretty(after_compression_total_bytes)  AS after
FROM hypertable_compression_stats('readings');
```

Then run your three most common queries against compressed data and compare their times with the same queries on uncompressed data. The size saving is only half the result. The other half is whether the dashboards are still fast.

## Trade-offs

- **Changing your mind costs work.** New settings apply as chunks are compressed. Old chunks keep the old layout until you decompress and compress them again, so test on a copy of real data first.
- **Wide tables compress differently.** A table with one column per measurement behaves differently from one row per point. Test with your own shape of data.
- **Updates and deletes on old data are slower.** If old readings get corrected often, keep a longer uncompressed window.

## Before you turn it on

1. Which column do your queries always filter on with an exact match?
2. How many distinct values does it have per chunk?
3. How late can data arrive?
4. Have you timed your common queries on a compressed copy?
