---
title: Lab notes: debouncing a valve controller input
theme: robotics
section: control
type: lab
date: 2026-11-05
summary: A limit switch on an irrigation valve can report open, closed, open, closed within a few milliseconds of one movement. The fix is part hardware, part a few lines of firmware, plus a check that the valve really moved.
tags: firmware, debouncing, digital inputs, valves, irrigation, embedded
---
An irrigation valve controller drives a valve and reads its limit switch to confirm the valve opened. Read that switch naively and one opening can show up as a dozen state changes. The valve moved once. The switch contact bounced.

## Why inputs bounce

A mechanical contact does not close cleanly. It touches, springs apart and touches again for a few milliseconds. A microcontroller reads fast enough to see every one of those as a real change. Long cable runs out to a field add electrical noise on top.

## The hardware half

- **An RC filter and a Schmitt trigger input** smooth the edges and stop a slowly changing voltage from being read as both states.
- **An optocoupler** on field inputs keeps a long cable's surges away from the microcontroller.

This removes most of the noise. It does not remove the bounce.

## The firmware half

Sample the input on a timer, every 5 ms, and only accept a new state once it has held for several samples in a row:

```c
typedef struct { bool stable; uint8_t count; } debounce_t;

/* call every 5 ms; returns the debounced state */
bool debounce(debounce_t *d, bool raw, uint8_t needed)
{
    if (raw == d->stable) { d->count = 0; return d->stable; }
    if (++d->count >= needed) { d->stable = raw; d->count = 0; }
    return d->stable;
}
```

With `needed` set to 6, a change has to hold for 30 ms. One opening, one state change.

## The check that matters more

A clean input still does not prove the valve moved. After commanding *open*, the firmware should wait for the debounced switch to confirm it within a set time. If it does not, the controller should raise a fault instead of carrying on as if water were flowing.

Debouncing makes the signal honest. The confirm timeout makes the controller honest.
