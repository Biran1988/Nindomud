"""
Bukijutsu crafting (Section 133).

Per direct request/confirmation, replacing the old crafting.py recipe
framework entirely (it shipped with zero real recipes after an earlier
revamp stripped them out, and was never refilled): "i wanta single
skill for Bukijutsu level 25 that can use these crafting items to
craft the determined weapontype or armor based on their input
typing...like craft armor head <name> to call the item whatever they
want...or craft weapon exotic <name>....the items above are what will
be used...and i want there to be combinations to this..a yew log can
be combined with an iron ingot to make armor or any other combination
but it will take into account that each of those items have their
own..."

Confirmed design, locked in across the whole conversation:
- Exactly 8 real materials (gems, fishing, and farming materials are
  explicitly OUT of scope, confirmed directly -- gems "will come in
  later and should not be counted"). Raw ores are not directly
  usable, only their smelted ingots.
- Chakra Steel Ingot is the top-tier ingot overall, confirmed
  directly to swap places with Alloy Ingot -- both the real ryo
  price (content.py) AND the real crafting stat value here.
- Always exactly 2 materials combined, confirmed directly ("never 1
  alone and never 3+") -- their own stat values simply add together.
- `craft weapon <type> <name>` (type = one of data_weapons.
  WEAPON_TYPES) and `craft armor <slot> <name>` (slot = one of
  olc.ARMOR_WEAR_LOCATIONS) -- confirmed directly, reusing the
  game's own existing real weapon-type/armor-slot systems rather
  than inventing new categories.
- A crafted WEAPON's combined stat value applies as BOTH +hitroll
  AND +damroll at the same value (confirmed directly: "add a
  matching hitroll"). A crafted ARMOR's combined stat value applies
  as -armor_class (confirmed earlier in this same conversation,
  lower/more negative is better, matching ROM convention).
- Unlocked by EITHER Bukijutsu level 25+, OR any class at level 100+
  (confirmed directly: two genuinely separate real unlock paths to
  the same skill, not one combined gate).
"""

# Confirmed real stat values, one per material -- the ryo prices below
# are informational only (content.py is the real, live source of
# truth for actual shop prices); Chakra Steel Ingot and Alloy Ingot's
# own real prices were directly swapped in content.py to match this
# same confirmed tier order.
MATERIALS = {
    "iron ingot": {"stat_value": 5, "price_ryo": 200},
    "sturdy oak log": {"stat_value": 6, "price_ryo": 300},
    "ironwood log": {"stat_value": 8, "price_ryo": 600},
    "steel ingot": {"stat_value": 12, "price_ryo": 2000},
    "elder oak log": {"stat_value": 14, "price_ryo": 3000},
    "alloy ingot": {"stat_value": 22, "price_ryo": 20000},
    "ancient heartwood log": {"stat_value": 26, "price_ryo": 40000},
    "yew log": {"stat_value": 26, "price_ryo": 40000},
    "chakra steel ingot": {"stat_value": 30, "price_ryo": 60000},
}

# Weapons and armor now forge directly from one metal ingot; gathering
# tools keep their separate wood + ingot recipes.
EQUIPMENT_METAL_TIERS = {
    "iron": "iron ingot",
    "steel": "steel ingot",
    "chakra steel": "chakra steel ingot",
    "chakra": "chakra steel ingot",
}


def equipment_metal_material(value: str):
    """Select exactly one smelted ingot for metal armor or weapon crafting."""
    return EQUIPMENT_METAL_TIERS.get(" ".join(value.lower().strip().split()))


CRAFTING_BUKIJUTSU_MIN_LEVEL = 25  # confirmed directly: the first, real unlock path
CRAFTING_GENERAL_MIN_LEVEL = 100  # confirmed directly: the second, separate real unlock path (any class)


def can_craft(player) -> bool:
    """Whether this player currently meets EITHER real, confirmed
    unlock path -- Bukijutsu at level 25+, or any class at level 100+.
    Confirmed directly as two genuinely separate paths, not a single
    combined gate."""
    if player.primary_class == "bukijutsu" and player.level >= CRAFTING_BUKIJUTSU_MIN_LEVEL:
        return True
    return player.level >= CRAFTING_GENERAL_MIN_LEVEL


