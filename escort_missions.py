"""Live NPC escort missions; no persistent world edits or respawns."""
from collections import deque
import random
import time
import uuid

# mission id -> live escort and current wave; player entries hold route/progress.
_LIVE = {}
RANKS = ("D-Rank", "C-Rank", "B-Rank", "A-Rank", "S-Rank")
CLIENTS = ("a civilian traveler", "a traveling merchant", "a traveling medic",
           "a village messenger", "a diplomatic representative")
FOES = ("a roadside bandit", "a masked ambusher", "a rogue shinobi",
        "a rogue ninja captain", "an elite rogue shinobi")


def active(player):
    return next((e for e in player.active_missions
                 if e.get("dynamic", {}).get("mission_type") == "escort"), None)


def routes(session):
    import world
    import combat
    import village_diplomacy
    rooms = world.WORLD.rooms
    start = session.player.room_vnum
    if start not in rooms:
        return []
    # Find actual connected destinations; never route across locked doors,
    # private homes, hostile borders, or arbitrary boat/teleport links.
    parent = {start: None}
    distance = {start: 0}
    pending = deque([start])
    results = []
    access = {}
    while pending:
        current = pending.popleft()
        room = rooms[current]
        depth = distance[current]
        if depth >= 4:
            name = room.name.casefold()
            mailman = next((m for m in combat.mobs_in_room(current)
                            if m.health > 0 and "mailman" in m.name.casefold()
                            and not getattr(m, "escort_mission_id", None)), None)
            inn = "inn" in name.split() and ("lobby" in name or "reception" in name
                  or "porch" in name or name.endswith("inn"))
            if inn or mailman:
                path = [current]
                while parent[path[-1]] is not None:
                    path.append(parent[path[-1]])
                path.reverse()
                spots = [i for i in range(1, len(path)-1) if not rooms[path[i]].safe]
                if spots:
                    results.append((path, mailman, spots))
        if depth >= 80:
            continue
        for direction, target in room.exits.items():
            dest = rooms.get(target)
            if (target in parent or dest is None or not dest.enabled
                    or dest.apartment or dest.player_shop
                    or "locked" in room.exit_flags.get(direction, ())
                    or "hidden" in room.exit_flags.get(direction, ())):
                continue
            village = village_diplomacy.village_at(target)
            if village not in access:
                access[village] = not village_diplomacy.entry_denial(session, target)
            if not access[village]:
                continue
            parent[target] = current
            distance[target] = depth + 1
            pending.append(target)
    return results


def _mob(player, entry, name, level, client=False):
    import combat
    import mob_balance
    # A negative runtime-only identity cannot collide with builder vnums.
    ident = next(combat._id_counter)
    hp = max(1, mob_balance.hp_for_level(level))
    dice = "0d1+0" if client else mob_balance.damage_dice_for_level(level)
    hit = 0 if client else mob_balance.hit_roll_for_level(level)
    strength, dexterity = combat.derive_mob_combat_attributes(hit, dice)
    mob = combat.Mob(instance_id=ident, template_vnum=-ident, name=name,
                     level=level, health=hp, max_health=hp,
                     room_vnum=player.room_vnum, experience_reward=0,
                     ryo_reward=0, damage_dice=dice, hit_roll=hit,
                     strength=strength, dexterity=dexterity, respawns=False,
                     attacks=1 if client else combat.mob_attacks_at_level(level))
    mob.escort_mission_id = entry["mission_id"]
    mob.escort_owner = player.name.casefold()
    mob.escort_client = client
    combat.MOBS_BY_ROOM.setdefault(mob.room_vnum, []).append(mob)
    return mob


