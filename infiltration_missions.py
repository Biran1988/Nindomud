"""Mainland-road stealth checkpoints using existing concealment and patrols."""
from collections import deque
import random
import time
import uuid

COUNTS = {"D-Rank": 2, "C-Rank": 3, "B-Rank": 5, "A-Rank": 7, "S-Rank": 10}
SKILLS = ("Camouflage", "Silent Movement")


def active(player):
    return next((e for e in getattr(player, "active_missions", [])
                 if e.get("dynamic", {}).get("mission_type") == "infiltration"), None)


def road_rooms():
    import mainland_roads
    import world
    planned, _ = mainland_roads.build_rooms()
    return {v: r for v, p in planned.items()
            if (r := world.WORLD.get(v)) is not None and r.enabled
            and r.name == p.name and not r.safe and not r.apartment and not r.player_shop}


def nearby(rooms, start, excluded):
    """Pick reachable road-only checkpoints a few walking steps apart."""
    visited = {start}
    queue = deque([(start, 0)])
    candidates = []
    while queue:
        v, depth = queue.popleft()
        if 5 <= depth <= 15 and v not in excluded:
            candidates.append(v)
        if depth == 15:
            continue
        for direction, dest in rooms[v].exits.items():
            if (dest in rooms and dest not in visited
                    and not {"locked", "hidden"}.intersection(rooms[v].exit_flags.get(direction, ()))):
                visited.add(dest)
                queue.append((dest, depth + 1))
    return candidates


def request(session, rank):
    import missions
    import skill_training
    import escort_missions
    player = session.player
    if active(player) or escort_missions.active(player):
        return "Finish your current escort or infiltration first."
    if (getattr(session, "combat_target", None) or getattr(session, "pvp_target", None)
            or getattr(player, "in_chunin_exam", False)
            or getattr(session, "controlled_clone", None)):
        return "You cannot begin infiltration right now."
    if (player.level < 15 or any(s not in getattr(player, "learned_skills", ())
            or skill_training.needs_first_practice(player, s) for s in SKILLS)):
        return "Infiltration requires learned and practiced Camouflage and Silent Movement."
    definition = missions._HIGHER_RANK_BY_NAME[rank]
    _, _, minimum, _, xp, ryo, mp, cooldown = definition
    if player.level < minimum:
        return f"You must be level {minimum} for this mission."
    rooms = road_rooms()
    start = player.room_vnum
    if start not in rooms:
        return "Infiltration assignments begin on the mainland roads."
    targets = []
    current = start
    for _ in range(COUNTS[rank]):
        choices = nearby(rooms, current, {start, *targets})
        if not choices:
            return "No connected mainland road checkpoint sequence is available."
        current = random.choice(choices)
        targets.append(current)
    mid = f"dynamic_{rank}_infiltration_{uuid.uuid4().hex}"
    mission = dict(mission_id=mid, rank=rank, mission_type="infiltration",
                   title="Infiltration: Behind Enemy Lines",
                   description="Reach each mainland road checkpoint undetected.",
                   target_count=len(targets), checkpoints=targets,
                   reward_xp=xp, reward_ryo=ryo, reward_mission_points=mp,
                   cooldown_seconds=cooldown)
    entry = dict(mission_id=mid, dynamic=mission, progress=0,
                 expires_at=time.time()+missions.MISSION_DURATION_SECONDS,
                 last_room=start, started=False, checked_mobs=[])
    player.active_missions.append(entry)
    return ("Mission requested: " + mission["title"] + f" ({rank}). "
            "Use Camouflage and Silent Movement before walking. "
            "Remain on mainland roads; detection or combat fails the mission. "
            "You have 30 minutes. " + next_checkpoint(entry))


def next_checkpoint(entry):
    mission = entry["dynamic"]
    i = entry["progress"]
    return (f"Checkpoint {i+1}/{mission['target_count']}: VNUM {mission['checkpoints'][i]}"
            if i < mission["target_count"] else "All checkpoints reached.")


def fail(session, reason):
    import storage
    entry = active(session.player)
    if not entry:
        return
    session.player.active_missions.remove(entry)
    session.send(f"&RMission failed: Infiltration ({reason}). No rewards were given.&x")
    storage.save_player(session.player)


def concealed(player):
    import general_skills
    return (general_skills.active(player, "camouflage")
            and general_skills.active(player, "silent_movement"))


def detection_chance(player, mob):
    """A single roll per encounter, not per server pulse."""
    mastery = getattr(player, "skill_proficiencies", {})
    skill = sum(max(0, min(100, mastery.get(s, 0))) for s in SKILLS) / 2
    gap = max(0, mob.level - player.level)
    return max(1, min(75, int(35 - skill * .34 + gap * .4)))


def check_patrols(session, entry):
    import combat
    import mob_aggression
    import world
    player = session.player
    room = world.WORLD.get(player.room_vnum)
    checked = entry.setdefault("checked_mobs", [])
    for mob in list(combat.mobs_in_room(player.room_vnum)):
        template = combat.MOB_TEMPLATES.get(mob.template_vnum, {})
        if (mob.instance_id in checked or not mob_aggression._valid_attacker(mob, room)
                or not mob_aggression.targets_player(template, player, mob.level)):
            continue
        checked.append(mob.instance_id)
        if not concealed(player) or random.randint(1, 100) <= detection_chance(player, mob):
            fail(session, f"detected by {mob.name}")
            combat.start_attack(session, mob)
            session.send(f"&R{mob.name.capitalize()} spots you and attacks!&x")
            return False
    return True


def after_walk(session, old_room):
    import world
    import missions
    import storage
    player = session.player
    entry = active(player)
    if not entry:
        return
    if (time.time() >= entry["expires_at"] or old_room != entry["last_room"]
            or player.room_vnum not in road_rooms()):
        fail(session, "left the mainland route, used a shortcut or ran out of time")
        return
    entry["started"] = True
    entry["last_room"] = player.room_vnum
    entry["checked_mobs"] = []
    if not concealed(player):
        fail(session, "Camouflage and Silent Movement must remain active")
        return
    if getattr(session, "combat_target", None) or getattr(session, "pvp_target", None):
        fail(session, "combat")
        return
    if not check_patrols(session, entry):
        return
    mission = entry["dynamic"]
    if player.room_vnum == mission["checkpoints"][entry["progress"]]:
        entry["progress"] += 1
        session.send("&GCheckpoint reached undetected.&x")
        if entry["progress"] == mission["target_count"]:
            for line in missions._complete_mission(player, mission, entry):
                session.send(line)
        else:
            session.send(next_checkpoint(entry))
    storage.save_player(player)


def tick(session):
    player = session.player
    entry = active(player)
    if not entry:
        return
    if (player.room_vnum != entry["last_room"] or player.health <= 0
            or getattr(session, "controlled_clone", None)
            or getattr(session, "combat_target", None) or getattr(session, "pvp_target", None)):
        fail(session, "combat, defeat or unauthorized movement")
        return
    if entry.get("started") and not concealed(player):
        fail(session, "your concealment ended")
        return
    if entry.get("started"):
        check_patrols(session, entry)
