"""Current mechanics and navigation for all stock help topics.

Run after help_audit.populate. Existing staff-authored runtime pages are
not touched here; help_system.seed_default_help owns that migration.
"""
import re

REVISION = "15.544"

MEDICAL = ("Restorative medicine and cooked meat cannot be started during combat. "
           "A second restorative medicine cannot be stacked while treatment is active. "
           "Cure-only antidotes may be used in combat. See HELP RECOVERY.")

PAGES = {
    "anchor": "Syntax: anchor\n\nWhile aboard your boat, stop its engines and hold position. Your course is cleared and position is saved. Use COURSE to resume sailing.",
    "board": "Syntax: board boat\n\nOwn a boat and return to the registered harbor where it is berthed. Boarding moves you to its helm cabin. Buy a boat at a harbor using BUY BOAT. Use BOAT for status, COURSE to sail and DISEMBARK at a dock.",
    "leaveboat": "Syntax: leaveboat | disembark\n\nLeave your own boat at its current registered dock. You cannot step directly into the open ocean. Use DOCK to berth first.",
    "where": "Syntax: where\n\nShows the current room name and its registered area, if any. Use MAP for visible neighboring rooms and SURVEY to locate nearby gathering opportunities.",
    "map": "Syntax: map\n\nShows your current room and visible adjacent rooms by direction. Hidden exits and disabled rooms are omitted. A visible exit can still be locked or restricted by village access. Use WHERE for the area and SURVEY for resources.",
    "survey": "Syntax: survey\n\nLists available mining, fishing, lumberjacking and farming terrain and living country wildlife in your current room and visible adjacent rooms. SURVEY does not gather anything; equip the appropriate tool and travel there first.",
    "criminal": "Syntax: criminal | criminal pardon <online player> <village> (administrator only)\n\nShows recorded crime by village. Defeating designated village guards/garrisons can add 50 points; unlawful qualifying PvP defeats add 100. Crimes also reduce that village's loyalty. Suspect at 25, Hostile at 100, Wanted at 250 and Enemy of the Village at 500. A wanted visitor may be denied entry even to an allied village. A staff pardon clears crime in that village, not lost loyalty.",
    "diplomacy": "Syntax: diplomacy | diplomacy propose|accept|decline|neutral|hostile <village>\nStaff: diplomacy set <village> <village> <allied|neutral|hostile>\n\nVillage relations are mutual and persistent. Only appointed Kage negotiate; an alliance requires the other Kage to accept. Neutrality or hostility can end an alliance unilaterally. Home and allied shinobi can enter village areas, subject to criminal restrictions for visitors. Allied ordinary NPC purchases receive a 5% discount after the daily market adjustment. Village diplomacy does not itself grant unrestricted PvP. Admins can override relations.",
    "market": "Syntax: market | list\n\nOrdinary NPC stock prices vary independently by village and UTC day. About 10% of stock is 10-20% cheaper and 10% is 10-20% more expensive; other prices stay at the base. LIST shows actual prices. The market rotates at the next UTC midnight and remains stable through reboots. Allied-village discounts and home loyalty discounts are applied separately; NPC resale payouts are unchanged.",
    "reputation": "Syntax: reputation | score\n\nComplete village missions to earn +5 loyalty each. Home-village loyalty improves mission XP/Ryo rewards and ordinary home NPC prices: Recognized 25 (+5% / 2% discount), Trusted 100 (+10% / 5%), Honored 250 (+15% / 10%), Village Hero 500 (+20% / 15%). Neutral or distrusted shinobi receive no benefit. Criminal reputation is separate; see HELP CRIMINAL.",
    "roleplay": "Syntax: rp on|off | rp say <speech> | rp emote <action> | rp profile | rp\n\nRoleplay is opt-in. Use DESCRIPTION and BIOGRAPHY to edit your own profile. Genuine in-character speech or emotes with another opted-in account present can earn cosmetic points; repeated messages, spam, short messages and cooldown attempts do not. Up to 10 points per UTC day, at least five minutes apart. Titles at 25, 100 and 250 points. No combat, XP or economic advantage.",
    "use": "Syntax: use <item> | eat <medicine>\n\nUses one medical item. Recovery is delivered over the configured treatment duration; valid cures take effect immediately. " + MEDICAL,
    "mine": "Syntax: mine (hold a pickaxe in mountain terrain)\n\nCopper is the starter pickaxe. Ironbound Oak (Mining 15+) can find steel when Mining reaches 20; Steel Ironwood (35+) can find chakra steel at Mining 50; Chakra Steel Heartwood (75+) strongly favors high-tier ore. SMELT converts ore into ingots. Gem mining is currently suspended at every pickaxe tier. Existing gems remain in inventories. See HELP CRAFT and HELP JOB MINING.",
    "inlay": "Syntax: inlay <tool> with <cut diamond>\n\nDescription: New weapon and armor gem inlays are suspended. A carried gathering/crafting tool can still receive one Cut Diamond, requiring Gemcutter 80 and a suitable held chisel. A Diamond changes only that individual tool, doubling remaining and maximum uses. Existing legacy inlays are retained; a second Diamond cannot stack. Use EXAMINE to inspect the result.\n\nDate: 2026-11-28",
    "gemcut": "Syntax: gemcut <raw gem>\n\nHold an eligible chisel and meet the recipe's Gemcutter job level. Raw gemstones from old inventories can still be cut; mining currently drops no new gems. New weapon and armor inlays are disabled. Diamond tool inlays remain available. Cutting consumes normal stamina, time and tool uses.",
    "mobscale": "Syntax: mobscale | mobscale preview <level> | mobscale <rank or level range> <hp|damage|hitroll> <percent> | mobscale all <hp|damage|hitroll> <percent>\n\nAdministrator/Implementor only. HP 1-400%; damage and hitroll 25-400%. 100% means the melee-first baseline, not the old fivefold HP curve. Each rank bracket stores independent settings. Hitroll affects offense, not defensive AC. Changes apply to newly spawned ordinary mobs; active fights, custom bosses and AutoBalance-exempt mobs are not rewritten. MSET <vnum> AUTOBALANCE OFF exempts a prototype. Settings persist in data/mob_balance.json. PREVIEW displays HP, damage, hitroll and AC before you change a range.",
    "summon": "Syntax: summon sign <family> | summon list | summon <family> [1-5] | summon toad stomach <enemy> | summon dismiss\n\nSign one permanent contract beside its living elder from level 20. Six families each have five selectable tiers; without a number the highest available tier is called. A summon costs 40 Chakra. Summoning and dismissal work during combat, subject to action restrictions. One summon at a time; calls, dismissal and defeat trigger a shared persistent 60-second replacement cooldown. Living summons have HP, can be attacked by hostile monsters and eligible PvP opponents, and return to their realm on defeat without XP, Ryo, corpse, loot or respawn. Friendly, protected and safe-room summons cannot be attacked by players. ORDER SUMMON STATUS checks HP; orders apply to your own summon. Toad Stomach is a separate level-250 room barrier, not an attackable animal.",
    "summon elder": "Syntax: mset <vnum> flags SummonElder | mset <vnum> summonfamily <toad|snake|slug|ninken|monkey|salamander>\n\nBuilder: configure both flag and family, then place the living elder at the intended location. Signing and Sage training require the appropriate elder in the same room. Elders cannot be attacked. Use MSTAT to inspect family and SPAWNPOINT to configure persistent spawns.",
    "barrier": "Syntax: perform barrier\n\nUniversal level 35 defensive technique. Practice before use. Reduces incoming damage by 25% while you remain in the room, with no countdown or upkeep. Any room change removes it. Reinforced Barrier (level 70) reduces 35%; Fortress Barrier (150) reduces 45%. Room-bound tiers replace weaker barriers; personal Sanctuary and Elemental Shield may coexist but only the strongest damage reduction applies.",
    "reinforced barrier": "Syntax: perform reinforced barrier\n\nUniversal level 70 defensive technique. Reduces incoming damage by 35% with no countdown or upkeep. Remains until you leave the room or it is replaced/removed. Replaces a weaker barrier but cannot replace a stronger one. Does not stack damage reduction with Sanctuary, Elemental Shield or Fortress Barrier.",
    "fortress barrier": "Syntax: perform fortress barrier\n\nUniversal level 150 defensive technique. Reduces incoming damage by 45% with no countdown or upkeep. Leaving the room removes it. Replaces weaker room barriers; personal Sanctuary can still provide the stronger 50% reduction. Reductions never add or multiply.",
    "craft": "Syntax: makearmor [slot] <name> | makesword <name> | makekunai <name> | makeshuriken <name> | makeblunt <name> | makepolearm <name> | makeexotic <name>\nAlso: craft weapon <type> <name> | craft armor <slot> <name> | craft tool <rod|axe|pickaxe|hoe|pot|chisel> | craft backpack | craft pill <antidote|medicine> <level>\n\nEach equipment family is a separately learned and practiced skill. Legacy CRAFT paths enforce the same skill gates. Weapons use two matching Iron, Steel or Chakra Steel ingots. Armor uses two matching pieces of Satin, Canvas, Leather or Kevlar instead. The first eligible complete stack in inventory order wins. No material prompt; no wood required for weapons or armor. Non-Bukijutsu may craft Iron weapons and Satin armor only. Armor defaults to body with MAKEARMOR; choose aura, ca or chakra aura for a chakra aura slot. Identical custom names are allowed; VNUM identity remains separate. Use 2.<keyword> to select another copy. Job tools retain wood/ingot recipes. Backpacks use two matching pieces of fabric; see HELP TAILORING. No new weapon/armor gem inlays. A Cut Diamond on a tool doubles remaining and maximum uses; see HELP FORGING and HELP INLAY.",
    "jobs": "Syntax: jobs\n\nDisplays separate profession levels and XP. Fishing, Mining, Lumberjack, Cooking, Farming and Gemcutter have their own activity and tool gates. Profession XP does not replace ninja XP. Gem mining is suspended; existing raw gems may still be cut. Dedicated MAKE skills use ninja-level gates and practice; see HELP FORGING. Use HELP JOB <profession> for its current progression details.",
    "recovery": "Syntax: rest | sleep | stand | charge [stamina amount] | charge stop | heal [Chakra amount] | heal stop | use <medicine>\n\nNatural Health recovery is doubled in all positions and healing rooms; Chakra and Stamina regeneration and the tick interval are unchanged. Rest and sleep improve natural recovery; wake or stand before traveling. Players through level 10 pay no walking or job Stamina costs, nor jutsu Chakra or Stamina costs, and Chakra Charge restores Chakra without spending Stamina. Normal costs start at level 11. Natural Chakra and Stamina regeneration remains active at every level. Ninjutsu and Genjutsu learn self-healing at level 35: 2 Chakra per 1 HP, five pulses four seconds apart. Healing is out-of-combat only and stops if interrupted by movement, damage or incapacitation. " + MEDICAL,
    "area attacks": "Syntax: jutsu all | jutsu shorts | perform <technique> [enemy]\n\nEvery class has two non-elemental area arts, unlocked at levels 35 and 125. The primary target takes ordinary technique damage; eligible other mobs receive 65% splash damage. Friendly/protected summons, teachers, merchants and protected NPCs are excluded. Direct player PvP remains single-target and follows normal authorization. Individual resource costs and cooldowns apply.",
    "melee combat": "Syntax: attack <enemy> | consider <enemy> | flee\n\nOrdinary PvE is balanced around basic melee with suitable level, trained attributes, weapon and armor. Active jutsu provide tactical advantages but are not required for standard mobs. Combat continues automatically each round. Second Attack (25) and Third Attack (75) are shared passive skills; Bukijutsu can learn further attacks from scrolls. Recover between difficult fights. Custom bosses and player combat use different rules.",
    "combat scaling": "Syntax: mobscale preview <level> (administrator) | consider <enemy>\n\nOrdinary mobs use a melee-first baseline. Technique damage uses a caster-level/tier budget with diminishing returns; companions, traps and ordinary NPC jutsu have additional balancing rules. Increasing staff HP settings makes fights longer, not more rewarding to damage-based abilities. Custom bosses and PvP are exempt from ordinary PvE direct-damage budgets. See HELP MOBSCALE.",
    "jutsu cooldowns": "Syntax: jutsu shorts | perform <technique> [target]\n\nActive techniques execute in sequence. Enter any number of techniques while casting; they wait in the order entered without replacing earlier commands. Hand signs begin only when that technique starts. Handsigns and individual technique mastery shorten preparation. Techniques without hand signs have a brief preparation interval. Queued techniques wait until ready. Interrupted casts do not erase the remaining queue; temporary control pauses it until you can act. Passive skills, designated utilities, maintenance and toggle actions are exempt. Full names, PERFORM and direct shortcuts share the same cast path.",
    "loot bonuses": "Syntax: loot [corpse] | examine <item>\n\nOrdinary dropped weapons and armor have a 15% chance of a single independently rolled, persistent bonus. Weapons may gain Keen (Hitroll) or Forceful (Damroll); armor may gain Guardian (protection). The value scales with item level, up to +10. Crafted gear is excluded from this drop roll. EXAMINE shows the actual bonus. Loot bonuses are distinct from item enchantments and rarity.",
    "forging": "Syntax: makearmor [slot] <name> | makesword <name> | makekunai <name> | makeshuriken <name> | makeblunt <name> | makepolearm <name> | makeexotic <name>\n\nPractice the specific forging skill with a teacher. Bukijutsu learns the seven skills five levels apart from 25 to 55; other classes unlock them 75 levels later and may use Iron for weapons or Satin for armor. The first eligible stack with two matching ingredients is selected in displayed inventory order. Weapons use ingots; armor uses fabric. Material strength sets weapon Hitroll/Damroll or armor protection. Custom names can repeat without merging VNUM identity. Old CRAFT syntax follows the same checks. No new gemstone inlays on weapons or armor.",
    "summon combat": "Syntax: summon list | summon <family> [1-5] | order summon status | summon dismiss\n\nLiving partners can take damage and die. Ordinary NPC retaliation may be redirected to a nearby summon instead of the owner (30% chance). Opposing players must satisfy normal PvP authorization to attack a summon; friendly summons are protected. Defeat produces no loot, corpse, XP or Ryo. Immediate replacement is not always available. A Toad Stomach is a fixed barrier and is not a living target.",
    "village relations": "Syntax: diplomacy | reputation | criminal | market\n\nDiplomacy determines mutual relations and visiting rights. Personal loyalty gives home mission rewards and shop discounts. Criminal records can block entry and reduce loyalty. Daily market prices are independent by village and ordinary NPC item; allied visitors receive a separate discount. See each command for the exact rules.",
    "building help": "Syntax: help immortal commands\n\nBuilder reference: use RSET, MSET and OSET with no valid field to view field choices. FLAGS lists valid flag names and current flags. RSTAT, MSTAT and OSTAT inspect before editing. MLIST, OLIST and RLIST locate prototypes; SPAWNPOINT creates persistent spawns. Use MOBSCALE and ITEMSCALE only with appropriate permissions. Test exits and prototype flags before opening an area. SAVE WORLD persists edits. Runtime data is not overwritten by a release ZIP.",
    "scroll catalog": "Syntax: read <scroll> | jutsu all | olist all 31501 32000 (staff)\n\nTeaching scrolls occupy the reserved builder catalog from VNUM 31501. Existing assigned VNUMs remain stable. A scroll prototype does not imply it is stocked or that every player can learn it. READ checks level, class, nature, bloodline and other restrictions. Second and Third Attack are automatic shared skills; retired scrolls do not teach them. Fourth and Fifth Attack remain Bukijutsu scroll skills. No cross-class unlock for the new class-exclusive healing and area arts.",
    "getting started": "Syntax: look | where | map | score | skills | prac | train | consider <enemy>\n\nStart as a Student. Explore safe village rooms, use LOOK to inspect exits, learn basic skills from teachers, and train attributes with trainers. Fights run automatically after ATTACK. Rest between encounters. Level 10 is the Student cap; pass the Genin exam to advance. Read HELP PROMOTION for the complete progression and HELP MELEE COMBAT for equipment and combat basics.",
    "help topics": "Syntax: help <topic> | help\n\nBrowse HELP GETTING STARTED, HELP CLASSES, HELP EXPERIENCE, HELP MELEE COMBAT, HELP JUTSU COOLDOWNS, HELP AREA ATTACKS, HELP RECOVERY, HELP SUMMON COMBAT, HELP FORGING, HELP LOOT BONUSES, HELP VILLAGE RELATIONS and HELP JOBS. HELP <technique> or its known shortcut opens the technique's individual page. Staff-only references are access-gated.",
}

