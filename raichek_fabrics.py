"""Persistent public Bamboo Village textile merchant."""
from copy import deepcopy
from dataclasses import asdict

MARKER = "raichek_fabrics_v1"
ROOM = 24522
MOB = 24771

def stock(objects):
    import data_crafting
    result = []
    for info in data_crafting.FABRICS.values():
        matches = [v for v, obj in objects.items()
                   if obj.get("item_type") == "material"
                   and obj.get("short_desc", "").casefold() == info["name"].casefold()]
        if matches:
            result.append(info["vnum"] if info["vnum"] in matches else min(matches))
    return result

def plan(state, registry, custom, spawns):
    from world import Room, OPPOSITE_DIRECTION
    import combat
    state, registry, custom, spawns = map(deepcopy, (state,registry,custom,spawns))
    meta = state.get("country_expansion_v1", {})
    if not meta or meta.get(MARKER):
        return (state,registry,custom,spawns), False
    rooms = state["rooms"]
    area = next((a for a in registry.values() if a.get("vnum_start")==20501
                 and a.get("vnum_end")==30500), None)
    if not area or not meta.get("civilian_towns_15_592"):
        return (state,registry,custom,spawns), False
    if str(ROOM) in rooms or any(str(MOB) in data.get("mobs", {}) for data in (state,custom)):
        raise ValueError("Raichek room or mobile VNUM occupied")
    points = spawns.setdefault("points", {})
    if any(p.get("kind")=="mob" and p.get("vnum")==MOB for p in points.values()):
        raise ValueError("Raichek spawn VNUM occupied")
    anchor, direction = next(((v,d) for v in (24502,24503,24507,24517,24519)
                              if str(v) in rooms
                              for d in ("north","east","south","west")
                              if not any(d in rooms[str(v)].get(field,{})
                                         for field in ("exits","exit_flags","exit_door_open",
                                                       "exit_key_item","exit_passcode"))), (None,None))
    if anchor is None:
        raise ValueError("No free Bamboo market shop entrance")
    r = Room(ROOM,"Bamboo Village - Raichek's Fabric Shop",
             "Bolts of satin and canvas rest beside hides of leather and bundles of reinforced Kevlar. Raichek supplies tailors and backpack makers.",
             sector="inside",flags=["safe","no_wander"],safe=True)
    r.exits[OPPOSITE_DIRECTION[direction]] = anchor
    rooms[str(ROOM)] = asdict(r)
    rooms[str(anchor)]["exits"][direction] = ROOM
    rooms[str(anchor)]["description"] += f" A sign points {direction} toward Raichek's Fabric Shop."
    t = combat.default_template(MOB,"Raichek")
    t.update(level=1,auto_balance=False,hit_dice="1d1+9999",damage_dice="0d1+0",
             act_flags=["Npc","Sentinel","Immortal","Shopkeeper","ShopGeneral"],
             respawns=True,experience_reward=0,ryo_reward=0,gold=0,raichek_fabrics=True,
             shop_items=[],description="Raichek, a textile merchant, sells satin, canvas, leather and Kevlar.")
    for data in (state,custom):
        data.setdefault("mobs",{})[str(MOB)] = deepcopy(t)
    points[f"mob:{MOB}:{ROOM}"] = dict(kind="mob",vnum=MOB,room_vnum=ROOM,total_cap=1,per_period_cap=1)
    group = meta["groups"]["mainland"]
    group["allowed"] = sorted(set(group["allowed"]) | {ROOM})
    group["targets"][str(ROOM)] = "Raichek's Fabric Shop"
    meta["signs"][str(anchor)] = "mainland"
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
    backup = Path(tempfile.mkdtemp(prefix="before-raichek-fabrics-",dir=root))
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
