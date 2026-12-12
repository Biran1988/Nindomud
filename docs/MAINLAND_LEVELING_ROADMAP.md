# Mainland leveling development roadmap

Developer design checkpoint after version 15.604. Implemented content is distinguished from proposals; this document does not allocate future VNUMs or install new rooms.

## Existing progression

| Levels | Content | State |
| --- | --- | --- |
| 1–10 | Academy and village training | Existing |
| 11–35 | Country wildlife, shinobi and mainland bandit camps | Existing |
| 36–65 | Regional temples | Existing |
| 66–90 | Great Naruto Bridge (unfinished) | Implemented |
| 91–120 | Orochimaru's Hideout | Implemented |
| 121–150 | Sound Five Forest | Implemented |
| 151–175 | Warring States Memorial Crypt | Implemented |
| 176–200 | Tengu Island | Implemented |
| 201–225 | Turtle Island | Implemented |
| 226–250 | Fourth Shinobi War Battlefield | Implemented |

Iron Ascension remains a separate special challenge, not a replacement for conventional leveling. Country-to-mainland travel is open to Genin and higher; rank progression and village diplomacy are unchanged.

## Mainland implementation rules

- Use the existing live Mainland Road Network reservation, 20501–30500, created by Biran. Check all room, mob and object VNUMs for collisions before allocation.
- Preserve existing player saves, builder content, room IDs and road links. Do not replace /data.
- Assign every room a unique physical coordinate; require compass exits to match the coordinate delta. Avoid impossible return paths and overlapping rooms. Adjacent coordinates need not have exits. Use reciprocal connections, unique room descriptions, and persistent spawn points. Keep wandering mobs within their intended territories and bosses stationary.
- Balance ordinary mobs with the existing level-based combat system. Reserve stronger multipliers and rare drops for named encounters.
- Keep hidden content and discovery instructions out of public release notes and the in-game changelog.

## Completion

All standard level brackets have dedicated content. Tengu Island and Turtle Island are ocean-only, all combat NPCs aggressive, with safe harbors. Tengu Island uses unique three-dimensional coordinates and a fixed harbor. HELP LEVEL gives only broad geographic descriptions. Future revisions can refine population, balance, rewards and layouts without replacing player data.

## Release verification

Version 15.603: verified the standard GitHub Actions ZIP contains the executable server, each leveling installer, HELP LEVEL and SETMISSIONS, and no /data entries. The unit regression suite passed 1,715 tests; the separate legacy smoke suite still fails at its helpfile-authoring assertion. The 15.604 changelog consolidates the entire leveling expansion without publishing hidden access details.