def find_material(query: str):
    """Matches query against a real material's own name -- an EXACT
    match always wins first (so plain "steel ingot" genuinely means
    Steel Ingot, not Chakra Steel Ingot); only falls back to substring
    matching (same real convention used elsewhere in this codebase,
    e.g. commands._find_object_prototype_by_name) when no exact match
    exists, preferring the LONGEST candidate among those. Caught by
    direct live testing, in 2 real stages: first, "chakra steel ingot"
    could match "steel ingot" first (a genuine substring collision);
    then, after preferring the longest candidate to fix that, plain
    "steel ingot" started incorrectly matching "chakra steel ingot"
    instead -- the exact-match-first check fixes both correctly.
    Returns the real material key (e.g. "iron ingot") or None."""
    query = query.lower()
    if query in MATERIALS:
        return query
    candidates = [name for name in MATERIALS if query in name or name in query]
    if not candidates:
        return None
    return max(candidates, key=len)


def combined_stat_value(material_a: str, material_b: str) -> int:
    """The real, confirmed combined stat value for 2 materials --
    simply their own individual stat_value fields added together,
    confirmed directly ("iron=5, yew=20 -> combined=25", the exact
    real shape this mirrors)."""
    return MATERIALS[material_a]["stat_value"] + MATERIALS[material_b]["stat_value"]


# Standardized Bukijutsu-blacksmith gathering tools. Each tool uses exactly
# one named lumber material and one smelted metal ingot (no raw ore).
# The same three recipe tiers apply to fishing rods, axes, pickaxes, hoes, cooking pots and chisels.
TOOL_RECIPES = {
    "iron": {"wood": "A Sturdy Oak Log", "ingot": "An Iron Ingot", "uses": 400,
             "price": 3300},
    "steel": {"wood": "An Ironwood Log", "ingot": "A Steel Ingot", "uses": 650,
              "price": 6500},
    "chakra": {"wood": "An Ancient Heartwood Log", "ingot": "A Chakra Steel Ingot", "uses": 1000,
               "price": 90000},
}
TOOL_KINDS = {"rod": "Fishing Rod", "axe": "Axe", "pickaxe": "Pickaxe", "hoe": "Hoe", "pot": "Cooking Pot", "chisel": "Chisel"}
TOOL_NAMES = {
    ("rod", "iron"): "An Ironbound Oak Fishing Rod",
    ("rod", "steel"): "A Steel Ironwood Fishing Rod",
    ("rod", "chakra"): "A Chakra Steel Heartwood Fishing Rod",
    ("axe", "iron"): "An Ironbound Oak Axe",
    ("axe", "steel"): "A Steel Ironwood Axe",
    ("axe", "chakra"): "A Chakra Steel Heartwood Axe",
    ("pickaxe", "iron"): "An Ironbound Oak Pickaxe",
    ("pickaxe", "steel"): "A Steel Ironwood Pickaxe",
    ("pickaxe", "chakra"): "A Chakra Steel Heartwood Pickaxe",
    ("hoe", "iron"): "An Ironbound Oak Hoe",
    ("hoe", "steel"): "A Steel Ironwood Hoe",
    ("hoe", "chakra"): "A Chakra Steel Heartwood Hoe",
    ("pot", "iron"): "An Ironbound Oak Cooking Pot",
    ("pot", "steel"): "A Steel Ironwood Cooking Pot",
    ("pot", "chakra"): "A Chakra Steel Heartwood Cooking Pot",
    ("chisel", "iron"): "An Ironbound Oak Chisel",
    ("chisel", "steel"): "A Steel Ironwood Chisel",
    ("chisel", "chakra"): "A Chakra Steel Heartwood Chisel",
}

def job_tool_name(kind: str, tier: str) -> str:
    return TOOL_NAMES[(kind, tier)]


# Craftable storage backpacks reuse the established separate container slots.
# Ingredients and class gates match the material-based forge professions.
LEGACY_BACKPACK_RECIPES = {
    "iron": {"name": "An Ironbound Oak Backpack", "capacity": 15,
             "wood": "A Sturdy Oak Log", "ingot": "An Iron Ingot", "price": 1100},
    "steel": {"name": "A Steel Ironwood Backpack", "capacity": 30,
              "wood": "An Ironwood Log", "ingot": "A Steel Ingot", "price": 6500},
    "chakra": {"name": "A Chakra Steel Heartwood Backpack", "capacity": 50,
               "wood": "An Ancient Heartwood Log", "ingot": "A Chakra Steel Ingot", "price": 90000},
}

