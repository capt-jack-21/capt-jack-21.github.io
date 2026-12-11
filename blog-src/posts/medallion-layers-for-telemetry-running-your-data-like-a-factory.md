---
title: Medallion layers for telemetry: running your data like a factory
theme: arch
section: pipelines
type: teardown
date: 2024-03-12
summary: Bronze, silver and gold sound like marketing. For sensor data they work like a factory: goods in, a production line, and finished goods out. Here are the stations in each layer, step by step, worked through for a packaging line, an office building and a vehicle fleet.
tags: data architecture, medallion, telemetry, data quality, TimescaleDB, data lake
---
A factory does not let raw material go straight onto the shipping truck. It comes in at goods-in, gets checked and logged, moves down a production line through fixed stations, and only then is packed and shipped. If a batch turns out bad, the factory can trace it back to the delivery it came from.

Sensor data needs the same discipline. "Medallion architecture" is the usual name for it: three layers called **bronze**, **silver** and **gold**. Forget the names for a moment and think of them as:

| Layer | Factory version | What it holds |
|---|---|---|
| Bronze | Goods-in | Every message exactly as the device sent it |
| Silver | Production line | One clean, trusted reading per point per moment |
| Gold | Finished goods | The numbers people actually look at |

**The rule: data only moves forward, and every layer can be rebuilt from the one before it.**

<figure class="diagram"><svg viewBox="0 0 640 200" role="img" aria-label="Data flows from goods-in (bronze) through a production line (silver) to finished goods (gold). A quality check counts what enters and leaves each layer." style="width:100%;height:auto;font-family:ui-monospace,Consolas,monospace"><rect x="10" y="20" width="180" height="96" rx="8" fill="#fff" stroke="#0a0a0a" stroke-width="3"/><text x="100" y="44" text-anchor="middle" font-size="13" font-weight="700" fill="#0a0a0a">BRONZE</text><text x="100" y="62" text-anchor="middle" font-size="10" fill="#0a0a0a">goods-in</text><text x="100" y="84" text-anchor="middle" font-size="10" fill="#0a0a0a">receive · stamp</text><text x="100" y="100" text-anchor="middle" font-size="10" fill="#0a0a0a">store · count</text><rect x="230" y="20" width="180" height="96" rx="8" fill="#ffde00" stroke="#0a0a0a" stroke-width="3"/><text x="320" y="44" text-anchor="middle" font-size="13" font-weight="700" fill="#0a0a0a">SILVER</text><text x="320" y="62" text-anchor="middle" font-size="10" fill="#0a0a0a">production line</text><text x="320" y="84" text-anchor="middle" font-size="10" fill="#0a0a0a">decode · normalise · dedupe</text><text x="320" y="100" text-anchor="middle" font-size="10" fill="#0a0a0a">map · validate · reorder</text><rect x="450" y="20" width="180" height="96" rx="8" fill="#fff" stroke="#0a0a0a" stroke-width="3"/><text x="540" y="44" text-anchor="middle" font-size="13" font-weight="700" fill="#0a0a0a">GOLD</text><text x="540" y="62" text-anchor="middle" font-size="10" fill="#0a0a0a">finished goods</text><text x="540" y="84" text-anchor="middle" font-size="10" fill="#0a0a0a">roll up · define KPIs</text><text x="540" y="100" text-anchor="middle" font-size="10" fill="#0a0a0a">shape for users</text><path d="M190 68L230 68" stroke="#0a0a0a" stroke-width="3" fill="none" stroke-linecap="round"/><path d="M410 68L450 68" stroke="#0a0a0a" stroke-width="3" fill="none" stroke-linecap="round"/><rect x="10" y="144" width="620" height="40" rx="8" fill="#0a0a0a" stroke="#0a0a0a" stroke-width="3"/><text x="320" y="169" text-anchor="middle" font-size="12" font-weight="700" fill="#ffde00">QUALITY CONTROL · count in and out of every layer · quarantine, never delete</text></svg><figcaption>Three layers, each a set of stations, with one quality check running across all of them.</figcaption></figure>

## Bronze: goods-in

Goods-in does not fix anything. It accepts the delivery, writes down what arrived and when, and puts it on the shelf.

1. **Receive as-is.** Keep the raw payload byte for byte, even if it looks broken.
2. **Stamp it.** Add the time it was received, the topic or source, and the device ID.
3. **Store it append-only.** Cheap object storage, split by date and source. Nothing is ever edited here.
4. **Count it.** Messages per device per time window, so you can later prove what arrived.