def request(session, rank):
    import missions
    import world
    player = session.player
    rank = rank.strip().lower().removesuffix("-rank").upper() + "-Rank"
    definition = missions._HIGHER_RANK_BY_NAME.get(rank)
    if not definition:
        return "Choose an escort rank: D, C, B, A or S."
    import infiltration_missions
    if active(player) or infiltration_missions.active(player):
        return "Finish your current escort or infiltration first."
    if (getattr(session, "combat_target", None) is not None or getattr(session, "pvp_target", None) is not None
            or getattr(player, "in_chunin_exam", False)
            or getattr(player, "in_genin_exam", False)):
        return "Finish your fight or exam before accepting an escort."
    _, _, minimum, _, xp, ryo, mp, cooldown = definition
    if player.level < minimum:
        return f"You must be level {minimum} for a {rank} escort."
    key = "escort_" + rank
    remaining = missions.cooldown_remaining(player, key)
    if remaining:
        return f"Escort missions are on cooldown for {missions._format_duration(remaining)}."
    choices = routes(session)
    if not choices:
        return "No reachable inn or mailman with a dangerous walking route is available from here."
    index = RANKS.index(rank)
    # At least one encounter; higher ranks add waves and stronger opponents.
    suitable = [c for c in choices if len(c[2]) >= index + 1] or choices
    path, recipient, spots = random.choice(suitable)
    checkpoints = sorted(random.sample(spots, min(len(spots), index+1)))
    variant = random.choices(("standard", "pursuit", "betrayal"), weights=(60, 25, 15), k=1)[0]
    twist_at = random.choice(checkpoints)
    destination = world.WORLD.get(path[-1])
    client_name = "a village messenger" if recipient else CLIENTS[index]
    mission_id = f"dynamic_{rank}_escort_{uuid.uuid4().hex}"
    mission = dict(mission_id=mission_id, rank=rank, mission_type="escort",
                   title="Escort: " + client_name, target_count=len(path)-1,
                   description=f"Escort {client_name} to {destination.name}" +
                               (f" and meet {recipient.name}." if recipient else "."),
                   reward_xp=xp, reward_ryo=ryo, reward_mission_points=mp,
                   cooldown_seconds=cooldown, route=path,
                   checkpoints=checkpoints, client_name=client_name,
                   variant=variant, twist_at=twist_at,
                   delivery_mob_template=recipient.template_vnum if recipient else None,
                   delivery_mob_name=recipient.name if recipient else None,
                   destination_name=destination.name)
    entry = dict(mission_id=mission_id, progress=0, dynamic=mission,
                 expires_at=time.time()+missions.MISSION_DURATION_SECONDS)
    player.active_missions.append(entry)
    player.mission_cooldowns[key] = time.time()+cooldown
    client = _mob(player, entry, client_name, max(1, player.level), client=True)
    _LIVE[mission_id] = (client, [])
    return ("Mission requested: " + mission["title"] + ". " + mission["description"] +
            " Your client follows you. Fleeing or dying fails the mission. "
            "You have 30 minutes. " + next_step(player, entry))


def next_step(player, entry):
    import world
    route = entry["dynamic"]["route"]
    progress = entry["progress"]
    if progress >= len(route)-1:
        return "You have reached the destination."
    room = world.WORLD.get(player.room_vnum)
    direction = next((d for d, v in room.exits.items() if v == route[progress+1]), None) if room else None
    return "Next direction: " + (direction or "route unavailable") + "."


def cleanup(mission_id):
    import combat
    live = _LIVE.pop(mission_id, None)
    if live:
        client, wave = live
        for mob in [client] + wave:
            mob.respawns = False
            combat.remove_mob(mob)


def fail(session, reason):
    import storage
    player = session.player
    entry = active(player)
    if not entry:
        return
    player.active_missions.remove(entry)
    cleanup(entry["mission_id"])
    session.send(f"&RMission failed: {entry['dynamic']['title']} ({reason}). No rewards were given.&x")
    storage.save_player(player)


def before_walk(session, destination):
    entry = active(session.player)
    if not entry:
        return True
    route = entry["dynamic"]["route"]
    step = entry["progress"]
    if entry.get("betrayed"):
        session.send("Defeat the traitor before leaving.")
        return False
    if step >= len(route)-1 or destination != route[step+1]:
        session.send("Your client insists on the assigned route. " + next_step(session.player, entry))
        return False
    live = _LIVE.get(entry["mission_id"])
    if live and any(m.health > 0 for m in live[1]):
        session.send("Defeat the ambushers before continuing.")
        return False
    return True