# Dedicated forging skills. Keep the existing non-Bukijutsu unlock offset
# and metal restrictions, but each weapon family now progresses separately.
FORGE_SKILLS = {
    "armor": ("Make Armor", 25),
    "sword": ("Make Sword", 30),
    "kunai": ("Make Kunai", 35),
    "shuriken": ("Make Shuriken", 40),
    "blunt": ("Make Blunt", 45),
    "polearm": ("Make Polearm", 50),
    "exotic": ("Make Exotic", 55),
    "backpack": ("Make Backpack", 25),
}

# Medical crafting shares skill unlock/training mechanics, but stays Bukijutsu-only.
MEDICAL_SKILLS = {
    "pill": ("Make Pill", 25),
    "antidote": ("Make Antidote", 25),
}
MAKE_SKILLS = {**FORGE_SKILLS, **MEDICAL_SKILLS}


RENAMED_MAKE_SKILLS = {"Make Blunt Weapon": "Make Blunt", "Make Exotic Weapon": "Make Exotic"}

def migrate_make_skills(player):
    """Carry over old skill names, practice flags and mastery without resetting."""
    changed = False
    for field in ("learned_skills", "practiced_skills", "practice_exempt_skills"):
        values = getattr(player, field, [])
        updated = list(dict.fromkeys(RENAMED_MAKE_SKILLS.get(x,x) for x in values))
        if updated != values:
            setattr(player,field,updated)
            changed = True
    for old,new in RENAMED_MAKE_SKILLS.items():
        if old in player.skill_proficiencies:
            player.skill_proficiencies[new] = max(player.skill_proficiencies.get(new,0),
                                                  player.skill_proficiencies.pop(old))
            changed = True
        if getattr(player,"signature_move",None) == old:
            player.signature_move = new
            changed = True
    return changed

def make_command(session,args):
    kind = args[0].casefold() if args else ""
    if kind not in MAKE_SKILLS:
        session.send("Usage: make <" + "|".join(MAKE_SKILLS) + "> [arguments]")
        return
    command(session,kind,args[1:])

def forge_level(player, kind):
    return FORGE_SKILLS[kind][1] + (0 if player.primary_class == "bukijutsu" else 75)

def sync_forge_skills(player, initial=0):
    migrate_make_skills(player)
    learned = []
    for kind,(skill,_) in MAKE_SKILLS.items():
        eligible = (player.primary_class == "bukijutsu" and player.level >= MEDICAL_SKILLS[kind][1]
                    if kind in MEDICAL_SKILLS else forge_allowed(player,kind))
        if eligible and skill not in player.learned_skills:
            player.learned_skills.append(skill)
            player.skill_proficiencies.setdefault(skill, initial)
            learned.append(skill)
    return learned

def forge_allowed(player,kind):
    return player.level >= forge_level(player,kind)

def command(session,kind,args):
    import commands
    if kind == "backpack":
        commands.cmd_craft(session, ["backpack", *args])
        return
    if kind in MEDICAL_SKILLS:
        commands.cmd_craft(session, ["pill", "medicine" if kind == "pill" else "antidote", *args])
        return
    if not args:
        session.send(f"Usage: make {kind} <custom name>" + (" | make armor <slot> <custom name>" if kind=="armor" else ""))
        return
    if kind=="armor":
        import olc
        slot=args[0].lower()
        if slot in olc.ARMOR_WEAR_LOCATIONS or slot in ("ca","aura","chakra_aura") or (len(args)>1 and [x.lower() for x in args[:2]]==["chakra","aura"]):
            commands.cmd_craft(session,["armor",*args])
        else:
            commands.cmd_craft(session,["armor","body",*args])
    else:
        commands.cmd_craft(session,["weapon",kind,*args])

def ingot_kind(item):
    """Exact ingredient names only, never substring matches or named equipment."""
    name = " ".join(item.casefold().split())
    for article in ("a ", "an ", "the "):
        if name.startswith(article):
            name = name[len(article):]
            break
    return name if name in EQUIPMENT_METAL_TIERS.values() else None


def matching_ingots(player, metal):
    return [item for item in player.inventory if ingot_kind(item) == metal]


def first_equipment_metal(player):
    """Use the first displayed eligible stack with at least two ingots."""
    allowed = set(EQUIPMENT_METAL_TIERS.values()) if player.primary_class == "bukijutsu" else {"iron ingot"}
    for item in player.inventory:
        metal = ingot_kind(item)
        if metal in allowed and len(matching_ingots(player, metal)) >= 2:
            return metal
    return None


