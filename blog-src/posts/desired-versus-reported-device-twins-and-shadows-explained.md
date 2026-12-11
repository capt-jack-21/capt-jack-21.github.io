---
title: Desired versus reported: device twins and shadows explained
theme: iiot
section: devices
type: teardown
date: 2023-06-14
summary: AWS calls it a shadow and Azure calls it a twin, but the idea is the same: one document that holds what you want the device to be and what it says it is. Most bugs come from mixing the two up.
tags: device twin, device shadow, AWS IoT Core, Azure IoT Hub, configuration, MQTT
---
Picture a hotel room thermostat and the front desk. A guest rings down and asks for 22 degrees. The desk writes "22" on a card for that room. Later, someone walks past and notes that the thermostat actually shows 24. Now the desk has two numbers for the same room: what was asked for, and what is really there. Until those two match, there is work to do.

That card is a device twin. AWS IoT calls it a shadow, Azure IoT Hub calls it a twin, and both keep the same two sections.

**Desired is what the cloud wants. Reported is what the device says is true. Never write one in the other's place.**

## What the document looks like

An AWS IoT shadow, trimmed down:

```json
{
  "state": {
    "desired":  { "sampleIntervalSec": 60, "ledMode": "off" },
    "reported": { "sampleIntervalSec": 300, "ledMode": "off", "firmware": "1.4.2" },
    "delta":    { "sampleIntervalSec": 60 }
  },
  "version": 42
}
```

The service works out the **delta** for you: every desired value that doesn't match the reported one. In this example the device still samples every five minutes, and the cloud wants every minute. The device only needs to care about the delta.

Azure's twin has the same shape, with `properties.desired` and `properties.reported`, a `$version` on each, and a separate `tags` section that only the back end sees. Tags are handy for things like which site a device belongs to, because the device can't change them.

## The flow that works

1. **The back end writes desired.** It never writes reported. If your back end ever writes a reported value, you have lost the one place that tells you the truth.
2. **The device hears about the change.** On AWS it subscribes to `$aws/things/<thing>/shadow/update/delta`. On Azure it gets a desired properties update.
3. **The device applies the change**, if it can.
4. **The device reports what it actually did.** Not what it was asked. If it can only sample every 120 seconds, it reports 120, and the delta stays visible for someone to look at.
5. **The delta disappears** once reported catches up.

## The reconnect rule

This is the part people miss. A device that was offline when desired changed will not get that delta message later. MQTT does not hold it for you in a way you should rely on. So every device, every time it connects:

- asks for the whole document (on AWS, publish to `$aws/things/<thing>/shadow/get` and listen on `.../get/accepted`; on Azure, get the twin),
- applies anything in desired that differs from its own state,
- reports its real state.

Treat the delta message as a nudge to do this now, not as the only way changes arrive. A device that does a full sync on every connect never drifts for long.

## Versions stop two writers fighting

Each document carries a version number that goes up on every change. When you write, you can send the version you last read. If someone else wrote in between, the service rejects your update and you read again. Use this whenever two things can change desired, for example a dashboard and an automation rule. Without it, the last writer wins and nobody notices.

## What does not belong in a twin

A twin is for **state that changes rarely and that you want to converge**: settings, firmware version, mode, a few health flags.

- **Not telemetry.** A temperature every ten seconds goes in normal messages to your data pipeline. Writing it to the twin costs more, hits size limits and buries the settings in noise.
- **Not commands.** "Reboot now" is something to do once, not a state to keep. Put it in desired and the device may reboot again on every reconnect. Use a direct method on Azure or a job or plain topic on AWS.
- **Not secrets.** Anyone who can read the twin can read it.

## Clearing a value

To remove a desired key, set it to `null`. Deleting it from your own copy of the JSON and writing the rest does not remove it. This catches people out when they try to "reset" a device's config and nothing changes.

## Things to remember

- Desired belongs to the cloud and reported belongs to the device. Keep it that way and the twin will always tell you the truth.
- Report what the device actually did, not what it was asked to do. A delta that won't go away is useful information.
- Sync the whole document every time the device connects. Don't trust that you will see every delta message.
- Use the version number whenever more than one thing can write desired.
- Keep telemetry, one-off commands and secrets out of the twin. It is for settings and slow-moving state.