def after_walk(session, old_room):
    import combat
    import missions
    import storage
    player = session.player
    entry = active(player)
    if not entry:
        return
    mission = entry["dynamic"]
    live = _LIVE.get(entry["mission_id"])
    step = entry["progress"] + 1
    route = mission["route"]
    if (not live or time.time() >= entry["expires_at"] or step >= len(route)
            or route[step-1] != old_room or route[step] != player.room_vnum):
        fail(session, "escort separated or expired")
        return
    client, wave = live
    if client.health <= 0 or client not in combat.mobs_in_room(old_room):
        fail(session, "client lost")
        return
    combat.MOBS_BY_ROOM[old_room].remove(client)
    client.room_vnum = player.room_vnum
    combat.MOBS_BY_ROOM.setdefault(client.room_vnum, []).append(client)
    entry["progress"] = step
    session.send(f"{client.name.capitalize()} follows you.")
    if step in mission["checkpoints"]:
        index = RANKS.index(mission["rank"])
        level = min(250, player.level + (2, 6, 21, 41, 71)[index])
        twist = mission.get("variant") if step == mission.get("twist_at") else "standard"
        if twist == "betrayal":
            entry["betrayed"] = True
            client.escort_client = False
            client.name = "a disguised rogue shinobi"
            import mob_balance
            client.level = level
            client.health = client.max_health = mob_balance.hp_for_level(level)
            client.damage_dice = mob_balance.damage_dice_for_level(level)
            client.hit_roll = mob_balance.hit_roll_for_level(level)
            client.strength, client.dexterity = combat.derive_mob_combat_attributes(client.hit_roll, client.damage_dice)
            client.attacks = combat.mob_attacks_at_level(level)
            session.send("&RYour client suddenly reveals their true identity and attacks you! Defeat the traitor!&x")
            combat.start_attack(session, client, focus=True)
            storage.save_player(player)
            return
        if twist == "pursuit":
            foe = _mob(player, entry, "a relentless rogue shinobi pursuing your client", min(250, level+5))
            wave.append(foe)
            session.send("&RA powerful pursuer intercepts your client! Defeat the enemy to continue.&x")
            combat.start_attack(session, foe, focus=False)
        for _ in range(1 + (index >= 3)):
            foe = _mob(player, entry, FOES[index], level)
            wave.append(foe)
            session.send(f"&R{foe.name.capitalize()} leaps out and attacks you!&x")
            combat.start_attack(session, foe, focus=False)
    if step == len(route)-1:
        finish(session)
    else:
        session.send(next_step(player, entry))
        storage.save_player(player)


def finish(session):
    import combat
    import missions
    import storage
    player = session.player
    entry = active(player)
    if not entry:
        return
    mission = entry["dynamic"]
    live = _LIVE.get(entry["mission_id"])
    if not live or entry["progress"] != len(mission["route"])-1:
        return
    if time.time() >= entry["expires_at"]:
        fail(session, "time expired")
        return
    if (player.room_vnum != mission["route"][-1]
            or live[0].room_vnum != player.room_vnum or live[0].health <= 0
            or any(m.health > 0 for m in live[1])):
        return
    recipient = mission["delivery_mob_template"]
    if recipient is not None and not any(
            m.template_vnum == recipient and m.health > 0
            for m in combat.mobs_in_room(player.room_vnum)):
        session.send("Wait here for the assigned mailman to return.")
        return
    cleanup(entry["mission_id"])
    for line in missions._complete_mission(player, mission, entry):
        session.send(line)
    storage.save_player(player)


def defeated(session, mob):
    """Intercept live mission NPC deaths before ordinary loot/XP processing."""
    import combat
    from session import ACTIVE_SESSIONS
    mid = getattr(mob, "escort_mission_id", None)
    if not mid:
        return False
    owner = next((s for s in ACTIVE_SESSIONS
                  if s.player and s.player.name.casefold() == mob.escort_owner), None)
    live = _LIVE.get(mid)
    if live and live[0] is mob and not mob.escort_client:
        import missions
        import storage
        entry = active(owner.player) if owner else None
        if entry and entry["mission_id"] == mid and entry.get("betrayed"):
            if time.time() >= entry["expires_at"]:
                fail(owner, "time expired")
            else:
                entry["progress"] = entry["dynamic"]["target_count"]
                cleanup(mid)
                owner.send("&GThe traitor is defeated. The threat has been eliminated.&x")
                for line in missions._complete_mission(owner.player, entry["dynamic"], entry):
                    owner.send(line)
                storage.save_player(owner.player)
        else:
            cleanup(mid)
        return True
    if mob.escort_client:
        if owner:
            fail(owner, "client killed")
        else:
            cleanup(mid)
    else:
        mob.health = 0
        combat.remove_mob(mob)
        combat.disengage_mob(session, mob)
        if owner:
            owner.send(f"&G{mob.name.capitalize()} is defeated. Protect your client and continue.&x")
    return True


def tick(session):
    import combat
    player = session.player
    entry = active(player)
    if not entry:
        return
    live = _LIVE.get(entry["mission_id"])
    if not live:
        fail(session, "escort unavailable after restart or logout")
        return
    client, _ = live
    if (player.health <= 0 or client.health <= 0
            or client.room_vnum != player.room_vnum
            or client not in combat.mobs_in_room(client.room_vnum)):
        fail(session, "client separated or defeated")
        return
    if entry["progress"] == len(entry["dynamic"]["route"])-1:
        finish(session)


def reap(sessions):
    ids = {e["mission_id"] for s in sessions if getattr(s, "player", None)
           for e in s.player.active_missions}
    for mid in list(_LIVE):
        if mid not in ids:
            cleanup(mid)
