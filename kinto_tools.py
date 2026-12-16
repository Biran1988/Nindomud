"""Persistent public mainland shop for every current profession-tool tier."""
from copy import deepcopy
from dataclasses import asdict

MARKER = "kinto_tools_v1"
ROOM = 24521
MOB = 24770

def catalog():
    import fishing, mining, lumberjack, farming, cooking, gemcutter
    return [name for table in (fishing.RODS, lumberjack.AXES, mining.PICKAXES,
                                farming.HOES, cooking.POTS, gemcutter.CHISELS)
            for name in table]

def stock(objects):
    by_name = {}
    for v, obj in sorted(objects.items()):
        if obj.get("item_type") == "tool":
            by_name.setdefault(obj.get("short_desc", "").casefold(), v)
    return [by_name[name] for name in catalog() if name in by_name]

def ensure_catalog():
    """Fill only missing active tool prototypes, never overwrite another item."""
    import olc, data_crafting
    names = {name.casefold(): (name, data_crafting.TOOL_RECIPES[tier])
             for (kind, tier), name in data_crafting.TOOL_NAMES.items()}
    existing = {p.get("short_desc", "").casefold() for p in olc.OBJECT_TEMPLATES.values()
                if p.get("item_type") == "tool"}
    for name in catalog():
        if name in existing:
            continue
        v = next((v for v in range(24950,25000) if v not in olc.OBJECT_TEMPLATES), None)
        if v is None:
            raise ValueError("No free Kinto fallback tool VNUM")
        label, recipe = names.get(name, (name.capitalize(), {"price": 50, "uses": 250}))
        p = olc.default_object(v, label)
        p.update(item_type="tool", wear_loc="tool", cost=recipe["price"],
                 max_uses=recipe["uses"])
        olc.OBJECT_TEMPLATES[v] = p
        existing.add(name)

def retire_old_shops(state, custom, spawns):
    """Keep the street connections, including later shop and apartment exits."""
    changed = False
    for mob, room, merchant, old, new, description in (
        (24705, 24507, "the Bamboo tool merchant", "Basic Tool Shop",
         "Covered Walk", "A woven canopy shades the path between market stalls."),
        (24701, 24518, "the Bamboo master tool merchant", "Master Tool Merchant",
         "Market Courtyard", "Stone benches surround a small bamboo fountain."),
    ):
        record = state["rooms"].get(str(room), {})
        if record.get("name") == "Bamboo Village - " + old:
            record["name"] = "Bamboo Village - " + new
            record["description"] = description + "".join(
                " A sign points " + sign for sign in record.get("description", "").split(" A sign points ")[1:])
            changed = True
        tables = [data.get("mobs", {}) for data in (state, custom)]
        if any(str(mob) in table and table[str(mob)].get("short_desc") != merchant for table in tables):
            continue
        for table in tables:
            if table.pop(str(mob), None) is not None:
                changed = True
        points = spawns.get("points", {})
        for key, point in list(points.items()):
            if point.get("kind") == "mob" and point.get("vnum") == mob and point.get("room_vnum") == room:
                del points[key]
                changed = True
    return changed


def plan(state, registry, custom, spawns):
    from world import Room, OPPOSITE_DIRECTION
    import combat
    state, registry, custom, spawns = map(deepcopy, (state,registry,custom,spawns))
    meta = state.get("country_expansion_v1", {})
    if meta.get(MARKER):
        changed = retire_old_shops(state, custom, spawns)
        return (state,registry,custom,spawns), changed
    if not meta:
        return (state,registry,custom,spawns), False
    rooms = state["rooms"]
    area = next((a for a in registry.values() if a.get("vnum_start")==20501
                 and a.get("vnum_end")==30500), None)
    if not area or not meta.get("civilian_towns_15_592"):
        return (state,registry,custom,spawns), False
    if str(ROOM) in rooms or any(str(MOB) in data.get("mobs", {}) for data in (state,custom)):
        raise ValueError("Kinto room or mobile VNUM occupied")
    points = spawns.setdefault("points", {})
    if any(p.get("kind")=="mob" and p.get("vnum")==MOB for p in points.values()):
        raise ValueError("Kinto spawn VNUM occupied")
    anchor, direction = next(((v,d) for v in (24502,24503,24507)
                              if str(v) in rooms
                              for d in ("north","east","south","west")
                              if not any(d in rooms[str(v)].get(field,{})
                                         for field in ("exits","exit_flags","exit_door_open",
                                                       "exit_key_item","exit_passcode"))), (None,None))
    if anchor is None:
        raise ValueError("No free Bamboo market shop entrance")
    r = Room(ROOM,"Bamboo Village - Kinto's Tool Shop",
             "Rows of fishing rods, axes, pickaxes, hoes, cooking pots and chisels line the walls. Kinto supplies every tier of profession tool.",
             sector="inside",flags=["safe","no_wander"],safe=True)
    r.exits[OPPOSITE_DIRECTION[direction]] = anchor
    rooms[str(ROOM)] = asdict(r)
    rooms[str(anchor)]["exits"][direction] = ROOM
    rooms[str(anchor)]["description"] += f" A sign points {direction} toward Kinto's Tool Shop."
    t = combat.default_template(MOB,"Kinto")
    t.update(level=1,auto_balance=False,hit_dice="1d1+9999",damage_dice="0d1+0",
             act_flags=["Npc","Sentinel","Immortal","Shopkeeper","ShopGeneral"],
             respawns=True,experience_reward=0,ryo_reward=0,gold=0,kinto_tools=True,
             shop_items=[],description="Kinto, a mainland tool merchant, keeps every tier of job tool in stock.")
    for data in (state,custom):
        data.setdefault("mobs",{})[str(MOB)] = deepcopy(t)
    points[f"mob:{MOB}:{ROOM}"] = dict(kind="mob",vnum=MOB,room_vnum=ROOM,total_cap=1,per_period_cap=1)
    group = meta["groups"]["mainland"]
    group["allowed"] = sorted(set(group["allowed"]) | {ROOM})
    group["targets"][str(ROOM)] = "Kinto's Tool Shop"
    meta["signs"][str(anchor)] = "mainland"
    retire_old_shops(state, custom, spawns)
    meta[MARKER] = True
    return (state,registry,custom,spawns), True

def install_once():
    import storage, shutil, tempfile
    from pathlib import Path
    output, changed = plan(storage.load_world_state(),storage.load_areas(),
                          storage.load_custom_templates(),storage.load_spawn_points())
    if not changed:
        return False
    root = Path(storage.DATA_DIR)
    backup = Path(tempfile.mkdtemp(prefix="before-kinto-tools-",dir=root))
    files = ("world_state.json","templates.json","spawn_points.json")
    for name in files:
        if (root/name).exists():
            shutil.copy2(root/name,backup/name)
    try:
        storage.save_custom_templates(output[2])
        storage.save_spawn_points(output[3])
        storage.save_world_state(output[0])
    except BaseException:
        for name in files:
            if (backup/name).exists():
                shutil.copy2(backup/name,root/name)
            else:
                (root/name).unlink(missing_ok=True)
        raise
    return True