RELATED = {
    "prompt": ("score", "config", "colors"),
    "colors": ("prompt", "config", "colorscheme"),
    "exam": ("submit", "leave", "promotion", "recovery",),
    "submit": ("exam", "leave", "promotion",),
    "leave": ("exam", "submit",),
    "promotion": ("exam", "rank genin", "rank chunin",),
    "rank genin": ("exam", "promotion", "experience",),
    "rank chunin": ("exam", "promotion", "experience",),
    "help": ("help topics", "getting started", "commands"),
    "commands": ("help topics", "getting started"),
    "combat": ("melee combat", "combat scaling", "jutsu cooldowns", "recovery"),
    "attack": ("melee combat", "consider", "flee"),
    "tailoring": ("craft", "crafting quality", "backpack"),
    "farm": ("plant", "harvest", "crops"),
    "plant": ("farm", "crops", "harvest"),
    "harvest": ("farm", "crops", "jobs"),
    "crops": ("plant", "harvest", "jobs"),
    "repair": ("durability", "materials", "craft"),
    "durability": ("repair", "examine", "equipment"),
    "craft": ("tailoring", "forging", "crafting quality", "crafting recipes", "materials", "inlay"),
    "crafting quality": ("forging", "crafting recipes", "examine"),
    "crafting recipes": ("crafting quality", "forging", "materials"),
    "jobs": ("job mining", "job fishing", "forging"),
    "summon": ("summon combat", "order", "sage"),
    "diplomacy": ("village relations", "criminal", "market"),
    "roleplay": ("description", "biography"),
    "flags": ("rset", "mset", "oset"),
    "mobscale": ("combat scaling", "mset", "mstat"),
    "use": ("recovery", "medicinal pill", "antidote pill"),
}

