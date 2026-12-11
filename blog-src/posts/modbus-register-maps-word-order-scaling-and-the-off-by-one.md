---
title: Modbus register maps: word order, scaling and the off-by-one
theme: iiot
section: protocols
type: problem
date: 2023-04-18
summary: A Modbus meter returns plausible numbers that are wrong. Almost always the cause is one of four things in the register map. Here is how to spot each one.
tags: Modbus, energy meters, register maps, industrial protocols, data quality
---
Modbus is simple: you ask a device for a block of 16-bit registers and it sends them back. The trouble is that the registers are just numbers. What they mean lives in a PDF register map, and every vendor writes theirs a little differently.

When a meter reads 3.2 billion kW, or 23.4 where you expected 234, the protocol is fine. The map was read wrongly. These four cause most of it.

## 1. The off-by-one

Maps write holding registers as `40001`, `40002` and so on. On the wire, the first one is address `0`. Some maps use the 4xxxx style, some give the wire address, and some give a 1-based number without the 4. Read one register you know, such as a serial number or a fixed value, before trusting the rest.

## 2. Holding or input registers

Function code 03 reads holding registers. Function code 04 reads input registers. They are separate tables, so address 0 in one is not address 0 in the other. If the map lists `30001`, you need function code 04.

## 3. Word order for 32-bit values

A 32-bit float or integer spans two registers, and vendors disagree about which comes first. Read the same value both ways and keep the one that makes sense:

```python
import struct

def to_float(hi, lo, swap_words=False):
    if swap_words:
        hi, lo = lo, hi
    return struct.unpack(">f", struct.pack(">HH", hi, lo))[0]

regs = [0x4148, 0x0000]
print(to_float(*regs))                    # 12.5
print(to_float(*regs, swap_words=True))   # nonsense: wrong order
```

Once you know the order for one model, write it in the device profile, not in code comments.

## 4. Scaling and sign

Many devices send integers with an implied factor: `234` meaning 23.4 V, or a separate register that holds the multiplier. Some values are signed, such as power flowing back to the grid, and read as huge positive numbers if treated as unsigned.

## Before trusting a new meter

1. Read a register whose value you already know.
2. Check one 32-bit value both ways.
3. Compare one reading with the meter's own display.
4. Check that values that can go negative do.
