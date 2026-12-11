---
title: From BACnet points to Haystack tags: making a building searchable
theme: iiot
section: protocols
type: teardown
date: 2024-05-21
summary: A building can expose thousands of BACnet points with names only their installer understands. Haystack tags turn them into something software can search. Here is how the mapping works and where it goes wrong.
tags: BACnet, Project Haystack, Niagara, nHaystack, smart buildings, semantic tagging
---
Connect to a building's controllers over BACnet and you get a long list of points. Each one has a type, a number and a name, and the name is whatever the installer typed years ago: `AHU1_ZT3`, `AH-01 Zn Tmp 3`, `L3_RM301_SPACE_TEMP`. Three buildings, three naming styles, often within one building.

A person can usually guess what a name means. Software cannot. Ask *"show me every zone temperature served by air handler 1"* and there is nothing to search on.

**The fix is to describe each point with tags, not to rename it.** Project Haystack is the common way to do that.

## What BACnet gives you

BACnet describes points as objects: analog inputs, analog values, binary outputs and so on. Each object has a present value, an object name, often a description and sometimes units. That tells you a value is a number in degrees. It does not tell you *which* air, in *which* zone, served by *which* equipment.

## What Haystack adds

Haystack describes things with small, standard tags. A zone temperature point might carry:

```
point sensor zone air temp
unit: "°C"
equipRef: @ahu-1
siteRef: @hq
his cur
```

Each tag answers one question:

| Tag | Answers |
|---|---|
| `point` | This is a data point, not equipment or a site |
| `sensor` | It measures something (as opposed to `cmd` or `sp`) |
| `zone air temp` | What it measures, and where |
| `equipRef`, `siteRef` | Which equipment and which site it belongs to |
| `his`, `cur` | It has history, and a live current value |

The equipment and site are records too, tagged `equip ahu` and `site`. The references link them into a tree: site, equipment, points.

Now the question has an answer, as a Haystack filter:

```
point and zone and air and temp and equipRef->ahu
```

That query works the same way in every building that is tagged properly, whatever the installer called the points.

## Where the tags come from

On a Niagara supervisor, the nHaystack module exposes points over the Haystack API and lets you tag them inside Niagara. That keeps the BACnet integration where it already lives and puts the meaning on top.

The tagging itself is the real work. Three approaches, usually mixed:

- **Rules on names.** A rule that turns `ZT` or `Zn Tmp` into `zone air temp`. Fast, and good for the bulk of a site that follows one convention.
- **Templates per equipment type.** Tag one air handler fully, then apply the same pattern to its siblings.
- **A person for the leftovers.** There are always points no rule understands. Someone who knows the building has to look at them.

## Where it goes wrong

- **Half-tagged points.** A point tagged `temp` but not `zone` or `air` drops out of every precise query. Tagging less is worse than it looks.
- **Broken references.** A point whose `equipRef` points to the wrong air handler gives confident, wrong answers. Check references, not just tags.
- **Units that do not match.** One building in °F, the next in °C, and an analytics rule that assumes one of them.
- **Custom tags nobody else knows.** Each one is fine on its own. Fifty of them and the model is no longer standard.

## Check a tagged site with these questions

1. Does every point have a `siteRef` and an `equipRef`?
2. Does every point have a unit?
3. Do the common queries return the count you expect, for example one zone temperature per zone?
4. How many points carry no tags beyond `point`?

A building that passes these four is ready for dashboards, fault rules and analytics that work the same way on the next site.