# Profession-specific player reference, kept with the generated help catalog.
JOB_GUIDES = {
    "fishing": "Syntax: fish\n\nHold a fishing rod in an ocean, river, lake or swamp biome.\n\nMinimum Fishing level | Fish | Minimum rod | Base XP\n  1 | Minnow      | Kindling              | 5\n  1 | Sardine     | Kindling              | 8\n 15 | Trout       | Kindling              | 20\n 25 | Bass        | Ironbound Oak         | 35\n 40 | Salmon      | Ironbound Oak         | 60\n 55 | Swordfish   | Steel Ironwood        | 100\n 75 | Koi         | Steel Ironwood        | 200\n 90 | Leviathan   | Chakra Steel Heartwood| 500\n\nRod              | Level to use | Catch range\nKindling              |  1 | Minnow through Trout\nIronbound Oak         | 15 | Minnow through Salmon\nSteel Ironwood        | 40 | Minnow through Koi\nChakra Steel Heartwood| 75 | Koi and Leviathan ONLY\n\nBoth your Fishing level and rod must qualify. The final rod never\ncatches lower-tier fish and favors Leviathan once level 90 is reached.\nCatches are random; an attempt can fail. Raw fish can be cooked.\n\nSee HELP FISH, HELP JOB COOKING and HELP FORGING.",
    "mining": "Syntax: mine | smelt <ore>\n\nHold a pickaxe in a mountain biome to mine.\n\nMinimum Mining level | Ore | Minimum pickaxe | Base XP\n  1 | Iron Ore         | Copper        | 15\n 20 | Steel Ore        | Ironbound Oak | 40\n 50 | Chakra Steel Ore | Steel Ironwood| 100\n\nPickaxe               | Level to use | Ore access\nCopper                |  1 | Iron\nIronbound Oak         | 15 | Iron, Steel\nSteel Ironwood        | 35 | All three ores\nChakra Steel Heartwood| 75 | All three; favors Chakra Steel\n\nBoth the ore unlock and pickaxe level must be met. Finds are random;\nmining may fail. Gem drops are currently disabled at every tier.\n\nSMELT converts ore to its corresponding ingot at Mining 1, 20 or 50,\nrespectively. No pickaxe, furnace room or carried fuel is required for\nsmelting. Carry the ore.\n\nSee HELP MINE, HELP SMELT, HELP JOB GEMCUTTER and HELP FORGING.",
    "lumberjack": "Syntax: chop\n\nHold an axe in a forest biome.\n\nMinimum Lumberjack level | Wood | Minimum axe | Base XP\n  1 | Kindling          | Copper                | 5\n  1 | Birch Branch      | Copper                | 8\n 15 | Sturdy Oak Log    | Copper                | 25\n 35 | Ironwood Log      | Ironbound Oak         | 60\n 60 | Elder Oak Log     | Steel Ironwood        | 150\n 85 | Ancient Heartwood | Steel Ironwood        | 400\n 95 | Yew Log           | Chakra Steel Heartwood| 500\n\nAxe                   | Level to use | Wood access\nCopper                |  1 | Kindling through Sturdy Oak\nIronbound Oak         | 15 | Kindling through Ironwood\nSteel Ironwood        | 35 | Kindling through Ancient Heartwood\nChakra Steel Heartwood| 75 | Elder Oak, Ancient Heartwood, Yew ONLY\n\nBoth job level and axe tier must qualify. Steel axes greatly reduce\nstarter wood drops. The final axe excludes Kindling, Birch, Sturdy Oak\nand Ironwood, and favors Ancient Heartwood and Yew when unlocked.\nChopping is random and can fail.\n\nSee HELP CHOP and HELP FORGING.",
    "farming": "Syntax: plant <crop> | farm <crop> | harvest <crop|number|all>\n        crops | crops list\n\nHold an eligible hoe in a plains biome and carry the matching seed.\nSeeds are sold in village general stores. One seed and one hoe use\nare consumed per successful planting. Grow up to 10 personal plots.\nGrowth continues during logout and reboot; harvest in the original\nroom once mature. Harvest requires no hoe or additional seed.\nFarming XP is awarded on harvest, not planting.\n\nMinimum Farming level | Crop (seed) | Growth | Base XP\n  1 | Carrot          |  1 min | 5\n  1 | Potato          |  1 min | 5\n 10 | Tomato          |  2 min | 15\n 10 | Onion           |  2 min | 15\n 15 | Cotton          |  3 min | 25\n 20 | Medicinal Herbs |  4 min | 35\n 25 | Flax            |  5 min | 40\n 30 | Pumpkin         |  6 min | 40\n 30 | Watermelon      |  6 min | 40\n 40 | Mulberry        |  8 min | 65\n 55 | Corn            | 12 min | 100\n 80 | Pepper          | 20 min | 300\n\nHoe                    | Minimum Farming level to use\nCopper                 | 1\nIronbound Oak          | 15\nSteel Ironwood         | 35\nChakra Steel Heartwood | 75\n\nA Copper Hoe can plant every crop once its Farming level is reached.\nHigher-tier hoes are optional. Each crop needs its own seed; cotton\nand flax yield bundles, and mulberry yields leaves. Medicinal herbs\nare not food. Seedless farming is disabled.\n\nSee HELP FARM, HELP CROPS, HELP HARVEST and HELP JOB COOKING.",
    "cooking": "Syntax: cook <fish, meat or crop>\n\nHold a cooking pot or stand in your own apartment kitchen.\nCarry the raw ingredient. No carried fuel is required anywhere.\nALL listed ingredients can be cooked at Cooking level 1: the level\ngates below apply to the pot, not to the food. Cooking can burn food;\nhigher job levels and better pots reduce the chance. A burned meal\nconsumes the ingredient and a held pot use.\n\nPot                    | Minimum Cooking level to use\nCopper                 | 1\nIronbound Oak          | 15\nSteel Ironwood         | 35\nChakra Steel Heartwood | 75\nOwn apartment kitchen  | 1 (no pot needed)\n\nRaw ingredient   | Cooked result       | Base Cooking XP\nMinnow           | Cooked Minnow       | 10\nSardine          | Cooked Sardine      | 12\nTrout            | Cooked Trout        | 25\nBass             | Cooked Bass         | 35\nSalmon           | Cooked Salmon       | 60\nSwordfish        | Cooked Swordfish    | 100\nKoi              | Cooked Golden Koi   | 200\nLeviathan        | Leviathan Fillet    | 500\nCarrot           | Cooked Carrot       | 10\nPotato           | Cooked Potato       | 10\nTomato           | Cooked Tomato       | 18\nOnion            | Cooked Onion        | 18\nPumpkin          | Cooked Pumpkin      | 45\nWatermelon       | Cooked Watermelon   | 45\nCorn             | Cooked Corn         | 100\nPepper           | Cooked Pepper       | 250\nRaw Chicken      | Cooked Chicken      | 12\nRaw Lamb         | Cooked Lamb         | 18\nRaw Beef         | Cooked Beef         | 22\n\nFish come from Fishing, crops from Farming, and meat from country\nlivestock. Medicinal herbs and textile crops cannot be cooked.\nSee HELP JOB FISHING and HELP JOB FARMING for ingredient unlocks.",
    "gemcutter": "Syntax: gemcut <raw gem>\n\nHold a chisel and carry a raw gem. Mining no longer drops gems, so\nthese recipes apply only to existing gemstones. The recipe's level\nand the chisel's level must both be met. A Copper Chisel can cut all\nrecipes once the required Gemcutter level has been reached.\n\nMinimum Gemcutter level | Raw gem -> Cut gem | Base XP\n  1 | Rough Quartz / Quartz -> Cut Quartz | 15\n 10 | Jade -> Cut Jade                    | 25\n 20 | Amber -> Cut Amber                  | 40\n 30 | Garnet -> Cut Garnet                | 55\n 60 | Amethyst -> Cut Amethyst            | 110\n 60 | Topaz -> Cut Topaz                  | 110\n 60 | Sapphire -> Cut Sapphire            | 110\n 60 | Emerald -> Cut Emerald              | 110\n 60 | Ruby -> Cut Ruby                    | 110\n 80 | Diamond -> Cut Diamond              | 300\n\nLegacy Raw Sapphire, Raw Ruby and Raw Diamond use the same levels.\n\nChisel                 | Minimum Gemcutter level to use\nCopper                 | 1\nIronbound Oak          | 15\nSteel Ironwood         | 35\nChakra Steel Heartwood | 75\n\nNew weapon and armor gem inlays are suspended. Cut Diamond tool\ninlays remain available. See HELP GEMCUT and HELP INLAY."
}
JOB_TOOL_NOTE = "\n\nJob actions normally cost 1-2 Stamina; ninja levels 1-10 are exempt.\nHeld tools wear with use. At zero durability they return to inventory\nand can be repaired. See HELP HOLD and HELP REPAIR."


