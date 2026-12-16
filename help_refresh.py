"""Current mechanics and navigation for all stock help topics.

Run after help_audit.populate. Existing staff-authored runtime pages are
not touched here; help_system.seed_default_help owns that migration.
"""
import re

REVISION = "15.631"

MEDICAL = ("Use or eat a Medicinal Pill in PvE or PvP combat. Other restorative medicines and cooked meat require leaving combat. "
           "A second restorative medicine cannot be stacked while treatment is active. "
           "Cure-only antidotes may be used in combat. See HELP RECOVERY.")

PAGES = {
    "level": "Syntax: level | help level\n\nRecommended training by combat level and earned rank\nThese are suggested level bands, not travel requirements.\nLearn Track at level 20. Advanced Tracking lets you cross area borders.\nHidden Tracking (50) follows hidden exits. Try PERFORM TRACK 2.DEER\nfor a second match. Track needs a living target and a walkable path.\n\nSTUDENT (cap 10)\n  1-10    Academy training grounds in your village. Look for a training\n          dummy. Pass the Genin graduation exam at level 10.\n\nGENIN (cap 35)\n  11-24   Country forests and wildlife\n          Follow the road out of your village and take a forest trail.\n          In Fire Country, go west from the fourth road room.\n          From level 20 in Fire or Grass, PERFORM TRACK DEER.\n  25-35   Country shinobi and mainland bandit camps\n          PERFORM TRACK BANDIT LIEUTENANT on country roads or\n          PERFORM TRACK ASHEN HOLLOW for a mainland camp.\n          Chuunin exam: level 35 and 25 completed missions.\n\nCHUUNIN (cap 65)\n  36-65   Regional temples\n          PERFORM TRACK FIRE TEMPLE GUARD (replace Fire with your country).\n          Defeat local temple shinobi outside for fire, wind, earth, water\n          and lightning crystals. Go north at the guard. Each entry costs\n          one of each local crystal from your inventory.\n          Special Jounin: level 65 and 75 completed missions.\n          HELP SPECIAL JOUNIN EXAM\n\nSPECIAL JOUNIN (cap 200)\n  66-90   Great Naruto Bridge\n          PERFORM TRACK GATO COMPANY SHINOBI\n  91-120  Orochimaru's Hideout\n          PERFORM TRACK GIANT CAVE SNAKE with Hidden Tracking.\n          On the Sound road, go east at the discarded snakeskin.\n  121-150 Sound Five Forest\n          PERFORM TRACK JIROBO (level 130 boss in the southern section).\n  151-175 Warring States Memorial Crypt\n          PERFORM TRACK BAMBOO SEED MERCHANT\n          Go west once, south twice, west 5 times, then northwest 6 times.\n          At the memorial sign, go north 4 times. TOUCH MIRROR to enter.\n          Inside, PERFORM TRACK ANCIENT MERCENARY SHINOBI.\n          WAKE outside combat to return to the mirror.\n  176-200 Tengu Island (aggressive)\n          Harbor X 4000, Z 14500 (default). Check BOAT LOCATE TENGU.\n          Board and launch a boat. COURSE TENGU ISLAND, then\n          DOCK TENGU ISLAND on arrival. LEAVE to go ashore.\n          PERFORM TRACK TENGU WIND PRIEST\n          Jounin: level 200 and 750 completed missions. HELP JOUNIN EXAM\n\nJOUNIN (cap 250)\n  201-225 Turtle Island (moving, aggressive)\n          Board and launch a boat. COURSE TURTLE ISLAND follows it.\n          DOCK TURTLE ISLAND on arrival, then LEAVE to go ashore.\n          PERFORM TRACK GIANT COASTAL CRAB\n  226-250 Fourth Shinobi War Battlefield\n          PERFORM TRACK REINCARNATED FIRE SHINOBI\n\nLEVEL shows your progress. See HELP PROMOTION, HELP EXAM and HELP BOAT.",
    "touch": "Syntax: touch <object>\n\nInteract with responsive objects in the current room. Some ancient relics respond to TOUCH or USE.",
    "wake": "Syntax: wake\n\nWake from sleep and stand. Inside a genjutsu memory, WAKE returns you to its entrance outside combat.",
    "launch": "Syntax: launch\n\nWhile aboard a docked boat, release the moorings and sail 75 ocean units away from the berth at normal cruise speed. You may set a new COURSE immediately. LAUNCH is required before steering away from a dock. Use DOCK to moor again and LEAVE to return to land.",
    "boat": "Syntax: boat | boat list | boat rent | boat name <name> | boat recover | buy boat [name] | sell boat [name] | board <name> | launch | stat [boat [name]] | course <x> <z> | dock [port] | leave\n\nBOAT LIST shows local stock, prices and cruise speeds. BUY BOAT [name] purchases a permanent vessel; one per character. Named stock at Mist Harbor is limited to one of each hull while owned. SELL BOAT [name] pays 80% of the original purchase price at the boat's actual berth; no remote or rental sales. Sold Mist hulls return to Mist stock. LOOK displays all moored boats, including unsold stock and owned vessels even when the owner is offline. LOOK <name>, EXAMINE <name> and STAT BOAT <name> inspect a boat at your current harbor. BOAT RENT costs 500 ryo and boards a temporary public rental with cruise speed 5 units/sec; it disappears when you dock or reach a harbor at the end of your course. A rental never replaces your own boat. BOAT NAME <name> permanently renames your owned vessel (BOAT RENAME also works). Your boat stays at its recorded harbor even when you travel elsewhere. Return by rental or use BOAT RECOVER (BOAT RETURN) at another registered harbor for 1,000 ryo; recovery transfers your empty permanent boat to your current harbor, even if it is at sea or has an active course. The course is cancelled; you remain on land. Recovery is blocked if anyone is aboard (including AFK or offline characters) or while renting. ANKI cannot be used aboard any boat, even when docked. LAUNCH to depart; COURSE navigates X/Z 0-20,000. Progress appears every five seconds. DOCK scans within 100 units and accepts unique partial names within 50 units. LEAVE disembarks while docked.",
    "sell": "Syntax: sell <item> | sell boat [name] | sell apartment | sell room <type>\n\nSell ordinary items to a shopkeeper that buys their category. SELL BOAT pays 80% of the original purchase price for your permanent vessel while standing at its actual registered harbor. Rentals and remote boats cannot be sold. Mist hulls return to their original stock. See HELP BOAT and HELP APARTMENT.",
    "stat": "Syntax: stat | stat boat | stat boat <name>\n\nShows your vessel position, speed, course, distance and ETA. Outside a boat, STAT BOAT <name> inspects a named boat moored at your current port, including owner, current speed, cruise speed and sale price for unsold stock. Unique partial names work. A stationary vessel has zero current speed.",
    "course": "Syntax: course <x> <z> | course turtle island | course tengu island | vector <x> <z> | anchor\n\nBOAT LOCATE reports offshore island locations; COURSE TURTLE ISLAND follows the moving harbor and COURSE TENGU ISLAND sails to the fixed harbor. LAUNCH before setting a course. Speed depends on the boat: basic 25 units/sec, public rental 5, named boats as listed in BOAT LIST. ANCHOR stops movement. Boundaries turn boats 500 units toward open water.",
    "dock": "Syntax: dock | dock <port name or unique fragment>\n\nAutomatic alerts announce ports within 100 units and docking range within 50 units. DOCK alone scans nearby ports. Within 50 units, use DOCK with the full or unique partial name. Ambiguous names require clarification. Private boats stay moored until you LEAVE; public rentals automatically return you to land and disappear on docking or course arrival at a harbor.",
    "leave": "Syntax: leave | leave boat | leave confirm\n\nAboard your boat, LEAVE or LEAVE BOAT disembarks only at a registered dock. On land, LEAVE CONFIRM retains its original Chuunin Exam forfeiture behavior.",
    "anchor": "Syntax: anchor\n\nWhile aboard your boat, stop its engines and hold position. Your course is cleared and position is saved. Use COURSE to resume sailing.",
    "board": "Syntax: board <boat name> | boat rent\n\nBOARD <boat name> enters your own named boat at its berth. Use the full name or a unique fragment shown by LOOK; generic BOARD BOAT is no longer used. It never relocates the boat. BOAT RECOVER at another harbor transfers your empty permanent boat for 1,000 ryo, even if underway. BUY BOAT [name] purchases a boat from local stock. BOAT RENT creates and boards a slow public rental for 500 ryo. LAUNCH to depart; COURSE to sail. Rentals vanish at arrival.",
    "leaveboat": "Syntax: leave | leave boat | leaveboat | disembark\n\nLeave your own boat at its current registered dock. You cannot step directly into the open ocean. Use DOCK to berth first.",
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
    "mobscale": "Syntax: mobscale | mobscale preview <level> | mobscale <rank or level range> <hp|damage|hitroll> <percent> | mobscale all <hp|damage|hitroll> <percent>\n\nAdministrator/Implementor only. HP 1-5000%. Damage and hitroll 25-5000%. 100% means the melee-first baseline, not the old fivefold HP curve. Each rank bracket stores independent settings. Hitroll affects offense, not defensive AC. Changes apply to newly spawned ordinary mobs; active fights, custom bosses and AutoBalance-exempt mobs are not rewritten. MSET <vnum> AUTOBALANCE OFF exempts a prototype. Settings persist in data/mob_balance.json. PREVIEW displays HP, damage, hitroll and AC before you change a range.",
    "summon": "Syntax: summon sign <family> | summon list | summon <family> [1-5] | summon toad stomach <enemy> | summon dismiss\n\nSign one permanent contract beside its living elder from level 20. Six families each have five selectable tiers; without a number the highest available tier is called. A summon costs 40 Chakra. Summoning and dismissal work during combat, subject to action restrictions. One summon at a time; calls, dismissal and defeat trigger a shared persistent 60-second replacement cooldown. Living summons have HP, can be attacked by hostile monsters and eligible PvP opponents, and return to their realm on defeat without XP, Ryo, corpse, loot or respawn. Friendly, protected and safe-room summons cannot be attacked by players. ORDER SUMMON STATUS checks HP; orders apply to your own summon. Toad Stomach is a separate level-250 room barrier, not an attackable animal.",
    "summon elder": "Syntax: mset <vnum> flags SummonElder | mset <vnum> summonfamily <toad|snake|slug|ninken|monkey|salamander>\n\nBuilder: configure both flag and family, then place the living elder at the intended location. Signing and Sage training require the appropriate elder in the same room. Elders cannot be attacked. Use MSTAT to inspect family and SPAWNPOINT to configure persistent spawns.",
    "barrier": "Syntax: perform barrier\n\nUniversal level 35 defensive technique. Practice before use. Reduces incoming damage by 25% while you remain in the room, with no countdown or upkeep. Any room change removes it. Reinforced Barrier (level 70) reduces 35%; Fortress Barrier (150) reduces 45%. Room-bound tiers replace weaker barriers; personal Sanctuary and Elemental Shield may coexist but only the strongest damage reduction applies.",
    "reinforced barrier": "Syntax: perform reinforced barrier\n\nUniversal level 70 defensive technique. Reduces incoming damage by 35% with no countdown or upkeep. Remains until you leave the room or it is replaced/removed. Replaces a weaker barrier but cannot replace a stronger one. Does not stack damage reduction with Sanctuary, Elemental Shield or Fortress Barrier.",
    "fortress barrier": "Syntax: perform fortress barrier\n\nUniversal level 150 defensive technique. Reduces incoming damage by 45% with no countdown or upkeep. Leaving the room removes it. Replaces weaker room barriers; personal Sanctuary can still provide the stronger 50% reduction. Reductions never add or multiply.",
    "craft": "Syntax: make armor [slot] <name> | make sword <name> | make kunai <name> | make shuriken <name> | make blunt <name> | make polearm <name> | make exotic <name>\nAlso: craft weapon <type> <name> | craft armor <slot> <name> | craft tool <rod|axe|pickaxe|hoe|pot|chisel> | craft backpack [name] | make pill <level> | make antidote <level>\n\nEach equipment family is a separately learned and practiced skill. Legacy CRAFT paths enforce the same skill gates. Weapons use two matching Iron, Steel or Chakra Steel ingots. Armor uses two matching pieces of Satin, Canvas, Leather or Kevlar instead. The first eligible complete stack in inventory order wins. No material prompt; no wood required for weapons or armor. Non-Bukijutsu may craft Iron weapons and Satin armor only. Armor defaults to body with MAKEARMOR; choose aura, ca or chakra aura for a chakra aura slot. Identical custom names are allowed; VNUM identity remains separate. Use 2.<keyword> to select another copy. Job tools retain wood/ingot recipes. Backpacks use two matching pieces of fabric; see HELP TAILORING. No new weapon/armor gem inlays. A Cut Diamond on a tool doubles remaining and maximum uses; see HELP FORGING and HELP INLAY.",
    "jobs": "Syntax: jobs\n\nDisplays separate profession levels and XP. Fishing, Mining, Lumberjack, Cooking, Farming and Gemcutter have their own activity and tool gates. Profession XP does not replace ninja XP. Gem mining is suspended; existing raw gems may still be cut. Dedicated MAKE skills use ninja-level gates and practice; see HELP FORGING. Use HELP JOB <profession> for its current progression details.",
    "recovery": "Syntax: rest | sleep | stand | charge [stamina amount] | charge stop | heal [Chakra amount] | heal stop | use <medicine>\n\nNatural Health recovery is doubled in all positions and healing rooms; Chakra and Stamina regeneration and the tick interval are unchanged. Rest and sleep improve natural recovery; wake or stand before traveling. Players through level 10 pay no walking or job Stamina costs, nor jutsu Chakra or Stamina costs, and Chakra Charge restores Chakra without spending Stamina. Normal costs start at level 11. Natural Chakra and Stamina regeneration remains active at every level. Ninjutsu and Genjutsu learn self-healing at level 35: 2 Chakra per 1 HP, five pulses four seconds apart. Healing works during combat and continues through ordinary hits. Movement, incapacitation or HEAL STOP ends the channel. " + MEDICAL,
    "area attacks": "Syntax: jutsu all | jutsu shorts | perform <technique> [enemy]\n\nEvery class has two non-elemental area arts, unlocked at levels 35 and 125. The primary target takes ordinary technique damage; eligible other mobs receive 65% splash damage. Friendly/protected summons, teachers, merchants and protected NPCs are excluded. Direct player PvP remains single-target and follows normal authorization. Individual resource costs and cooldowns apply.",
    "melee combat": "Syntax: attack <enemy> | consider <enemy> | flee\n\nOrdinary PvE is balanced around basic melee with suitable level, trained attributes, weapon and armor. Active jutsu provide tactical advantages but are not required for standard mobs. Combat continues automatically each round. Second Attack (25) and Third Attack (75) are shared passive skills; Bukijutsu can learn further attacks from scrolls. Recover between difficult fights. Custom bosses and player combat use different rules.",
    "combat scaling": "Syntax: mobscale preview <level> (administrator) | consider <enemy>\n\nOrdinary mobs use a melee-first baseline. Player techniques use their full calculated damage without a level/tier ceiling. Status effects, barriers and other normal defenses still modify damage. Autonomous companion attacks and ordinary NPC jutsu retain separate balancing rules. See HELP MOBSCALE.",
    "jutsu cooldowns": "Syntax: jutsu shorts | perform <technique> [target]\n\nActive techniques execute in sequence. Enter any number of techniques while casting; they wait in the order entered without replacing earlier commands. Hand signs begin only when that technique starts. Handsigns and individual technique mastery shorten preparation. Techniques without hand signs have a brief preparation interval. Queued techniques wait until ready. Interrupted casts do not erase the remaining queue; temporary control pauses it until you can act. Passive skills, designated utilities, maintenance and toggle actions are exempt. Full names, PERFORM and direct shortcuts share the same cast path.",
    "loot bonuses": "Syntax: loot [corpse] | examine <item>\n\nOrdinary dropped weapons and armor have a 15% chance of a single independently rolled, persistent bonus. Weapons may gain Keen (Hitroll) or Forceful (Damroll); armor may gain Guardian (protection). The value scales with item level, up to +10. Crafted gear is excluded from this drop roll. EXAMINE shows the actual bonus. Loot bonuses are distinct from item enchantments and rarity.",
    "forging": "Syntax: make armor [slot] <name> | make sword <name> | make kunai <name> | make shuriken <name> | make blunt <name> | make polearm <name> | make exotic <name>\n\nPractice the specific forging skill with a teacher. Bukijutsu learns the seven skills five levels apart from 25 to 55; other classes unlock them 75 levels later and may use Iron for weapons or Satin for armor. The first eligible stack with two matching ingredients is selected in displayed inventory order. Weapons use ingots; armor uses fabric. Material strength sets weapon Hitroll/Damroll or armor protection. Custom names can repeat without merging VNUM identity. Old CRAFT syntax follows the same checks. No new gemstone inlays on weapons or armor.",
    "summon combat": "Syntax: summon list | summon <family> [1-5] | order summon status | summon dismiss\n\nLiving partners can take damage and die. Ordinary NPC retaliation may be redirected to a nearby summon instead of the owner (30% chance). Opposing players must satisfy normal PvP authorization to attack a summon; friendly summons are protected. Defeat produces no loot, corpse, XP or Ryo. Immediate replacement is not always available. A Toad Stomach is a fixed barrier and is not a living target.",
    "village relations": "Syntax: diplomacy | reputation | criminal | market\n\nDiplomacy determines mutual relations and visiting rights. Personal loyalty gives home mission rewards and shop discounts. Criminal records can block entry and reduce loyalty. Daily market prices are independent by village and ordinary NPC item; allied visitors receive a separate discount. See each command for the exact rules.",
    "building help": "Syntax: help immortal commands\n\nBuilder reference: use RSET, MSET and OSET with no valid field to view field choices. FLAGS lists valid flag names and current flags. RSTAT, MSTAT and OSTAT inspect before editing. MLIST, OLIST and RLIST locate prototypes; SPAWNPOINT creates persistent spawns. Use MOBSCALE and ITEMSCALE only with appropriate permissions. Test exits and prototype flags before opening an area. SAVE WORLD persists edits. Runtime data is not overwritten by a release ZIP.",
    "scroll catalog": "Syntax: read <scroll> | jutsu all | olist all 31501 32000 (staff)\n\nTeaching scrolls occupy the reserved builder catalog from VNUM 31501. Existing assigned VNUMs remain stable. A scroll prototype does not imply it is stocked or that every player can learn it. READ checks level, class, nature, bloodline and other restrictions. Second and Third Attack are automatic shared skills; retired scrolls do not teach them. Fourth and Fifth Attack remain Bukijutsu scroll skills. No cross-class unlock for the new class-exclusive healing and area arts.",
    "getting started": "Syntax: look | where | map | score | skills | prac | train | consider <enemy>\n\nStart as a Student. Explore safe village rooms, use LOOK to inspect exits, learn basic skills from teachers, and train attributes with trainers. Fights run automatically after ATTACK. Rest between encounters. Level 10 is the Student cap; pass the Genin exam to advance. Read HELP PROMOTION for the complete progression and HELP MELEE COMBAT for equipment and combat basics.",
    "help topics": "Syntax: help <topic> | help\n\nBrowse HELP GETTING STARTED, HELP CLASSES, HELP EXPERIENCE, HELP MELEE COMBAT, HELP JUTSU COOLDOWNS, HELP AREA ATTACKS, HELP RECOVERY, HELP SUMMON COMBAT, HELP FORGING, HELP LOOT BONUSES, HELP VILLAGE RELATIONS and HELP JOBS. HELP <technique> or its known shortcut opens the technique's individual page. Staff-only references are access-gated.",
}

