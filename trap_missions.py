"""Runtime-isolated mainland trap clearance and three-wave defense assignments."""
import random
import time
import uuid

LIVE = {}
WAVES = 3
RANKS = ("D-Rank", "C-Rank", "B-Rank", "A-Rank", "S-Rank")


def active(player):
    return next((e for e in getattr(player, "active_missions", ())
                 if e.get("dynamic", {}).get("mission_type") in ("trap_clearance", "trap_defense")), None)


def request(session, rank, kind):
    import missions
    import infiltration_missions
    import escort_missions
    player = session.player
    if (active(player) or infiltration_missions.active(player) or escort_missions.active(player)
            or getattr(session, "combat_target", None) or getattr(session, "pvp_target", None)):
        return "Finish your current field mission or fight first."
    roads = infiltration_missions.road_rooms()
    start = player.room_vnum
    if start not in roads:
        return "Trap assignments begin on the mainland roads."
    targets = []
    current = start
    for _ in range(1 if kind == "trap_defense" else 2 + RANKS.index(rank)):
        choices = infiltration_missions.nearby(roads, current, {start, *targets})
        if not choices:
            return "No reachable mainland trap location."
        current = random.choice(choices)
        targets.append(current)
    _, _, minimum, _, xp, ryo, mp, cooldown = missions._HIGHER_RANK_BY_NAME[rank]
    if player.level < minimum:
        return "You are not high enough level for this assignment."
    mid = f"dynamic_{rank}_{kind}_{uuid.uuid4().hex}"
    defense = kind == "trap_defense"
    mission = dict(mission_id=mid, rank=rank, mission_type=kind,
                   title="Trap Defense" if defense else "Road Clearance",
                   description="Prepare a position and defeat three waves." if defense else "Disable hostile mission traps.",
                   target_count=WAVES if defense else len(targets),
                   checkpoints=targets, reward_xp=xp, reward_ryo=ryo,
                   reward_mission_points=mp, cooldown_seconds=cooldown)
    entry = dict(mission_id=mid, dynamic=mission, progress=0,
                 expires_at=time.time()+missions.MISSION_DURATION_SECONDS,
                 planted=0, started=False)
    player.active_missions.append(entry)
    return "Mission requested: " + mission["title"] + ". " + status(entry)


def status(entry):
    m = entry["dynamic"]
    if m["mission_type"] == "trap_defense":
        return (f"Defend VNUM {m['checkpoints'][0]}. "
                f"Mission explosive tags planted: {entry['planted']}/3. "
                f"Waves defeated: {entry['progress']}/{WAVES}. "
                "Use TRAP PLACE EXPLOSIVE at the designated room. Mission supplies are provided.")
    return f"Reach VNUM {m['checkpoints'][entry['progress']]} and use TRAP DISABLE."


def cleanup(mid):
    import combat
    for mob in LIVE.pop(mid, []):
        mob.respawns = False
        combat.remove_mob(mob)


def fail(session, reason):
    import storage
    entry = active(session.player)
    if entry is None:
        return
    cleanup(entry["mission_id"])
    session.player.active_missions.remove(entry)
    session.send(f"&RMission failed: {reason}. No rewards given.&x")
    storage.save_player(session.player)


def finish(session, entry):
    import missions
    import storage
    cleanup(entry["mission_id"])
    for line in missions._complete_mission(session.player, entry["dynamic"], entry):
        session.send(line)
    storage.save_player(session.player)