**Why it pays off:** when someone finds a wrong scaling factor six months later, you fix the decoder and replay bronze. Without bronze, a bad decode is permanent.

## Silver: the production line

This is where the work happens. Each station does one job, in a fixed order.

1. **Decode.** Turn payloads into values: JSON fields, Modbus registers, BACnet present values, binary frames.
2. **Normalise.** One unit per quantity (kW, not a mix of W and kW), one time zone (UTC), and both timestamps kept: when it was measured and when it arrived.
3. **Remove duplicates.** Retries mean the same message can arrive twice. Use a key such as device, boot number and sequence number.
4. **Map to meaning.** Link each value to its point, equipment and site. A value with no point is like a part with no work order.
5. **Validate, but flag rather than delete.** A temperature of 900 °C in an office gets a quality flag, not the bin. Someone may need to see it.
6. **Put things in order.** Late and out-of-order readings are slotted into the right place by measurement time, not arrival time.

Anything that fails a station goes to a **quarantine** table with the reason, like a reject bin next to the line. It can be fixed and sent through again.

## Gold: finished goods

Gold is shaped around the people who use it.

1. **Roll up.** Hourly and daily averages, minimums, maximums and totals.
2. **Define the numbers once.** Energy per square metre, uptime, OEE: each written down and calculated in exactly one place.
3. **Shape for each customer.** A dashboard, a monthly report, an AI agent answering questions. Each gets tables built for its questions.

Gold changes whenever the questions change, which is fine, because it can always be rebuilt from silver.

## Case study 1: a packaging line

A gateway reads a packaging machine's PLC and publishes once a second: a state code, a good-parts counter and a reject counter. The plant wants OEE per shift.

- **Bronze:** every message stored as sent.
- **Silver:** state codes mapped to *running*, *stopped* or *changeover* using that machine model's code table. Counters turned into parts per interval. The counters reset at the start of every shift, so a sudden drop to zero is treated as a reset, not as minus five thousand parts.
- **Gold:** availability, performance and quality per shift, multiplied into OEE, with the definitions written down so every plant calculates it the same way.

**What went wrong first:** counter resets producing negative production. Fixed in silver, once, for every machine.

## Case study 2: an office building

A building supervisor provides air handler and room readings, and energy meters are read over Modbus. The owner wants energy per floor and a breakdown for each tenant.

- **Bronze:** readings stored per source, as received.
- **Silver:** units unified (some meters report W, others kW; some rooms in °F). Meter totals turned into consumption per interval. Every meter linked to its floor and tenant.
- **Gold:** kWh per floor per day, night-time base load against daytime use, and monthly totals per tenant.

**What went wrong first:** a replaced meter started counting from zero, which looked like a huge negative reading. Silver now treats a drop in a cumulative meter as a meter change and starts a new series.

## Case study 3: a vehicle fleet

Telematics units send position, ignition and fuel data. Units in poor coverage buffer for hours and then send everything at once.

- **Bronze:** messages stored with both the device time and the arrival time.
- **Silver:** readings ordered by device, boot number and sequence number, duplicates removed, and GPS jitter filtered out while the vehicle stands still. Trips assembled from ignition on to ignition off.
- **Gold:** trips, distance, idle time and fuel use per vehicle per day.

**What went wrong first:** late data arriving after a day's report was built. Gold is now rebuilt for any day that receives late readings.

## Where each layer lives

- **Bronze:** object storage such as Amazon S3 or Azure Data Lake Storage, as raw files or Parquet.
- **Silver:** a time-series table, such as a TimescaleDB hypertable, or a lakehouse table.
- **Gold:** rollups close to the users, such as TimescaleDB continuous aggregates or tables built for a dashboard.

## Three rules that keep the factory running

- **Data only moves forward.** Gold never writes back into silver, and nothing edits bronze.
- **Every layer can be rebuilt from the one before.** If it cannot, the pipeline has hidden state, and one day that state will be wrong.
- **Count in and out at every layer.** If bronze received 10,000 messages and silver holds 9,950, the other 50 must be in quarantine or explained as duplicates.

## Things to remember

- Bronze is your insurance. Keep it boring, cheap and untouched, and you can always start again.
- Most of the real work, and most of the bugs, live in silver. Give each step one job and keep them in order.
- Flag bad data, don't delete it. Someone will want to look at it later, usually when something has gone wrong.
- Write down what each gold number means, once, and calculate it in one place.
- If you can't rebuild a layer from the one below it, fix that before you add anything new.