def first_recipe_tier(player, recipes, allowed=None):
    """Select the complete wood/metal recipe with its first ingredient highest."""
    allowed = set(recipes) if allowed is None else set(allowed)
    names = [item.casefold() for item in player.inventory]
    matches = []
    for tier, recipe in recipes.items():
        if tier not in allowed:
            continue
        wood, ingot = recipe["wood"].casefold(), recipe["ingot"].casefold()
        if wood in names and ingot in names:
            matches.append((min(names.index(wood), names.index(ingot)), tier))
    return min(matches)[1] if matches else None

# Tailoring materials: exactly two matching pieces for armor or a backpack.
FABRICS = {
    "satin":  {"name": "A Piece of Satin",   "stat_value": 5,  "durability": 1500,  "price_ryo": 200,   "capacity": 15, "vnum": 20983, "bag_vnum": 20987},
    "canvas": {"name": "A Piece of Canvas",  "stat_value": 12, "durability": 3000,  "price_ryo": 2000,  "capacity": 25, "vnum": 20984, "bag_vnum": 20988},
    "leather":{"name": "A Piece of Leather", "stat_value": 20, "durability": 5000,  "price_ryo": 10000, "capacity": 35, "vnum": 20985, "bag_vnum": 20989},
    "kevlar": {"name": "A Piece of Kevlar",  "stat_value": 30, "durability": 10000, "price_ryo": 60000, "capacity": 50, "vnum": 20986, "bag_vnum": 20990},
}
MATERIALS.update({key: {"stat_value": info["stat_value"], "price_ryo": info["price_ryo"]}
                  for key, info in FABRICS.items()})
BACKPACK_RECIPES = {
    key: {"name": "A " + key.title() + " Backpack", "capacity": info["capacity"],
          "material": info["name"], "price": info["price_ryo"] * 2,
          "vnum": info["bag_vnum"]}
    for key, info in FABRICS.items()
}


def fabric_kind(item):
    """Recognize only genuine fabric ingredient names, never a named piece of gear."""
    name = " ".join(item.casefold().split())
    return next((key for key, info in FABRICS.items()
                 if name in {key, info["name"].casefold()}), None)


def allowed_fabrics(player):
    return set(FABRICS) if player.primary_class == "bukijutsu" else {"satin"}


def matching_fabrics(player, material):
    return [item for item in player.inventory if fabric_kind(item) == material]


def first_fabric(player):
    allowed = allowed_fabrics(player)
    for item in player.inventory:
        material = fabric_kind(item)
        if material in allowed and len(matching_fabrics(player, material)) >= 2:
            return material
    return None


def register_textiles():
    """Register only missing prototypes; never replace builder-owned objects."""
    import olc
    available = []
    for key, info in FABRICS.items():
        vnum = info["vnum"]
        if vnum not in olc.OBJECT_TEMPLATES:
            obj = olc.default_object(vnum, info["name"])
            obj.update(item_type="material", cost=info["price_ryo"])
            olc.OBJECT_TEMPLATES[vnum] = obj
        obj = olc.OBJECT_TEMPLATES[vnum]
        if obj.get("short_desc") == info["name"] and obj.get("item_type") == "material":
            available.append(vnum)
        bag = BACKPACK_RECIPES[key]
        if bag["vnum"] not in olc.OBJECT_TEMPLATES:
            obj = olc.default_object(bag["vnum"], bag["name"])
            obj.update(item_type="container", cost=bag["price"], container_capacity=bag["capacity"],
                       description=f"A sewn backpack holding up to {bag['capacity']} stacks.")
            olc.OBJECT_TEMPLATES[bag["vnum"]] = obj
    # Migrate only known backpack prototypes, including older metal bags.
    for recipe in (*BACKPACK_RECIPES.values(), *LEGACY_BACKPACK_RECIPES.values()):
        for obj in olc.OBJECT_TEMPLATES.values():
            if (obj.get("short_desc") == recipe["name"] and obj.get("item_type") == "container"
                    and obj.get("container_capacity", 0) > 0):
                obj["wear_loc"] = "back"
    return available


def register_repair_material():
    """Copper for repairing starter tools; do not overwrite occupied VNUMs."""
    import olc
    vnum = 21075
    name = "A Copper Ingot"
    if vnum not in olc.OBJECT_TEMPLATES:
        obj = olc.default_object(vnum, name)
        obj.update(item_type="material", cost=50)
        olc.OBJECT_TEMPLATES[vnum] = obj
    obj = olc.OBJECT_TEMPLATES[vnum]
    return vnum if obj.get("short_desc") == name and obj.get("item_type") == "material" else None
