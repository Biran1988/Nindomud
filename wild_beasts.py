"""One durable daily opportunity for a natural Bijuu release."""
import json
import logging
from pathlib import Path
import random
import time

import bridge_events
import storage
import tailed_beasts as beasts

DAY = 86400
ODDS = 7


def eligible(room):
    return (room and not bridge_events.blocked(room.vnum) and room.enabled and not room.safe and not room.apartment
            and not room.player_shop and not {"safe", "no_wander"}.intersection(room.flags))


def regions(rooms):
    import mainland_road_names as roads
    import turtle_island
    import tengu_island
    mainland = {v for v in roads._catalog()[0] if eligible(rooms.get(v))
                and roads.known_name(v, rooms[v].name)}
    yield mainland, 8
    for island, prefix in ((turtle_island, "Turtle Island - "), (tengu_island, "Tengu Island - ")):
        yield {v for v in range(island.BASE + 1, island.BASE + island.COUNT)
               if eligible(rooms.get(v)) and rooms[v].name.startswith(prefix)}, 1


def claim_roll(now):
    """Persist the scheduled minute and consume it before any RNG or spawning."""
    day = int(now // DAY)
    path = Path(storage.DATA_DIR) / "wild_beasts.json"
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        state = {"day": -1}
    if state["day"] < day:
        # Allow for the minute-level scheduler. Never replay missed days.
        minute = min(1438, int(now % DAY // 60))
        state = {"day": day, "due": day * DAY + 60 * random.randrange(minute, 1439),
                 "rolled": False}
        storage._atomic_write_json(str(path), state)
    if state["day"] != day or state["rolled"] or now < state["due"]:
        return False
    state["rolled"] = True
    storage._atomic_write_json(str(path), state)
    return True


def tick(sessions, broadcast, now=None):
    import combat
    import world
    try:
        if not claim_roll(time.time() if now is None else now):
            return
        if random.randrange(ODDS) or beasts.any_beast_currently_roaming(combat):
            return
        pools = [(ids, weight) for ids, weight in regions(world.WORLD.rooms) if ids]
        if not pools:
            return
        # Check both current and saved holders. Read saves only on winning rolls.
        players = [s.player for s in sessions if getattr(s, "player", None)]
        players.extend(storage.all_players())
        beast = beasts.pick_random_available_beast(players)
        if not beast:
            return
        groups, weights = zip(*pools)
        allowed = random.choices(groups, weights=weights, k=1)[0]
        mob = beasts.release_beast(beast, world, combat, room_vnum=random.choice(sorted(allowed)))
        mob.respawns = False
        mob.wild_region = frozenset(allowed)
        broadcast(beasts.announcement(beast))
        return mob
    except Exception:
        logging.exception("Natural Bijuu release skipped")
