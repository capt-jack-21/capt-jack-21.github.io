---
title: MQTT retained messages and last will: make your dashboard tell the truth
theme: iiot
section: protocols
type: problem
date: 2023-09-14
summary: Two MQTT flags decide whether a dashboard shows a real value, an old value or nothing at all. Here is how retained messages and the last will work, where they bite, and the settings I use.
tags: MQTT, MQTT 5, EMQX, Mosquitto, HiveMQ, device status
---
Open a dashboard and look at a pump. It says *online* and *4.2 kW*. Two questions matter more than the numbers: is that value from now, and is the pump really there?

MQTT gives you two tools to answer them. A **retained message** lets the broker remember the last value on a topic, so a new screen does not start empty. A **last will** lets the broker speak for a device that has gone silent. Used well, they make a dashboard honest. Used carelessly, they make it lie with confidence.

**The rule: retain state, never retain commands, and give every retained value a way to expire.**

## What each one does

| Feature | What the broker does | Good for |
|---|---|---|
| Retained message | Keeps the last retained message on each topic and hands it to anyone who subscribes later | Current state: online or offline, setpoints, the latest reading |
| Last will | Publishes a message the device left with it at connect time, if the device drops off without saying goodbye | Marking a device offline when its power or network dies |

The broker keeps one retained message per topic, not a history. Each new one replaces the last.

The will fires when the connection closes without a proper disconnect, or when the device stays silent for about one and a half times its keepalive. A device with a 30 second keepalive is declared gone after roughly 45 seconds.

## The pattern that works

Give each device a status topic, and use both features on it:

1. At connect, the device sets its will to `offline` on `site1/pump-07/status`, with retain on.
2. Once connected, it publishes `online` to the same topic, also retained.
3. If it dies, the broker publishes the will, and the retained value flips to `offline` for everyone, including screens that open later.
4. If it shuts down on purpose, it publishes `offline` itself before disconnecting, because a clean disconnect throws the will away.

## Where it bites

**A dead device keeps its last reading forever.** The retained `4.2 kW` stays on the broker long after the pump is removed. Anyone who subscribes sees a confident, stale number. To clear a retained message, publish an empty payload with retain on. In MQTT 5, a better fix is a message expiry on the reading, so the broker drops it by itself when it gets too old.

**A retained command replays itself.** Publish *open valve 3* with retain on, and the controller gets it again every time it reconnects. Picture a reboot at 2 a.m. that opens a valve nobody asked for. Commands are events, not state. Never retain them.

**A short network blip looks like an outage.** The will fires on every drop, so a flaky cellular link makes the status flap between online and offline. MQTT 5 has a will delay: if the device comes back within that window, the will is never sent. One catch: the broker sends the will when the delay ends *or* the session ends, whichever comes first. With a session expiry of zero, the delay does nothing. Set the session expiry at least as long as the will delay.

**A wildcard subscription floods you on reconnect.** Subscribing to `site1/#` delivers every retained message under it, all at once. With a persistent session, that burst happens again on every reconnect. MQTT 5 lets a subscriber ask for retained messages only on its first subscribe (retain handling 1), or never (retain handling 2).

**The will cannot say when it happened.** It is written at connect time, so any timestamp inside it is the connect time. Consumers should use the arrival time of the will, not a time inside it.

**Retained messages may not survive a broker restart.** Check how your broker stores them. Mosquitto, for example, only keeps them across a restart when persistence is turned on. EMQX and HiveMQ have their own storage settings for retained messages.

## The settings in code

A Node.js device using the `mqtt` package with MQTT 5:

```js
import mqtt from "mqtt";

const id = "pump-07";
const status = `site1/${id}/status`;

const client = mqtt.connect("mqtts://broker.example.com", {
  clientId: id,
  protocolVersion: 5,
  keepalive: 30,                                 // declared gone after about 45 s of silence
  clean: false,
  properties: { sessionExpiryInterval: 120 },    // must be at least the will delay
  will: {
    topic: status,
    payload: JSON.stringify({ state: "offline", reason: "lost" }),
    qos: 1,
    retain: true,
    properties: { willDelayInterval: 20 },       // ride out short blips
  },
});

client.on("connect", () => {
  client.publish(status, JSON.stringify({ state: "online", ts: Date.now() }), { qos: 1, retain: true });
});

export function report(kw) {
  client.publish(`site1/${id}/power`, JSON.stringify({ kw, ts: Date.now() }), {
    qos: 1,
    retain: true,
    properties: { messageExpiryInterval: 300 },  // a 5 minute old reading is not "now"
  });
}

export async function shutdown() {
  // a clean disconnect does not fire the will, so say goodbye ourselves
  await client.publishAsync(status, JSON.stringify({ state: "offline", reason: "shutdown" }), { qos: 1, retain: true });
  await client.endAsync();
}
```

Two habits make the consumer side honest too. Put a timestamp in every reading, so a screen can grey out a value that is older than it should be. And keep commands on their own topics, with retain off.

## Trade-offs

- **Expiry needs MQTT 5** on both the device and the broker. On MQTT 3.1.1 you have to clear stale values yourself, or let consumers judge age from the timestamp.
- **A longer will delay means a slower alarm.** Twenty seconds hides blips but also delays the real outage by twenty seconds. Pick it per device type: a vehicle on cellular needs more slack than a meter on Ethernet.
- **Retained state is a convenience, not a database.** The broker holds the latest value. History belongs in your time-series store.

## When a dashboard looks wrong, check this first

1. Is the value retained, and how old is its timestamp?
2. Did the device publish `offline` before a planned shutdown?
3. Is the will delay longer than the session expiry allows?
4. Is anything on a command topic retained?

Most "the dashboard is lying" problems with MQTT come down to one of these four.
