"""
Farming (Section 70) -- a gathering job on jobs.py's framework.

Farming uses copper, iron, steel and chakra-steel hoes.
All harvested crops remain single, non-tiered items and continue to
unlock through Farming job levels. Better hoes improve the odds of more
valuable crops without removing existing copper-hoe access.

Requires a hoe (bought or crafted) and standing in a plains biome.

The actual gather-attempt/fail-chance/tool-lookup logic is shared
with fishing.py/mining.py/lumberjack.py -- see gathering_job.py,
factored out since those three modules had it as an identical
copy-paste with only names/data swapped. Farming's own fail-chance
formula genuinely differs from the other three (job_level // 4 here,
not // 2, and a floor of 3 rather than 2) -- gathering_job.fail_chance
takes both as explicit parameters specifically so this real
difference stays intact rather than getting silently unified away.
Public function names here are kept exactly as they were before that
refactor (can_farm_here, tool_required_level, attempt_farm) --
commands.py calls these by name directly, so the public surface
intentionally didn't change, only the implementation behind it.
"""

import gathering_job

FARMABLE_BIOMES = {"plains"}

HOES = {
    "a copper hoe": {"required_level": 1, "tier": 0},
    "an ironbound oak hoe": {"required_level": 15, "tier": 1},
    "a steel ironwood hoe": {"required_level": 35, "tier": 2},
    "a chakra steel heartwood hoe": {"required_level": 75, "tier": 3},
}

FIND_TABLE = [
    ("a carrot", 1, 50, 5),
    ("a potato", 1, 50, 5),
    ("a tomato", 10, 30, 15),
    ("an onion", 10, 30, 15),
    ("a pumpkin", 30, 15, 40),
    ("a watermelon", 30, 15, 40),
    ("a corn", 55, 8, 100),
    ("a pepper", 80, 3, 300),
    # Rare find in ordinary farmland, using the existing Medicinal Herbs
    # item (VNUM 9809), not a new food/crop prototype.
    ("medicinal herbs", 20, 5, 35),
]

# Farm produce is edible fresh, but Cooking turns it into a more
# restorative meal. All eight normal harvests are included; Medicinal
# Herbs remain a distinct crafting/medical ingredient, not food.
# Keep these recipes together so Eating and Cooking always agree.
EDIBLE_CROPS = {
    "a carrot": {"dish": "A Cooked Carrot", "raw_stamina": 8, "cooked_stamina": 20, "sell_price": 4, "cooking_xp": 10},
    "a potato": {"dish": "A Cooked Potato", "raw_stamina": 10, "cooked_stamina": 25, "sell_price": 5, "cooking_xp": 10},
    "a tomato": {"dish": "A Cooked Tomato", "raw_stamina": 10, "cooked_stamina": 26, "sell_price": 25, "cooking_xp": 18},
    "an onion": {"dish": "A Cooked Onion", "raw_stamina": 8, "cooked_stamina": 22, "sell_price": 25, "cooking_xp": 18},
    "a pumpkin": {"dish": "A Cooked Pumpkin", "raw_stamina": 18, "cooked_stamina": 45, "sell_price": 150, "cooking_xp": 45},
    "a watermelon": {"dish": "A Cooked Watermelon", "raw_stamina": 20, "cooked_stamina": 48, "sell_price": 150, "cooking_xp": 45},
    "a corn": {"dish": "A Cooked Corn", "raw_stamina": 22, "cooked_stamina": 55, "sell_price": 1500, "cooking_xp": 100},
    "a pepper": {"dish": "A Cooked Pepper", "raw_stamina": 26, "cooked_stamina": 65, "sell_price": 15000, "cooking_xp": 250},
}

FAIL_CHANCE_BASE = 20
FAIL_CHANCE_FLOOR = 3
FAIL_CHANCE_LEVEL_DIVISOR = 4  # genuinely different from fishing/mining/lumberjack's own 2 -- preserved exactly


def can_farm_here(biome: str) -> bool:
    return gathering_job.can_gather_here(biome, FARMABLE_BIOMES)


def tool_required_level(tool_name: str):
    return gathering_job.tool_required_level(tool_name, HOES)


def attempt_farm(job_level: int, tool_name: str) -> dict:
    tool = HOES.get(tool_name.casefold())
    if tool is None:
        raise ValueError("Unknown farming hoe")
    # Keep copper-hoe resource access backward-compatible; upgraded
    # hoes improve weighted odds for higher-level crops, like other tools.
    return gathering_job.attempt_gather(
        job_level, FAIL_CHANCE_BASE, FAIL_CHANCE_FLOOR, FIND_TABLE,
        level_divisor=FAIL_CHANCE_LEVEL_DIVISOR, tier=tool["tier"],
    )


