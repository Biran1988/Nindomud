"""Ensure a permanent postal NPC in every installed village, without replacing builder data."""
from data_villages import VILLAGES


def village_for_room(vnum):
    for key, info in VILLAGES.items():
        start = info["starting_room_vnum"]
        if start <= vnum <= info.get("area_end_vnum", start + 2499):
            return key
    return None


def is_mailman(mob):
    return mob.health > 0 and "mailman" in mob.name.casefold()


def ensure_all():
    import combat
    import spawn_points
    import world
    points = spawn_points.list_spawn_points()
    result = {}
    for key, info in VILLAGES.items():
        start = info["starting_room_vnum"]
        if info.get("retired_at_creation") and not world.WORLD.get(start):
            continue
        rooms = [r for r in world.WORLD.rooms.values()
                 if village_for_room(r.vnum) == key and r.enabled
                 and not r.apartment and not r.player_shop]
        if not rooms:
            continue
        existing = next(((r, m) for r in rooms for m in combat.mobs_in_room(r.vnum)
                         if is_mailman(m)), None)
        if existing:
            room, mob = existing
            vnum = mob.template_vnum
            template = combat.MOB_TEMPLATES[vnum]
            template["respawns"] = True
            mob.respawns = True
            if not any(p["kind"] == "mob" and p["vnum"] == vnum
                       and p["room_vnum"] == room.vnum for p in points):
                # add_spawn_point spawns immediately; persist directly to avoid a duplicate.
                import storage
                state = storage.load_spawn_points()
                state.setdefault("points", {})[f"mob:{vnum}:{room.vnum}"] = {
                    "kind": "mob", "vnum": vnum, "room_vnum": room.vnum}
                storage.save_spawn_points(state)
                spawn_points._save_template_snapshot("mob", vnum)
            result[key] = (vnum, room.vnum)
            continue
        # Prefer an existing post office, then a safe public market or street.
        def score(r):
            name = r.name.casefold()
            return (0 if "post office" in name or "mail office" in name else
                    1 if r.safe and ("market" in name or "main street" in name) else
                    2 if r.vnum == start else 3, r.vnum)
        room = min(rooms, key=score)
        end = info.get("area_end_vnum", start + 2499)
        vnum = next((n for n in range(end, start - 1, -1)
                     if n not in combat.MOB_TEMPLATES), None)
        if vnum is None:
            print("[Postal services] No free mob VNUM in", key)
            continue
        name = "a " + info["village_name"] + " mailman"
        template = combat.default_template(vnum, name)
        template.update(level=1, act_flags=["Npc", "Sentinel"], respawns=True,
                        enabled=True, experience_reward=0, ryo_reward=0, gold=0,
                        loot_items=[], auto_balance=False)
        combat.MOB_TEMPLATES[vnum] = template
        error = spawn_points.add_spawn_point("mob", vnum, room.vnum)
        if error:
            print("[Postal services]", key, error)
            continue
        result[key] = (vnum, room.vnum)
    return result
