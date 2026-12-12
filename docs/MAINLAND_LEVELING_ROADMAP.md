# Mainland leveling development roadmap

Developer design checkpoint after version 15.598. Implemented content is distinguished from proposals; this document does not allocate future VNUMs or install new rooms.

## Existing progression

| Levels | Content | State |
| --- | --- | --- |
| 1–10 | Academy and village training | Existing |
| 11–35 | Country wildlife, shinobi and mainland bandit camps | Existing |
| 36–65 | Regional temples | Existing |
| 66–90 | Great Naruto Bridge (unfinished) | Implemented |
| 91–120 | Orochimaru's Hideout | Implemented |
| 121–150 | Sound Five Forest | Implemented |
| 151–175 | Hōzuki Castle | Proposal |
| 176–200 | Akatsuki Headquarters | Proposal |
| 201–225 | White Zetsu Underground Network | Proposal |
| 226–250 | Fourth Shinobi War Battlefield | Implemented |

Iron Ascension remains a separate special challenge, not a replacement for conventional leveling. Country-to-mainland travel is open to Genin and higher; rank progression and village diplomacy are unchanged.

## Mainland implementation rules

- Use the existing live Mainland Road Network reservation, 20501–30500, created by Biran. Check all room, mob and object VNUMs for collisions before allocation.
- Preserve existing player saves, builder content, room IDs and road links. Do not replace /data.
- Use natural cardinal-direction layouts, reciprocal connections, unique room descriptions, and persistent spawn points. Keep wandering mobs within their intended territories and bosses stationary.
- Balance ordinary mobs with the existing level-based combat system. Reserve stronger multipliers and rare drops for named encounters.
- Keep hidden content and discovery instructions out of public release notes and the in-game changelog.

## Next design decisions (not implemented)

### 151–175: Hōzuki Castle
Working target: 40 rooms, six ordinary mobs per combat room. Isolated prison fortress with dangerous inmates, guards, escapees and wardens. Proposed mini-bosses Maroi and Mui; proposed area boss Satori. Possible rare reward: a relic associated with the Box of Ultimate Bliss. Grass Country vicinity is a tentative connection. Inspired by the Blood Prison film.

### 176–200: Akatsuki Headquarters
Working target: 35 rooms, six ordinary mobs per combat room. Puppet soldiers, rogue shinobi, Akatsuki agents and clay constructs. Proposed mini-bosses Hidan, Kakuzu, Sasori and Deidara; proposed boss Pain. Possible rewards: character-specific weapons and Akatsuki equipment. Consider expanding the existing Akatsuki landmark without disclosing discovery instructions.

### 201–225: White Zetsu Underground Network
Working target: 45 rooms, ten ordinary mobs per combat room. Root-filled caverns, incubation chambers, underground corridors, White Zetsu, enhanced Zetsu and imitation shinobi. Proposed mini-bosses Black Zetsu and Guruguru; proposed boss Demonic Statue of the Outer Path. Consider expansion of the existing Mountains' Graveyard landmark.

These are design candidates, not approved final layouts or encounter mechanics. Confirm each individually before implementation. No release ZIP is requested for this checkpoint.