RELATED = {
    "exam": ("genin exam", "chuunin exam", "promotion"),
    "genin exam": ("exam", "promotion", "skills"),
    "chuunin exam": ("exam", "submit", "leave", "promotion", "recovery"),
    "submit": ("chuunin exam", "leave", "promotion"),
    "prompt": ("score", "config", "colors"),
    "colors": ("prompt", "config", "colorscheme"),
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
    page = put("setmissions", "Syntax: setmissions <player> <0-1000000>\n\nPrimary Implementor Biran only. Set the effective completed mission total for a named online or offline character. The signed adjustment preserves actual mission history and changes the score, promotion and exam counts. No mission points, XP, ryo, reputation, rank or mission rewards are granted.")
    page["staff_only"] = True
    put("genin exam", "Syntax: say Start Genin exam | answer A-D or 1-4 | cancel\n\nRequirements: Student rank, level 10, and 100% mastery of all five fundamentals: Shadow Shuriken Technique, Dynamic Entry, Demonic Illusion: Hell Viewing Technique, Throw Shuriken and Strong Fist Style. Strong Fist Style grows through combat. Find your own village academy instructor, finish any fight or cast, then SAY START GENIN EXAM. Answer all ten Naruto questions correctly. One wrong answer ends the attempt; each retry draws a new selection and shuffles answers. CANCEL forfeits an unfinished paper. Passing awards Genin rank, a Genin headband and 50 mission points. See HELP PROMOTION.", "Genin Graduation Exam")
    pages["genin exam"]["keywords"] = ["genin exam", "student graduation", "graduation exam", "iruka"]
    put("sensory", "Syntax: sensory [scan|on|off]\n\nLearn Sensory Detect at level 20 and practice it. SENSORY or SENSORY SCAN pulses chakra detection around your location: ranks 1-5 sense 5, 10, 15, 20 or 25 rooms, unlocked at proficiency 0, 25, 50, 75 and 100%. Concealed players can be detected, but protected staff invisibility remains. ON/OFF controls the existing detection toggle. See HELP SENSORY DETECT.")
    put("chuunin exam", 'Syntax: exam | ask proctor exam | submit scrolls | yes | no | ready | leave confirm\n\nRequirements: Genin rank, level 35 and at least 25 completed missions. Type EXAM to enter your home village trial zone. Start with neither scroll.\n\nStage one: survive and obtain both a Heaven Scroll and an Earth Scroll. Regional hostile wildlife (levels 38-42) and rival ninja (43-51, including squad leaders) wander and attack without warning. About 313 enemies initially populate a full 625-room trial, and defeated mobs respawn after 15 minutes. No outdoor safe zones, including the entrance and tower.\n\nScroll drops: wildlife 5% per kill, rival ninja 10% per kill. Each successful drop is one equally likely Heaven or Earth Scroll. Duplicate scrolls are possible. Eligible PvP victories can also transfer a needed scroll. Keep inventory space available.\n\nStage two: finish combat and reach your local central tower with both types. ASK PROCTOR EXAM or SUBMIT SCROLLS confiscates ALL exam scrolls, including extras in backpacks, and sends you to the sealed final chamber if it is vacant.\n\nStage three: say YES to summon a stronger mirror opponent of a different class, then ATTACK SHADOW or use a jutsu. NO postpones; READY repeats the speech. Defeat the shadow to become Chuunin. Death or LEAVE CONFIRM forfeits the attempt and removes all exam scrolls. Restart with EXAM. Prepare equipment and master techniques before entering.', "Chuunin Exam")
    pages["chuunin exam"]["keywords"] = ["chuunin exam", "chunin exam", "forest of death", "final trial", "exam scrolls", "heaven scroll", "earth scroll"]
    import config
    if not config.TERRITORY_WAR_ENABLED:
        put("territory", "Syntax: war | territory\n\nVillage warfare is dormant. War windows, capture progress and treasury income are paused. Existing ownership and balances are preserved.")
        put("garrison", "Syntax: garrison\n\nGarrison purchases are paused while village warfare is dormant. See HELP TERRITORY.")
        put("trap", "Syntax: trap place <type> | trap disable [target] | trap disarm [target]\n\nUse TRAP PLACE to see available types. Player traps and mission disarming remain active. TRAP BUY is paused while village warfare is dormant.")
    put("goto", """Syntax: goto <vnum> | goto <player or mob name> | goto mob <name>

Builder access required. GOTO HAKU searches online players first, then living mobs. GOTO MOB HAKU skips players. Use GOTO 2.HAKU for the second matching live mob. Names may contain spaces. Builder area restrictions apply. A missing numeric room is created automatically.""")
    put("bridge", """Syntax: bridge status | bridge give <wood type> [quantity] | bridge give all | give wood crew | repair bridge

A storm, flood, heavy snow or sabotage can close a crossing. Check BRIDGE STATUS for the location and progress. Find the construction crew on either bank. Use CHOP in a wooded area and carry your lumber loose in inventory.

A repair takes 40 points from all contributors combined. Kindling gives 1, birch 2, sturdy oak 3, ironwood 5, elder oak 7, ancient heartwood 10 and yew 12. Try BRIDGE GIVE BIRCH 5 or GIVE IRONWOOD CREW. BRIDGE GIVE ALL uses inventory order and stops when the work is done.

Every repair point earns 100 ryo. Each 5 points you personally contribute to this repair earns 1 mission point. At 10 you also receive a collectible Bridgewright's Commendation, or 1,000 extra ryo if it won't fit. The last piece only earns the points still needed. The bridge reopens immediately at 40.""")
    pages["bridge"]["keywords"] = ["bridge", "bridge repair", "construction crew", "bridge events"]
    pages["bridge"]["title"] = "Bridge Repairs"
    put("exam", """Syntax: help genin exam | help chuunin exam | help special jounin exam | help jounin exam

Your current rank determines which exam you can take.

Student, level 10 - Master all five fundamentals. At your academy instructor, type SAY START GENIN EXAM.
Genin, level 35 - Complete 25 missions. Type EXAM to enter the scroll trial and face your shadow.
Chuunin, level 65 - Complete 75 missions and master a signature from your class or a qualifying combat technique at 150%. Type EXAM at your own Kage for the Special Jounin Exam.
Special Jounin, level 200 - Complete 750 missions, master every learned combat art at 100% or higher and your combat signature at 150%. Visit your Kage and type EXAM to begin or resume the Grand Jounin Exam.

Special Jounin can use EXAM STATUS between stages to check qualifications, progress and retry time.""")
    pages["exam"]["keywords"] = ["exam", "exams", "ninja exams", "rank exams"]
    pages["exam"]["title"] = "Ninja Exams"
    put("special jounin exam", """Syntax: exam | exam status | say start special jounin exam | answer <text> | attack examiner

As a level 65 Chuunin, complete 75 missions and master your chosen signature to 150%. Type EXAM STATUS to check each requirement. Any skill listed under your class in PRAC qualifies, including passive, support and crafting skills. Damaging techniques and combat traps also qualify. For Samurai Sabre, equip a sword before entering and land a sword hit with the technique active. Finish any fight or technique, then type EXAM in the room with your own village Kage.

1. Written test. Type each answer in your own words or use ANSWER <text>. There are 10 questions without choices. You need at least 9 correct.
2. Arena. Type ATTACK EXAMINER. Defeat the level 100 examiner. For attacks, combat traps and Samurai Sabre, land your signature before winning. For other class skills, the examiner verifies mastery automatically.

CANCEL forfeits the written test. FLEE or LEAVE CONFIRM forfeits the arena. After a failure, repeat both stages. Passing earns Special Jounin and raises your level cap to 200.

See HELP JOUNIN EXAM for the next rank.""", "Special Jounin Exam")
    pages["special jounin exam"]["keywords"] = ["special jounin exam", "special jonin exam", "special jounin", "special jonin"]
    put("jounin exam", """Syntax: exam | exam status | say start jounin exam

As a level 200 Special Jounin, complete 750 missions. Reach at least 100% proficiency in every learned combat art and 150% in your selected combat signature. Type EXAM STATUS to check your progress. At your own village Kage, type EXAM to start or resume.

1. Shinobi Knowledge (20 minutes). Answer all 30 questions correctly. You have 40 seconds per question. Type the answer directly or use ANSWER <text>.
2. Trial of Intelligence (30 minutes). Solve eight chambers with SOLVE <answer>. LOOK repeats the puzzle. A second wrong answer across the stage ends the exam.
3. Trial of Endurance (120 minutes). Defeat six masters in succession without breaks or automatic recovery.
4. Trial of Leadership (90 minutes). Defeat the guard and type RESCUE. Protect the captive, defeat the hunter and type RECOVER INTEL. Defeat the commander, then type EXTRACT.
5. Trial of Mastery (60 minutes). Land your signature technique at least three times and defeat the Grand Jounin Examiner.

Fight solo. Your progress saves after each stage. Take breaks only between stages and keep the same signature throughout. Changing it between stages resets the exam when you return.

Leaving or disconnecting during a stage, forfeiting, dying, running out of time or failing a trial resets all five stages. Wait 24 hours before retrying. Passing earns Jounin and raises your level cap to 250.""", "Grand Jounin Exam")
    pages["jounin exam"]["keywords"] = ["jounin exam", "jonin exam", "grand jounin exam", "grand jonin exam", "jounin", "jonin", "exam status"]
    pages["help topics"]["body"] += " See HELP EXAMS for all four rank trials."

    for key in ("area attacks", "melee combat", "combat", "attack"):
        pages[key]["body"] += "\n\nEvery hostile NPC you engage, including surviving area-attack victims, retaliates in the same combat round. Your normal attacks focus on one foe; ATTACK <enemy> changes focus without ending other fights. Defeating your focus automatically selects a remaining foe. FLEE ends the encounter if successful. Protected NPCs remain excluded."
    for command, job in (("farm", "farming"), ("cook", "cooking"), ("fish", "fishing"), ("mine", "mining"), ("chop", "lumberjack"), ("gemcut", "gemcutter")):
        if command in pages:
            pages[command]["keywords"] = [k for k in pages[command]["keywords"] if k != job]
    pages["jobs"]["keywords"] = [k for k in pages["jobs"]["keywords"] if k not in {"fishing", "mining", "lumberjack", "farming", "cooking", "gemcutter"}]
    pages["jobs"]["body"] += "\n\nIndividual job guides: HELP FISHING, HELP MINING, HELP LUMBERJACK, HELP FARMING, HELP COOKING, HELP GEMCUTTER."
    pages["leave"]["title"] = "Leave (Boat or Chuunin Exam)"
    put("submit", 'Syntax: submit | submit scrolls | ask proctor exam\n\nBring one Heaven and one Earth Scroll to your local tower; finish combat before submitting. All exam scrolls, including duplicate scrolls in backpacks, are confiscated upon admission. YES summons your stronger mirror; ATTACK SHADOW or cast to fight. NO postpones; READY repeats the speech. See HELP CHUUNIN EXAM.')
    pages["leave"]["body"] += "\n\nFor exams, LEAVE CONFIRM removes all Heaven and Earth Scrolls, including duplicates in backpacks. The next EXAM starts with neither scroll."
    put("make", "Syntax: make <armor|backpack|sword|kunai|shuriken|blunt|polearm|exotic|pill|antidote> [arguments]\n\nPractice the specific crafting skill before use. MAKE BACKPACK accepts an optional custom name and uses the first complete eligible fabric stack; MAKE ARMOR accepts a slot and name; weapons take a custom name; pills take a level. See HELP FORGING, HELP BACKPACK and individual skill help.")
    put("crafting quality", "Syntax: craft recipes | craft quality\n\nEquipment workmanship is rolled on successful completion using the proficiency of the specific MAKE skill, not ninja level or another crafting skill. Ordinary: 100% stats/durability. Superior: 105% stats, 110% durability. Exceptional: 110% stats, 120% durability. Masterwork: 120% stats, 135% durability. Values round to the nearest integer. At 0-24% proficiency all crafts are ordinary; 25-49%: 85/15/0/0; 50-74%: 65/30/5/0; 75-99%: 45/35/18/2; 100% or higher: 25/40/25/10 (ordinary/superior/exceptional/masterwork). No extra materials, no failed quality rolls. Legacy gear is unchanged. EXAMINE shows workmanship. Quality is independent of item rarity and dropped-item bonuses.")
    put("crafting recipes", "Syntax: craft recipes | craft quality | make <family> <name>\n\nThe first eligible matching material pair in inventory order is used. Equipment workmanship depends on the specific MAKE skill proficiency. CRAFT RECIPES lists quality odds. See HELP CRAFTING QUALITY. Weapons use matching ingots; armor uses matching fabric.")
    put("tailoring", "Syntax: make armor [slot] <name> | make backpack [name]\n\nArmor and backpacks consume two matching pieces of Satin, Canvas, Leather or Kevlar. Inventory order determines the first complete eligible stack. Non-Bukijutsu use Satin only; Bukijutsu may use all four. Armor workmanship still applies. Backpacks use fixed capacities; existing metal-crafted gear and containers remain unchanged. Purchase fabric from Raichek in Bamboo Village or village general stores.\n\nMaterial | base armor protection | durability | backpack capacity | base ryo per piece\n" + "\n".join(f"{key.title()}: {info['stat_value']*2} | {info['durability']:,} | {info['capacity']} | {info['price_ryo']:,}" for key, info in data_crafting.FABRICS.items()))
    put("backpack", "Syntax: make backpack [name] | craft backpack [name]\n\nCraft using two matching pieces of fabric. The first eligible fabric with two pieces in inventory order is always used. MAKE BACKPACK Night Sky names the bag Night Sky. Omit the name for the default. Learn and practice Make Backpack first. Bukijutsu level 25+; other classes level 100+ and Satin only. Successful crafts train the skill. Raichek in Bamboo Village sells all four fabrics. Slots: Satin 15, Canvas 25, Leather 35, Kevlar 50. Each slot holds up to 2,000 identical items, just like inventory. Existing legacy backpacks retain their original capacities; no new metal backpacks. WEAR BACKPACK equips it in the existing Back slot instead of a cloak. PUT <item> IN BACKPACK; GET <item> FROM BACKPACK; LOOK IN BACKPACK shows contents and capacity. The worn backpack counts first, then those in inventory order. Use LOOK IN 2.BACKPACK for the second match. REMOVE BACKPACK returns it and its contents to inventory if there is room. Empty before trading or dropping. No nested containers. See HELP TAILORING.")
    put("durability", "Syntax: examine <item> | repair <carried item>\n\nCrafted weapons and armor and gathering tools wear with use. At zero durability, they break permanently and disappear. Repair before reaching zero to preserve the item, its quality and enchantments. Repair restores full original durability. Ordinary non-crafted combat gear is unaffected. See HELP REPAIR.")
    put("repair", "Syntax: repair <carried item>\n\nRemove the item first and repair outside combat. Repair before zero durability; destroyed equipment cannot be recovered. Repair consumes one of each original ingredient type: matching metal for weapons, matching fabric for armor, wood and ingot for crafted tools, Copper Ingot for starter copper tools, Kindling for a starter fishing rod. Repairs take six seconds, use normal crafting stamina and restore full durability. All classes may repair existing equipment. Existing quality and enchantments are preserved; no reroll. Copper Ingots are sold by village general stores.")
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
        verb = "make " + kind
        if kind == "backpack":
            body = pages["backpack"]["body"]
            put("make"+kind, body)
            put(skill.lower(), body, skill)
            forge_lines.append(f"{skill}: Bukijutsu {level}; other classes {level+75} (Satin only).")
            continue
        body = (f"Syntax: {verb} " + ("[slot] " if kind == "armor" else "") +
                "<custom name>\n\n" + f"Skill: {skill}. Bukijutsu level {level}; other classes level {level+75}. "
                "Learn and practice the skill first. The first eligible matching pair in inventory order is consumed on success. "
                + ("Armor uses fabric; non-Bukijutsu may use Satin only. " if kind == "armor" else "Weapons use ingots; non-Bukijutsu may use Iron only. ") +
                "Legacy CRAFT syntax has the same requirements. "
                "Proficiency determines workmanship. See HELP CRAFTING QUALITY and HELP CRAFTING RECIPES.")
        put("make"+kind, body)
        put(skill.lower(), body, skill)
        forge_lines.append(f"{skill}: Bukijutsu {level}; other classes {level+75}.")
    for kind, (skill, level) in data_crafting.MEDICAL_SKILLS.items():
        verb = "make " + kind
        body = (f"Syntax: {verb} <level>\n\nSkill: {skill}. Bukijutsu level {level} only. "
                "Learn and practice with a teacher first. Each successful craft consumes one Medicinal Herbs and trains this skill. "
                "Choose a pill level from 1 to your character level (maximum 250). "
                "Legacy CRAFT PILL syntax uses the same skill checks. "
                + ("Medicinal Pills restore 100 + six times pill level to Health, Chakra and Stamina over 30 seconds, including in combat."
                   if kind == "pill" else "Antidote Pills cure poison only and may be used during combat."))
        put("make"+kind, body)
        put(skill.lower(), body, skill)
        forge_lines.append(f"{skill}: Bukijutsu {level} only.")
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
        if key in {"medicinal pill", "antidote pill", "medicinal herbs"}:
            body = body.replace("craft pill medicine <level>", "make pill <level>").replace("craft pill antidote <level>", "make antidote <level>")
            body = body.replace("CRAFT PILL MEDICINE <level>", "make pill <level>").replace("CRAFT PILL ANTIDOTE <level>", "make antidote <level>")
            body += "\n\nPractice the corresponding Make Pill or Make Antidote skill before crafting."
        if key in {"oset", "eat", "drink", "medicinal pill", "antidote pill", "medicinal herbs"}:
            body = body.replace("including during combat", "outside combat only").replace("including in combat", "outside combat only")
            body += "\n\n" + MEDICAL
        if key == "aff":
            body += "\n\nRoom-bound barriers have no timer, and maintained toggles remain active until removed or their upkeep fails. Use HELP RECOVERY to understand recovery and treatment."
        if key == "jutsu shortcuts":
            body = body.replace("Existing full names and older shortcuts still work.", "Full names and current shortcuts work. Heat Needle uses HNEEDLE; HEAL is the recovery command.")
        if key in {"fish", "mine", "chop", "cook", "farm", "gemcut", "oset", "examine", "equipment", "inventory", "durability"}:
            body = body.replace("breaks after 250 uses by default", "breaks permanently after 250 uses by default").replace("break after 250 uses", "reach zero after 250 uses").replace("before each copy of a job tool breaks", "before each copy of a job tool reaches zero durability")
            body += "\n\nAt zero durability, durable gear is permanently destroyed; repair before zero. See HELP REPAIR."
        if key in {"examine", "loot", "equipment", "inventory", "enchantments", "durability"}:
            body += "\n\nDropped equipment may carry one persistent bonus (HELP LOOT BONUSES). New weapon/armor gem inlays are suspended; existing gear is preserved."
        if key in {"combat", "attack", "perform", "jutsu", "jutsu all", "skills", "classes", "ninjutsu", "taijutsu", "genjutsu", "bukijutsu"}:
            body += "\n\nOrdinary PvE is melee-first. Active casts are advantages, not requirements; see HELP MELEE COMBAT. Active casts execute in sequence, with an unlimited FIFO queue. See HELP JUTSU COOLDOWNS and HELP AREA ATTACKS."
        if key == "genjutsu":
            body += ("\n\nOrdinary Genjutsu penalties and disables last at least three times the recast delay unless released or resisted. "
                     "Kai clears ordinary illusions. Willpower can break them early, except sustained Jubaku Satsu after it lands."
                     "\nStack up to three copies per accuracy or damage penalty. Frightened and Weakened together cut outgoing damage "
                     "by 65% at one stack each. Add an accuracy illusion such as Oboro Bunshin to reach 90%. "
                     "Use AFF to check your current penalty. Stuns do not stack.")
        if key in {"ninjutsu", "genjutsu"}:
            body += "\nLevel 35 also unlocks the class's healing channel, usable in combat; see HELP HEAL."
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
        if key.startswith("job "):
            job = key[4:]
            bonus = jobs.JOB_STAT_BONUS.get(job)
            body = f"{job.title()} is a separate profession, capped at level {jobs.MAX_JOB_LEVEL}. Use JOBS to see progress."
            if bonus:
                body += f"\nEach gained level contributes its level number x {bonus[3]} to {bonus[2]}; bonuses are cumulative."
            body += "\nUse the appropriate activity and tool. Profession XP is separate from ninja level."
            import job_help
            guide = job_help.guide(job)
            if guide:
                body += "\n\n" + guide
                p["keywords"] = list(dict.fromkeys([*p["keywords"], job]))
            if job == "farming":
                body += "\nBuy specific seeds, plant with a held hoe and harvest after real-time growth. See HELP FARM and HELP CROPS."
            if job == "gemcutter":
                body += "\nExisting raw gems remain cuttable; new mining gem drops are disabled."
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
        if key == "bijuu":
            body += "\n\nWild releases: Once per real day, an unsealed Tailed Beast has a chance to appear on mainland roads, Turtle Island or Tengu Island. Watch for the global announcement. Only one beast can roam at a time. It disappears after two hours if unresolved."
        if key == "promotion":
            body += "\n\nChuunin: enter without scrolls; obtain both Heaven and Earth from regional hostile enemies, submit every scroll and win the final shadow battle. HELP CHUUNIN EXAM."
        if key == "rank chunin":
            body += "\nSee HELP SPECIAL JOUNIN EXAM for your next promotion."
        if key in {"rank special jonin", "rank jonin"}:
            body += "\nSee HELP JOUNIN EXAM for all five Grand Jounin stages."
        if key == "rank genin":
            body += "\n\nSee HELP CHUUNIN EXAM for the dangerous scroll trial and final battle."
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
                facts.append(f"Base effect chance: {art['effect_chance_pct']}% ({art['effect'].replace('_', ' ')}).")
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