def footer(topics):
    return "\n\nRelated help: " + " | ".join("HELP " + topic.upper() for topic in topics) + "."

def refresh(entries, commands):
    import data_jutsu, data_crafting, data_summons, data_weapons, data_shops
    import status_effects, jobs, biomes, kage, mob_balance, gemcutter
    import fishing, mining, lumberjack, farming, jutsu_global_cooldown
    import help_annotations

    pages = {p["primary_keyword"]: p for p in entries}
    def put(key, body, title=None, staff=False):
        if key in pages:
            pages[key]["body"] = body
        else:
            entry = {"primary_keyword": key, "keywords": [key],
                     "title": title or key.title(), "body": body,
                     "created_by": "System", "updated_by": "System", "updated_at": 0.0}
            if staff:
                entry["staff_only"] = True
            pages[key] = entry
            entries.append(entry)
        return pages[key]

    for key, body in PAGES.items():
        put(key, body, staff=key in {"building help"})
    put("crafting quality", "Syntax: craft recipes | craft quality\n\nEquipment workmanship is rolled on successful completion using the proficiency of the specific MAKE skill, not ninja level or another crafting skill. Ordinary: 100% stats/durability. Superior: 105% stats, 110% durability. Exceptional: 110% stats, 120% durability. Masterwork: 120% stats, 135% durability. Values round to the nearest integer. At 0-24% proficiency all crafts are ordinary; 25-49%: 85/15/0/0; 50-74%: 65/30/5/0; 75-99%: 45/35/18/2; 100% or higher: 25/40/25/10 (ordinary/superior/exceptional/masterwork). No extra materials, no failed quality rolls. Legacy gear is unchanged. EXAMINE shows workmanship. Quality is independent of item rarity and dropped-item bonuses.")
    put("crafting recipes", "Syntax: craft recipes | craft quality | make<family> <name>\n\nThe first eligible matching material pair in inventory order is used. Equipment workmanship depends on the specific MAKE skill proficiency. CRAFT RECIPES lists quality odds. See HELP CRAFTING QUALITY. Weapons use matching ingots; armor uses matching fabric.")
    put("tailoring", "Syntax: makearmor [slot] <name> | craft backpack\n\nArmor and backpacks consume two matching pieces of Satin, Canvas, Leather or Kevlar. Inventory order determines the first complete eligible stack. Non-Bukijutsu use Satin only; Bukijutsu may use all four. Armor workmanship still applies. Backpacks use fixed capacities; existing metal-crafted gear and containers remain unchanged. Purchase fabric from village general stores.\n\nMaterial | base armor protection | durability | backpack capacity | base ryo per piece\n" + "\n".join(f"{key.title()}: {info['stat_value']*2} | {info['durability']:,} | {info['capacity']} | {info['price_ryo']:,}" for key, info in data_crafting.FABRICS.items()))
    put("backpack", "Syntax: craft backpack | craft backpack <satin|canvas|leather|kevlar>\n\nCraft using two matching pieces of fabric. The no-argument command selects the highest eligible complete inventory stack. Bukijutsu level 25+; other classes level 100+ and Satin only. Capacities: Satin 15, Canvas 25, Leather 35, Kevlar 50. Existing legacy backpacks retain their original capacities; no new metal backpacks. PUT <item> IN BACKPACK; GET <item> FROM BACKPACK; BACKPACK <name> to view contents. Empty before trading or dropping. No nested containers. See HELP TAILORING.")
    put("durability", "Syntax: examine <item> | repair <carried item>\n\nCrafted weapons and armor and gathering tools wear with use. At zero durability, they are automatically unequipped and safely returned to inventory, even when full; they cannot be worn, wielded or held until repaired. No prototype, quality, enchantment or unique VNUM is lost. Repair restores full original durability. Ordinary non-crafted combat gear is unaffected. See HELP REPAIR.")
    put("repair", "Syntax: repair <carried item>\n\nRemove the item first and repair outside combat. Repair consumes one of each original ingredient type: matching metal for weapons, matching fabric for armor, wood and ingot for crafted tools, Copper Ingot for starter copper tools, Kindling for a starter fishing rod. Repairs take six seconds, use normal crafting stamina and restore full durability. All classes may repair existing equipment. Existing quality and enchantments are preserved; no reroll. Copper Ingots are sold by village general stores.")
    put("farm", "Syntax: plant <crop> | farm <crop> | harvest <crop|number|all> | crops | crops list\n\nBuy crop-specific seeds from village general stores. Hold a suitable hoe in a plains biome. Each successful planting consumes one seed item and one hoe use; costs normal job stamina and takes six seconds. Plant up to ten personal plots across rooms. Each crop grows for its own real-time duration, including during logout and reboot. Higher-tier crops take longer. Harvest only mature crops in their original room; a full inventory leaves the crop intact. Earn Farming XP on harvest, never planting. CROPS shows timers and CROPS LIST lists levels. Medicinal herbs require Farming 20 and medicinal herb seeds. Raw textile crops are new ingredients; textile processing is not yet added. No random crop harvests or seedless clone farming.")
    put("plant", "Syntax: plant <crop> | farm <crop> | harvest <crop|number|all> | crops | crops list\n\nBuy crop-specific seeds from village general stores. Hold a suitable hoe in a plains biome. Each successful planting consumes one seed item and one hoe use; costs normal job stamina and takes six seconds. Plant up to ten personal plots across rooms. Each crop grows for its own real-time duration, including during logout and reboot. Higher-tier crops take longer. Harvest only mature crops in their original room; a full inventory leaves the crop intact. Earn Farming XP on harvest, never planting. CROPS shows timers and CROPS LIST lists levels. Medicinal herbs require Farming 20 and medicinal herb seeds. Raw textile crops are new ingredients; textile processing is not yet added. No random crop harvests or seedless clone farming.")
    put("harvest", "Syntax: harvest <crop|plot number|all>\n\nHarvest mature personal plots in their original room. No seeds or hoe required to collect the finished crop. Full inventory leaves the crop planted. See HELP FARM.")
    put("crops", "Syntax: crops | crops list\n\nView planted crop locations, remaining time and maturity; LIST shows seed names, minimum Farming level and grow times.\n\n" + "\n".join(farming.crop_catalog()))
    for key,info in farming.CROPS.items():
        put(farming.seed_name(key).casefold(), f"Plant {key} using PLANT {key} in plains with a held hoe. Requires Farming level {info[1]}; grows in {info[2]//60} minutes. One seed consumed on planting. Product: {info[0]}.")
        put(info[0].casefold(), f"Harvest {info[0]} from a mature {key} plot. Farming level {info[1]}; growth {info[2]//60} minutes; {info[3]} base Farming XP. Plant with {farming.seed_name(key)}. See HELP FARM.")
    pages["craft"]["body"] += "\n\nCrafting quality and rare patterns are available; CRAFT RECIPES displays your chances and discoveries. See HELP CRAFTING QUALITY and HELP CRAFTING RECIPES."
    pages["summon"]["body"] += "\n\nContract ladders (tier / level / summon):\n" + "\n".join(
        family.title() + ": " + "; ".join(
            f"{t['tier_number']}/{t['unlock_level']} {t['display_name']}" for t in tiers)
        for family, tiers in data_summons.CONTRACT_TIERS.items())
    for family, tiers in data_summons.CONTRACT_TIERS.items():
        topic = family + " summons"
        lines = [f"Syntax: summon {family} [1-5] | summon list",
                 "Requires the matching signed contract. See HELP SUMMON COMBAT for living summon rules.",
                 "Tier  Level  Summon"]
        roles = {"fighter": "combat partner", "healer": "healing support",
                 "safety_net": "healing support and one-time rescue",
                 "flee_lock": "tracking and flee control", "weapon_buff": "weapon enhancement",
                 "poison_cloud": "poison/mist support"}
        for t in tiers:
            lines.append(f"{t['tier_number']:>4}  {t['unlock_level']:>5}  {t['display_name']} — {roles.get(t['mechanic'], t['mechanic'])}")
        if family == "toad":
            lines.append("At level 250, SUMMON TOAD STOMACH <enemy> is a separate maintained barrier.")
        put(topic, "\n".join(lines))
    pages["mobscale"]["body"] += "\n\n" + "\n".join(
        f"{kage.rank_label(rank)}: levels {lo}-{hi}" for rank,lo,hi in mob_balance.rank_brackets())
    forge_lines = []
    for kind, (skill, level) in data_crafting.FORGE_SKILLS.items():
        verb = "make" + kind
        body = (f"Syntax: {verb} " + ("[slot] " if kind == "armor" else "") +
                "<custom name>\n\n" + f"Skill: {skill}. Bukijutsu level {level}; other classes level {level+75}. "
                "Learn and practice the skill first. The first eligible matching pair in inventory order is consumed on success. "
                + ("Armor uses fabric; non-Bukijutsu may use Satin only. " if kind == "armor" else "Weapons use ingots; non-Bukijutsu may use Iron only. ") +
                "Legacy CRAFT syntax has the same requirements. "
                "Proficiency determines workmanship. See HELP CRAFTING QUALITY and HELP CRAFTING RECIPES.")
        put(verb, body)
        put(skill.lower(), body, skill)
        forge_lines.append(f"{skill}: Bukijutsu {level}; other classes {level+75}.")
    pages["forging"]["body"] += "\n\n" + "\n".join(forge_lines) + "\n\nSee HELP CRAFTING QUALITY and HELP CRAFTING RECIPES; use CRAFT RECIPES for your own workmanship chances."
    pages["gemcut"]["body"] += "\n\nRecipes (minimum job level):\n" + "\n".join(
        f"{raw.title()} -> {result}, level {level} ({xp} base XP)"
        for raw,(result,level,xp) in gemcutter.RECIPES.items())
    pages["area attacks"]["body"] += "\n\n" + "\n".join(
        f"{a['class_requirement'].title()} level {a['level_requirement']}: {a['display_name']} ({data_jutsu.JUTSU_SHORTCUTS[k]})"
        for k,a in data_jutsu.JUTSU.items() if a.get("area_splash_percent"))
    # Replace old mechanics rather than appending contradictory instructions.
    for p in entries:
        key, body = p["primary_keyword"], p["body"]
        exam_pages = {"exam":{"body":"Syntax: exam\n\n&WREQUIREMENTS&x\nGenin rank, level 35 or higher, and at least 25 completed missions. Type EXAM to enter your village trial grounds. Older worlds without local trials use the Forest of Death.\n\n&WSTAGE ONE - SURVIVAL AND SCROLLS&x\nEnter without either scroll. Obtain both a Heaven Scroll and an Earth Scroll. Hostile wildlife is level 38-42; rival ninja are level 43-51. Each village has its own regional animals. Rival ninja specialize in the four ninja classes, with squad leaders the toughest. All these enemies are aggressive and wander, including through the entrance and central tower. A full 625-room trial starts with approximately 313 enemies; defeated enemies respawn after 15 minutes. There are no outdoor safe rooms.\n\n&WSCROLL DROPS&x\nWildlife: 5% per kill (2.5% Heaven, 2.5% Earth).\nRival ninja: 10% per kill (5% Heaven, 5% Earth).\nEach successful drop is one randomly chosen scroll; duplicates are possible. Keep inventory space available. Defeating another active candidate can also yield a needed scroll they carry.\n\n&WSTAGE TWO - CENTRAL TOWER&x\nObtain both scroll types and reach the tower. Finish any active fight, then ASK PROCTOR EXAM or SUBMIT SCROLLS. The proctor confiscates all exam scrolls, including duplicates in your backpacks, upon admission to the sealed final arena.\n\n&WSTAGE THREE - FINAL TRIAL&x\nSay YES to summon a stronger reflection of yourself with a different ninja class. ATTACK SHADOW or use a targeted jutsu to begin the one-on-one fight. Say NO to postpone or READY to hear the leader's speech again. Defeat the shadow to earn Chuunin rank and your new headband.\n\n&WFAILURE&x\nDeath or LEAVE CONFIRM forfeits the attempt and removes remaining exam scrolls. Start over with EXAM. Prepare equipment, master your techniques and enter with full resources.\n\nDate: 2026-12-05","keywords":["exam","chunin exam","chuunin exam","forest of death","exam scrolls","heaven scroll","earth scroll"],"title":"Chuunin Exam"},"submit":{"body":"Syntax: submit | submit scrolls | ask proctor exam\n\nAt your trial's central tower, bring at least one Heaven Scroll and one Earth Scroll. Duplicates do not substitute for the other type. Finish any active fight first. When admitted to the final arena, every exam scroll in your inventory and backpacks is confiscated. The outdoor tower is not a safe room.\n\nSay YES to summon your stronger mirror opponent with a different ninja class, then ATTACK SHADOW or use a targeted jutsu. Say NO to postpone or READY to hear the leader's speech again. Win to earn Chuunin rank. Death or LEAVE CONFIRM forfeits the trial.\n\nDate: 2026-12-05","keywords":["submit","submit scrolls"],"title":"Submit Exam Scrolls"},"leave":{"body":"Syntax: leave confirm\n\nForfeits your Chuunin Exam, removes all Heaven and Earth scrolls including duplicates in backpacks, resets the final opponent and returns you to your village. Death also fails the exam. Type EXAM to start another attempt with neither scroll.\n\nDate: 2026-12-05","keywords":["leave","leave exam"],"title":"Leave (Chuunin Exam)"}}
        if key in exam_pages:
            p.update(exam_pages[key])
            body = p["body"]
        if key == "promotion":
            body = body.replace("Genin -> Chunin: at level 35 with 25 completed missions, pass the Forest of Death Chunin Exam ('exam'). Asking the Kage cannot bypass the exam.", "Genin -> Chuunin: at level 35 with 25 completed missions, enter your village's Chuunin trial using EXAM. Start with no scrolls; defeat hostile wildlife or rival ninja to collect both Heaven and Earth, submit all scrolls at the tower, then defeat your stronger mirror opponent. Asking the Kage cannot bypass the exam. See HELP CHUUNIN EXAM.")
        if key == "rank genin":
            body += "\n\n" + "At level 35 with 25 completed missions, use EXAM to attempt the Chuunin Exam. Enter with no scrolls, obtain both Heaven and Earth, submit all scrolls at the tower and defeat the stronger final opponent."
        if key == "rank chunin":
            body += "\n\n" + "Earn Chuunin rank by passing the Chuunin Exam: obtain both Heaven and Earth scrolls in the dangerous trial grounds and defeat the stronger mirror opponent."
            p["keywords"] = list(dict.fromkeys([*p["keywords"], "rank chuunin"]))
        if key in {"oset", "eat", "drink", "medicinal pill", "antidote pill", "medicinal herbs"}:
            body = body.replace("including during combat", "outside combat only").replace("including in combat", "outside combat only")
            body += "\n\n" + MEDICAL
        if key == "aff":
            body += "\n\nRoom-bound barriers have no timer, and maintained toggles remain active until removed or their upkeep fails. Use HELP RECOVERY to understand recovery and treatment."
        if key == "jutsu shortcuts":
            body = body.replace("Existing full names and older shortcuts still work.", "Full names and current shortcuts work. Heat Needle uses HNEEDLE; HEAL is the recovery command.")
        if key in {"fish", "mine", "chop", "cook", "farm", "gemcut", "oset", "examine", "equipment", "inventory", "durability"}:
            body = body.replace("breaks after 250 uses by default", "reaches zero after 250 uses by default and is returned to inventory").replace("break after 250 uses", "reach zero after 250 uses").replace("before each copy of a job tool breaks", "before each copy of a job tool reaches zero durability")
            body += "\n\nAt zero durability, durable gear is unequipped, retained and repairable; see HELP REPAIR."
        if key in {"examine", "loot", "equipment", "inventory", "enchantments", "durability"}:
            body += "\n\nDropped equipment may carry one persistent bonus (HELP LOOT BONUSES). New weapon/armor gem inlays are suspended; existing gear is preserved."
        if key in {"combat", "attack", "perform", "jutsu", "jutsu all", "skills", "classes", "ninjutsu", "taijutsu", "genjutsu", "bukijutsu"}:
            body += "\n\nOrdinary PvE is melee-first. Active casts are advantages, not requirements; see HELP MELEE COMBAT. Active casts execute in sequence, with an unlimited FIFO queue. See HELP JUTSU COOLDOWNS and HELP AREA ATTACKS."
        if key in {"ninjutsu", "genjutsu"}:
            body += "\nLevel 35 also unlocks the class's out-of-combat healing channel; see HELP HEAL."
        if key in {"score", "scoresheet", "mission rewards", "mission", "missions", "promotion"}:
            body += "\n\nSee HELP REPUTATION for current village mission bonuses and HELP CRIMINAL for separate criminal standing."
        if key in {"sage", "sage training"}:
            body += "\n\nSalamander is also a registered contract family. Use SAGE STATUS to inspect your own signed family's mastery."
        if key in {"order", "combatstats", "mob jutsu"}:
            body += "\n\nOrdinary melee and summoned combat follow the revised PvE balance; see HELP COMBAT SCALING and HELP SUMMON COMBAT."
        if key in {"jobs","biome plains","advanced shadow clone jutsu"}:
            body += "\n\nFarming now requires seeds and real-time growth. Use PLANT, CROPS and HARVEST. Seedless workforce farming is disabled."
        if key == "materials":
            body += "\n\nArmor and backpacks use Satin, Canvas, Leather and Kevlar, not ingots. See HELP TAILORING."
        if key in {"materials", "backpack", "job gemcutter"}:
            body += "\n\nGem mining and new weapon/armor inlays are suspended. Existing gems and legacy equipment are retained."
        if key in {"flags", "rset", "mset", "shop flags"} and "ShopTactical" not in body:
            body += "\n\nShopTactical is also a valid merchant specialty for tactical supplies and medical items. Inspect current flags before editing."
        if key.startswith("effect "):
            definition = status_effects.EFFECT_DEFS.get(key[7:].replace(" ", "_")) or status_effects.EFFECT_DEFS.get(key[7:])
            if definition:
                if definition.get("room_bound"):
                    duration = "No countdown; ends when the holder leaves the room."
                elif definition.get("toggled"):
                    duration = "Maintained/toggled; the stored one-pulse value is not a countdown."
                else:
                    duration = f"Base duration: {definition.get('duration', 0)} pulses; the applying technique may change this."
                details = []
                for name,label in (("damage_reduction_pct","Incoming damage reduction (%)"),("damage_penalty_pct","Outgoing damage penalty (%)"),("accuracy_penalty","Accuracy penalty"),("damage_per_tick","Damage per tick"),("chakra_drain_per_tick","Chakra drain per tick"),("stamina_drain_per_tick","Stamina drain per tick"),("blocks_action","Blocks action"),("blocks_movement","Blocks movement"),("blocks_jutsu","Blocks jutsu")):
                    if definition.get(name):
                        details.append(f"{label}: {definition[name]}")
                body = f"Status effect: {definition['display_name']}.\n{duration}\n" + "\n".join(details) + "\nUse AFFECTS to inspect your current effects. Individual techniques and PvP rules can modify duration or potency."
        if key.startswith("biome "):
            terrain = key[6:]
            affinity = biomes.BIOME_ELEMENT_AFFINITY.get(terrain, {})
            body += ("\n\nBoosted: " + (", ".join(affinity.get("boost",[])) or "none") +
                     ". Weakened: " + (", ".join(affinity.get("weaken",[])) or "none") +
                     ". Other elements and non-elemental attacks are unchanged.")
        if key.startswith("job ") and key[4:] in JOB_GUIDES:
            job = key[4:]
            bonus = jobs.JOB_STAT_BONUS.get(job)
            body = f"{job.title()} is a separate profession, capped at level {jobs.MAX_JOB_LEVEL}. Use JOBS to see progress."
            if bonus:
                body += f"\nEach gained level contributes its level number x {bonus[3]} to {bonus[2]}; bonuses are cumulative."
            body += "\nProfession XP is separate from ninja level.\n\n" + JOB_GUIDES[job] + JOB_TOOL_NOTE
            p["keywords"] = [key, job]
        elif key in {"jobs", "farm", "cook"}:
            # Profession names should resolve to their dedicated reference pages.
            p["keywords"] = [alias for alias in p.get("keywords", [])
                             if alias.casefold() not in JOB_GUIDES]
            if key == "jobs":
                body += "\n\n" + " | ".join("HELP JOB " + name.upper() for name in JOB_GUIDES)
            elif key == "cook":
                body = ("Syntax: cook <fish, meat or crop>\n\n"
                        "Hold a suitable pot or use your own apartment kitchen. "
                        "No carried fuel is needed. All cookable ingredients are available "
                        "at Cooking level 1; pot tiers unlock at 1, 15, 35 and 75. "
                        "See HELP JOB COOKING for the full ingredient and tool tables.")
            elif key == "farm":
                body += "\n\nSee HELP JOB FARMING for crop levels, seeds, growth times and hoe tiers."
        if key in {"fish", "mine", "chop", "gemcut"}:
            body += "\n\nFull progression: HELP JOB " + {
                "fish": "FISHING", "mine": "MINING", "chop": "LUMBERJACK",
                "gemcut": "GEMCUTTER"}[key] + "."
        if key.startswith("shop specialty "):
            shop = key[15:]
            if shop in data_shops.SHOP_TYPES:
                info = data_shops.SHOP_TYPES[shop]
                allowed = info.get("allowed_sell_categories")
                accepts = "all categories, subject to item restrictions" if allowed is None else ", ".join(sorted(allowed))
                body = (f"{info['display_name']}. Builder: MSET <mob vnum> FLAGS Shop{shop.title()}. "
                        f"Buys: {accepts}. NPC resale multiplier: {info['sell_multiplier']:g}x. "
                        "Use LIST, BUY <number or item>, and SELL <item>. Ordinary stock prices may change with the village market; individual specialty buying restrictions still apply.")
        if key.startswith("weapon type "):
            kind = key[12:]
            if kind in data_weapons.WEAPON_TYPES:
                skill = data_weapons.WEAPON_TYPES[kind]["skill"]
                body = f"Weapon family: {kind.title()}. Associated proficiency: {skill}. Wield a matching item to improve the weapon skill in combat. Base type damage bonus: {data_weapons.weapon_damage_bonus(kind)}. Dedicated forging: MAKE{kind.upper()} <name>. See HELP FORGING for gates and materials."
        if key.startswith("rank "):
            rank = key[5:]
            if rank in kage.RANK_LEVEL_CAPS:
                body += "\nSee HELP PROMOTION for the exact exam, mission and advancement requirements. Kage is an appointment, not a higher earned level cap."
        art = data_jutsu.JUTSU.get(key)
        if art:
            # Replace the prior generated numerical block; retain authored special mechanics.
            body = re.sub(r"\n\nLevel gained:.*?\nDamage type:.*?(?:\nBase damage:[^\n]*)?(?=\n\n|\Z)", "", body, flags=re.S)
            meta = help_annotations.metadata(p, data_jutsu.JUTSU)
            facts = [meta, f"Category: {art['class_requirement'].title()} | Tier: {art['tier']} | Nature: {art['element'].title()}",
                     f"Catalog base cost: {art['chakra_cost']} Chakra, {art['stamina_cost']} Stamina."]
            if key in data_jutsu.JUTSU_SHORTCUTS:
                facts.append("Shortcut: " + data_jutsu.JUTSU_SHORTCUTS[key].upper())
            if art.get("scroll_only"):
                facts.append("Access: teaching scroll required; normal restrictions apply.")
            if art.get("cross_class_scroll_blocked"):
                facts.append("Access: class-exclusive; cross-class scroll learning is blocked.")
            if art.get("required_weapon_types"):
                facts.append("Weapon requirement: " + ", ".join(art["required_weapon_types"]))
            if art.get("requires_item"):
                facts.append(f"Required item: {art['requires_item']} (quantity {art.get('requires_item_count',1)}).")
            if art.get("area_splash_percent"):
                facts.append(f"Secondary mob damage: {art['area_splash_percent']}% of the primary hit.")
            if art.get("effect") and art.get("effect_chance_pct") is not None:
                facts.append(f"Base effect chance: {art['effect_chance_pct']}% ({art['effect']}).")
            if art.get("damage"):
                facts.append("Actual damage and cost depend on mastery, resources, level, targets and applicable PvE/PvP rules.")
            if art.get("jutsu_type") == "healing_channel":
                facts.append("Channel cost replaces the listed up-front cost: 2 Chakra per HP actually restored.")
            body += "\n\nCurrent technique reference:\n" + "\n".join(facts)
        if "Level gained:" not in body:
            extra = help_annotations.metadata(p, data_jutsu.JUTSU)
            if extra:
                body += "\n\n" + extra
        if art or key in {"anki", "summon", "summon combat", "bijuu", "sage", "gates", "sensory", "izanagi"}:
            # Keep effect durations and costs, but omit technique cooldown lengths.
            amount = r"(?:\d+(?:\.\d+)?|one|two|three|five|ten|fifteen|thirty|sixty)"
            unit = r"(?:seconds?|minutes?|hours?|days?)"
            timing = amount + r"[- ]+" + unit + r"[- ]+"
            body = re.sub(r"\s*Cooldown:?\s*" + amount + r"[- ]+" + unit + r"(?: before scaling)?\.", "", body, flags=re.I)
            body = re.sub(r";\s*cooldown\s+" + amount + r"[- ]+" + unit, "", body, flags=re.I)
            body = re.sub(r"(?:,|;)\s*(?:with (?:a |an )?)?" + timing + r"cooldown", "", body, flags=re.I)
            body = re.sub(r"(?:,? and has|has) (?:a |its own )" + timing + r"cooldown(?: between uses)?", "", body, flags=re.I)
            body = re.sub(r"\b(?:shared persistent |shared )?" + timing + r"(replacement )?cooldown", lambda m: "replacement delay" if m.group(1) else "recovery interval", body, flags=re.I)
            body = re.sub(r" +([.,;])", r"\1", body)
        p["body"] = body.rstrip()

    # Give every stock page a useful next step. Links only use public,
    # established overview topics; no hidden technique or location is advertised.
    for p in entries:
        key = p["primary_keyword"]
        art = data_jutsu.JUTSU.get(key)
        if key in RELATED:
            topics = RELATED[key]
        elif art:
            topics = ("jutsu", "prac", "jutsu cooldowns") if not art.get("secret") else ("jutsu", "prac")
        elif key.endswith(" summons"):
            topics = ("summon", "summon combat", "order")
        elif key.startswith("effect "):
            topics = ("aff", "combat", "recovery")
        elif key.startswith("biome "):
            topics = ("elements", "survey", "jobs")
        elif key.startswith("rank "):
            topics = ("promotion", "experience", "score")
        elif key.startswith("shop specialty "):
            topics = ("list", "buy", "sell")
        elif key.startswith("weapon type ") or key.startswith("make"):
            topics = ("forging", "equipment", "prac")
        elif key.startswith("job "):
            topics = ("jobs", "materials", "survey")
        elif p.get("staff_only") or key in {"rset","mset","oset","rstat","mstat","ostat","spawnpoint","itemscale","immortal commands"}:
            topics = ("building help", "flags", "save world")
        else:
            # Contextual classification for older narrative and resource pages.
            text = (key + " " + p["body"]).lower()
            rules = (("summon",("summon","order","sage")),("mission",("mission","reputation","experience")),
                     ("chakra nature",("elements","channel","jutsu")),("craft",("forging","materials","jobs")),
                     ("combat",("melee combat","combatstats","recovery")),("village",("village relations","promotion","where")),
                     ("item",("inventory","equipment","examine")),("room",("look","map","where")),
                     ("player",("score","commands","help topics")))
            topics = next((v for term,v in rules if term in text), ("help topics","commands"))
        p["body"] += footer([t for t in topics if t in pages and t != key])
        p["reviewed_revision"] = REVISION
    return entries