def spawn_wave(session, entry):
    import combat
    import escort_missions
    index = RANKS.index(entry["dynamic"]["rank"])
    number = entry["progress"] + 1
    level = min(250, session.player.level + (2, 6, 21, 41, 71)[index] + number-1)
    wave = []
    LIVE[entry["mission_id"]] = wave
    session.send(f"&REnemy wave {number}/{WAVES} advances!&x")
    for i in range(number + (index >= 3)):
        mob = escort_missions._mob(session.player, entry, "a raiding shinobi", level)
        # Keep owner isolation while routing deaths to this mission.
        mob.trap_mission_id = entry["mission_id"]
        wave.append(mob)
        if i == 0:
            damage = min(mob.health-1, max(1, mob.max_health//5))
            mob.health -= damage
            session.send(f"&YYour prepared trap catches a raider for {damage} damage!&x")
        combat.start_attack(session, mob, focus=(i == 0))


def place(session, tag):
    import storage
    entry = active(session.player)
    if not entry or entry["dynamic"]["mission_type"] != "trap_defense":
        return False
    if session.player.room_vnum != entry["dynamic"]["checkpoints"][0]:
        return False
    if time.time() >= entry["expires_at"]:
        fail(session, "time expired")
        return True
    if entry["started"]:
        session.send("Your defensive traps are already prepared.")
        return True
    if tag != "explosive":
        session.send("Use TRAP PLACE EXPLOSIVE for the supplied mission tags.")
        return True
    if getattr(session, "combat_target", None) or getattr(session, "pvp_target", None):
        session.send("Clear combat before preparing your position.")
        return True
    entry["planted"] += 1
    session.send(f"&GYou place a mission trap ({entry['planted']}/3).&x")
    if entry["planted"] == 3:
        entry["started"] = True
        spawn_wave(session, entry)
    storage.save_player(session.player)
    return True


def disarm(session):
    import storage
    entry = active(session.player)
    if not entry or entry["dynamic"]["mission_type"] != "trap_clearance":
        return False
    if time.time() >= entry["expires_at"]:
        fail(session, "time expired")
        return True
    if session.player.room_vnum != entry["dynamic"]["checkpoints"][entry["progress"]]:
        return False
    if getattr(session, "combat_target", None) or getattr(session, "pvp_target", None):
        session.send("Clear combat before disabling the mission trap.")
        return True
    entry["progress"] += 1
    session.send("&GYou disable the hostile mission trap.&x")
    if entry["progress"] == entry["dynamic"]["target_count"]:
        finish(session, entry)
    else:
        session.send(status(entry))
        storage.save_player(session.player)
    return True


def defeated(session, mob):
    import combat
    from session import ACTIVE_SESSIONS
    mid = getattr(mob, "trap_mission_id", None)
    if not mid:
        return False
    owner = next((s for s in ACTIVE_SESSIONS if s.player and s.player.name.casefold() == mob.escort_owner), None)
    wave = LIVE.get(mid, [])
    mob.health = 0
    combat.remove_mob(mob)
    combat.disengage_mob(session, mob)
    if not owner:
        cleanup(mid)
        return True
    entry = active(owner.player)
    if not entry or entry["mission_id"] != mid:
        cleanup(mid)
        return True
    if time.time() >= entry["expires_at"]:
        fail(owner, "time expired")
    elif not any(m.health > 0 for m in wave):
        entry["progress"] += 1
        owner.send(f"&GWave {entry['progress']}/{WAVES} defeated.&x")
        if entry["progress"] == WAVES:
            finish(owner, entry)
        else:
            # Next pulse starts a new wave after death processing finishes.
            entry["next_wave_at"] = time.time() + 5
            import storage
            storage.save_player(owner.player)
    return True


def tick(session):
    entry = active(session.player)
    if not entry:
        return
    if entry["dynamic"]["mission_type"] != "trap_defense" or not entry["started"]:
        return
    if (entry["mission_id"] not in LIVE or session.player.health <= 0
            or session.player.room_vnum != entry["dynamic"]["checkpoints"][0]):
        fail(session, "position abandoned or defense interrupted")
        return
    due = entry.get("next_wave_at")
    if due and time.time() >= due:
        entry.pop("next_wave_at", None)
        spawn_wave(session, entry)


def reap(sessions):
    ids = {e["mission_id"] for s in sessions if getattr(s, "player", None)
           for e in s.player.active_missions}
    for mid in list(LIVE):
        if mid not in ids:
            cleanup(mid)