# Product, minimum job level, growth seconds, XP, seed price.
CROPS = {
    "carrot": ("A Carrot", 1, 60, 5, 1),
    "potato": ("A Potato", 1, 60, 5, 1),
    "tomato": ("A Tomato", 10, 120, 15, 5),
    "onion": ("An Onion", 10, 120, 15, 5),
    "cotton": ("A Bundle of Cotton", 15, 180, 25, 15),
    "medicinal herbs": ("Medicinal Herbs", 20, 240, 35, 30),
    "flax": ("A Bundle of Flax", 25, 300, 40, 30),
    "pumpkin": ("A Pumpkin", 30, 360, 40, 30),
    "watermelon": ("A Watermelon", 30, 360, 40, 30),
    "mulberry": ("Mulberry Leaves", 40, 480, 65, 60),
    "corn": ("A Corn", 55, 720, 100, 300),
    "pepper": ("A Pepper", 80, 1200, 300, 3000),
}
SEED_VNUMS = {"carrot":21060,"potato":21061,"tomato":21062,"onion":21063,
              "medicinal herbs":21064,"pumpkin":21065,"watermelon":21066,
              "corn":21067,"pepper":21068,"cotton":21069,"flax":21070,"mulberry":21071}
RAW_MATERIALS = {"cotton": (21072, 50), "flax": (21073, 100), "mulberry": (21074, 200)}
MAX_PLOTS = 10

def seed_name(key):
    return "Medicinal Herb Seeds" if key == "medicinal herbs" else key.title() + " Seeds"

def crop_key(query):
    name = " ".join(query.casefold().split())
    if name.endswith(" seeds"):
        name = name[:-6]
    elif name.endswith(" seed"):
        name = name[:-5]
    name = {"herb":"medicinal herbs","herbs":"medicinal herbs","medicinal herb":"medicinal herbs"}.get(name,name)
    return name if name in CROPS else None

def register_seeds():
    import olc
    stock = []
    for key, vnum in SEED_VNUMS.items():
        name = seed_name(key)
        if vnum not in olc.OBJECT_TEMPLATES:
            obj = olc.default_object(vnum,name)
            obj.update(item_type="material",cost=CROPS[key][4],description=f"One planting of {key}.")
            olc.OBJECT_TEMPLATES[vnum] = obj
        obj = olc.OBJECT_TEMPLATES[vnum]
        if obj.get("short_desc") == name and obj.get("item_type") == "material":
            stock.append(vnum)
    for key,(vnum,price) in RAW_MATERIALS.items():
        if vnum not in olc.OBJECT_TEMPLATES:
            obj=olc.default_object(vnum,CROPS[key][0])
            obj.update(item_type="material",cost=price,description="Raw agricultural textile ingredient.")
            olc.OBJECT_TEMPLATES[vnum]=obj
    return stock

def product_available(key):
    if key not in RAW_MATERIALS:
        return True
    import olc
    obj=olc.OBJECT_TEMPLATES.get(RAW_MATERIALS[key][0],{})
    return obj.get("short_desc")==CROPS[key][0] and obj.get("item_type")=="material"

def plot_lines(player, now):
    import math
    lines=[f"Your crops ({len(player.farm_plots)}/{MAX_PLOTS} plots):"]
    for i,plot in enumerate(player.farm_plots,1):
        seconds=max(0,math.ceil(plot["ready_at"]-now))
        status=f"{seconds//60}m {seconds%60}s remaining" if seconds else "Ready to harvest"
        local=" (here)" if plot["room"]==player.room_vnum else f" (room {plot['room']})"
        lines.append(f"  {i}. {plot['crop'].title()}: {status}{local}")
    if not player.farm_plots:
        lines.append("  No planted crops.")
    return lines

def crop_catalog():
    return ["Crop / required Farming level / growth time / seed:"] + [
        f"  {key.title()}: level {info[1]}, {info[2]//60} min, {seed_name(key)}"
        for key,info in CROPS.items()]


def notify_ready_plots(session, now=None):
    """Notify the connected owner once per mature plot, regardless of location.

    The marker lives on the persistent plot, so notices missed while offline
    are delivered on the next playing pulse without repeating on reconnect.
    """
    import time
    import storage

    now = time.time() if now is None else now
    player = session.player
    ready = [(number, plot) for number, plot in enumerate(player.farm_plots, 1)
             if plot["ready_at"] <= now and not plot.get("ready_notified", False)]
    if not ready:
        return

    for number, plot in ready:
        session.send(f"&G[Farming] Plot {number}: {plot['crop'].title()} is ready to be harvested!&x")
        plot["ready_notified"] = True
    storage.save_player(player)
    session.send_prompt()
