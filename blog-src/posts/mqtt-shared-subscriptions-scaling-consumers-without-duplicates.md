---
title: MQTT shared subscriptions: scaling consumers without duplicates
theme: iiot
section: protocols
type: problem
date: 2023-12-05
summary: Run two copies of a service that subscribes to device data and every message gets processed twice. Shared subscriptions split the work instead, with a few things to watch.
tags: MQTT, MQTT 5, shared subscriptions, EMQX, scaling
---
A service that writes device readings to a database subscribes to `site/+/+/telemetry`. It keeps up, until it does not. The obvious fix is to run a second copy. Now both copies receive every message, and every reading is written twice.

MQTT 5 has a built-in answer: **shared subscriptions**. Several clients join one group, and the broker hands each message to just one member of it.

## How it works

Subscribe with a group name in front of the topic:

```
$share/ingest/site/+/+/telemetry
```

Every client that subscribes with the group name `ingest` shares the stream. Add a third copy of the service and the load spreads three ways. Remove one and the others pick up its share.

Most brokers support it, including EMQX, HiveMQ, Mosquitto and AWS IoT Core. Some also accept it from MQTT 3.1.1 clients.

## What to watch

- **Order is no longer guaranteed.** Two readings from one device can go to two different members and be written in either order. Some brokers can send all messages for one topic to the same member, which keeps each device in order. Otherwise, rely on sequence numbers in the messages, not on arrival order.
- **A member that drops can cause redelivery.** QoS 1 messages it had not acknowledged may go to another member. Make the writes safe to repeat, for example with a unique key on device, boot number and sequence.
- **Slow members still get their share.** Depending on the broker's strategy, a struggling member keeps receiving messages. Check which strategies your broker offers, such as round robin or least busy.
- **Retained messages are not sent to shared subscriptions.** A new member does not get the last value on each topic, which is usually what an ingest service wants anyway.

## In short

Shared subscriptions turn one consumer into a pool with a single line of change. Pair them with idempotent writes and sequence numbers, and adding capacity becomes starting another copy.
