"""Coordinate-based ocean navigation inspired by SMAUG space travel.

The ocean is NOT a grid of rooms. Boats own ONE private helm/cabin room;
ship positions and courses are persisted as scalar X/Z coordinates. Registered
ports connect that simulated ocean back to existing land rooms only at dock.
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
import tempfile
from typing import Optional

import storage
import world

OCEAN_SIZE = 20_000.0       # X and Z both span 0 through 20,000
CRUISE_SPEED = 25.0       # ocean coordinate units per second
PROGRESS_INTERVAL = 5.0  # seconds between automatic sailing reports
DETECT_RADIUS = 100.0
DOCK_RADIUS = 50.0
LAUNCH_DISTANCE = 75.0
BORDER_RETREAT = 500.0
BOAT_PRICE_RYO = 10_000
RECOVERY_PRICE = 1_000
RESALE_PERCENT = 80
RENTAL_PRICE = 500
RENTAL_SPEED = 5.0
# Named hulls are individual stock, not endlessly generated copies.
MIST_STOCK = (
    ("Mist Skiff", 10000, 25), ("Fog Runner", 14000, 30),
    ("Silver Tide", 18000, 35), ("Reed Cutter", 23000, 40),
    ("Silent Wake", 29000, 45), ("Blue Heron", 36000, 50),
    ("Stormfin", 45000, 55), ("Ghost Current", 56000, 60),
    ("Moonlit Kirin", 70000, 70), ("Mizukage's Trident", 90000, 80),
)
BOAT_VNUM_BASE = 9_000_000_000  # deliberately outside regular builder/area vnums


def boat_room_vnum(player) -> int:
    unique = f"{player.account_name.casefold()}:{player.name.casefold()}"
    if state(player).get("rental_trip"):
        unique += ":rental"
    unique = unique.encode()
    return BOAT_VNUM_BASE + int(hashlib.sha256(unique).hexdigest()[:13], 16)


def state(player) -> dict:
    """Never auto-grant ownership; handle old player saves with no boat field."""
    value = getattr(player, "boat_state", None)
    if not isinstance(value, dict):
        return {}
    rental = value.get("rental")
    boat=rental if isinstance(rental,dict) else value
    # A named berth is authoritative even for offline boats; update its
    # apparent position on access without rewriting unrelated saves.
    if str(boat.get('docked','')).casefold()=='turtle island harbor':
        try:
            port=_find_port(boat['docked'])
            if port:
                boat['x'],boat['z']=port['x'],port['z']
        except (OSError,ValueError,KeyError):
            pass
    return boat


def is_aboard(player) -> bool:
    return bool(state(player).get("owned")) and player.room_vnum == boat_room_vnum(player)


def in_boat_room(player) -> bool:
    """Detect any boat interior, not just the character's own helm."""
    room = world.WORLD.get(player.room_vnum)
    return is_aboard(player) or bool(room and "boat" in room.flags)


def _boat_occupied(session, vnum):
    """Check live (including AFK/linkdead) and offline character locations.

    Live locations override older saves. Fail closed if the saved occupancy
    cannot be checked; never relocate an occupied cabin.
    """
    from session import ACTIVE_SESSIONS
    live = {}
    for active in [*ACTIVE_SESSIONS, session]:
        player = getattr(active, "player", None)
        if player is not None:
            live[player.name.casefold()] = player.room_vnum
    if vnum in live.values():
        return True
    try:
        filenames = os.listdir(storage.PLAYERS_DIR)
    except FileNotFoundError:
        return False
    for filename in filenames:
        if not filename.endswith(".json"):
            continue
        with open(os.path.join(storage.PLAYERS_DIR, filename), encoding="utf-8") as f:
            raw = json.load(f)
        if raw["name"].casefold() not in live and raw.get("room_vnum") == vnum:
            return True
    return False


def _port_file() -> str:
    return os.path.join(storage.DATA_DIR, "ocean_ports.json")


def ports() -> list[dict]:
    """Port locations are durable staff-managed data, not area/room changes."""
    filename = _port_file()
    import ocean_expansion
    contents = []
    if os.path.isfile(filename):
        with open(filename, encoding="utf-8") as handle:
            contents = json.load(handle)
    if not isinstance(contents, list):
        raise ValueError("Invalid ocean port registry")
    result = []
    for entry in contents:
        if (not isinstance(entry, dict) or not isinstance(entry.get("name"), str)
                or not isinstance(entry.get("room_vnum"), int)
                or not isinstance(entry.get("x"), (int, float))
                or not isinstance(entry.get("z"), (int, float))
                or not 0 <= entry["x"] <= OCEAN_SIZE
                or not 0 <= entry["z"] <= OCEAN_SIZE):
            raise ValueError("Invalid ocean port entry")
        if entry.get('moving_turtle'):
            import turtle_island
            entry['x'],entry['z']=turtle_island.position(entry)
        result.append(entry)
    return result + ocean_expansion.temporary_ports()


def save_ports(entries: list[dict]) -> None:
    storage.ensure_dirs()
    filename = _port_file()
    fd, temp = tempfile.mkstemp(prefix=".ocean-ports-", dir=storage.DATA_DIR)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            # Store the center rather than the transient moving berth.
            stored=[dict(p,x=p['center_x'],z=p['center_z']) if p.get('moving_turtle') else p for p in entries if not p.get("temporary")]
            json.dump(stored, handle, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp, filename)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def _port_key(name: str) -> str:
    return " ".join(name.casefold().split())


def _find_port(name: str, entries: Optional[list[dict]] = None):
    return next((p for p in (ports() if entries is None else entries)
                 if _port_key(p["name"]) == _port_key(name)), None)


def _speed(boat):
    return float(boat.get("cruise_speed", CRUISE_SPEED))


def _name(owner, boat):
    return boat.get("name") or f"{owner}'s Boat"


def _current_port(player):
    return next((p for p in ports() if p["room_vnum"] == player.room_vnum and not p.get("temporary")), None)


def _boats(session):
    """Read only boat metadata from saves; active characters override disk."""
    records = {}
    try:
        files = os.listdir(storage.PLAYERS_DIR)
    except OSError:
        files = []
    for filename in files:
        if not filename.endswith(".json"):
            continue
        try:
            with open(os.path.join(storage.PLAYERS_DIR, filename), encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw.get("boat_state"), dict) and raw.get("name"):
                records[raw["name"].casefold()] = (raw["name"], raw["boat_state"])
        except (OSError, ValueError, AttributeError):
            continue
    from session import ACTIVE_SESSIONS
    for active in [*ACTIVE_SESSIONS, session]:
        player = getattr(active, "player", None)
        if player and isinstance(player.boat_state, dict):
            records[player.name.casefold()] = (player.name, player.boat_state)
    for owner, boat in records.values():
        if boat.get("owned"):
            yield owner, boat
        rental = boat.get("rental")
        if isinstance(rental, dict) and rental.get("owned"):
            yield owner, rental


def _docked_boats(session, port):
    return [(owner, boat) for owner, boat in _boats(session)
            if _port_key(boat.get("docked") or "") == _port_key(port["name"])]


def _stock(session, port):
    if _port_key(port["name"]) != "mist harbor":
        return [("Basic Boat", BOAT_PRICE_RYO, CRUISE_SPEED)]
    sold = {boat.get("stock_id") for _, boat in _boats(session)}
    return [row for row in MIST_STOCK if row[0] not in sold]


def _match(query, rows, name):
    key = _port_key(query)
    if not key:
        return []
    exact = [row for row in rows if _port_key(name(row)) == key]
    return exact or [row for row in rows if key in _port_key(name(row))]


def _harbor_vessels(session, port):
    """A single visible inventory for LOOK, EXAMINE and public STAT.

    Sale stock has no player owner and does not create a saved boat until
    purchased. Owned vessels are derived from their real saved berths.
    """
    rows = [( _name(owner, boat), owner, boat, None)
            for owner, boat in _docked_boats(session, port)]
    for name, price, speed in _stock(session, port):
        rows.append((name, None, {"x": port["x"], "z": port["z"],
                     "docked": port["name"], "course": None,
                     "cruise_speed": speed}, price))
    return rows


def _owner_label(owner, boat):
    if owner is None:
        return "Harbor stock"
    return "Public rental; pilot " + owner if boat.get("rental_trip") else owner


def port_room_lines(session):
    try:
        port = _current_port(session.player)
        if not port:
            return []
        lines = ["&CBoats moored at the harbor:&x"]
        for name, owner, boat, price in _harbor_vessels(session, port):
            if price is None:
                lines.append(f"  &C{name}&x is moored here. (Owner: {_owner_label(owner, boat)})")
            else:
                lines.append(f"  &C{name}&x is moored here. &Y[For sale: {price:,} ryo]&x (Owner: Harbor stock)")
        if len(lines) == 1:
            lines.append("  No boats are currently moored here.")
        return lines
    except (OSError, ValueError):
        return []


def inspect_harbor_boat(session, query):
    """Return True if a local vessel matched (including ambiguous names)."""
    try:
        port = _current_port(session.player)
        rows = _harbor_vessels(session, port) if port else []
    except (OSError, ValueError):
        return False
    matches = _match(query, rows, lambda row: row[0])
    if not matches:
        return False
    if len(matches) != 1:
        session.send("More than one boat matches: " + ", ".join(row[0] for row in matches))
        return True
    name, owner, boat, price = matches[0]
    text = f"&C{name}&x | Owner: {_owner_label(owner, boat)} | " + _navigation_line(boat, piloted=False)
    if price is not None:
        text += f" | For sale: {price:,} ryo"
    session.send(text)
    return True


def list_boats(session):
    try:
        port = _current_port(session.player)
        if not port:
            session.send("BOAT LIST is available at a registered harbor.")
            return
        rows = _stock(session, port)
    except (OSError, ValueError):
        session.send("The harbor registry is unavailable.")
        return
    lines = [f"&CBoats for sale at {port['name']}:&x"]
    lines.extend(f"  {name} - {price:,} ryo - {speed:g} units/sec" for name, price, speed in rows)
    if not rows:
        lines.append("  No boats currently for sale.")
    lines.append(f"Public rental: {RENTAL_PRICE:,} ryo, {RENTAL_SPEED:g} units/sec. BOAT RENT")
    lines.append("Use BUY BOAT <name> to purchase.")
    session.send("\n".join(lines))


def rent_boat(session):
    player = session.player
    if is_aboard(player) or state(player).get("rental_trip") or not _can_act(session):
        session.send("You must be on land and finish any existing rental first.")
        return
    try:
        port = _current_port(player)
    except (OSError, ValueError):
        port = None
    if not port:
        session.send("Rent a boat at a registered harbor.")
        return
    if player.ryo < RENTAL_PRICE:
        session.send(f"A rental costs {RENTAL_PRICE:,} ryo.")
        return
    player.ryo -= RENTAL_PRICE
    if not isinstance(player.boat_state, dict):
        player.boat_state = {}
    player.boat_state["rental"] = {"owned": True, "rental_trip": True,
        "name": f"Public Rental ({player.name})", "cruise_speed": RENTAL_SPEED,
        "x": port["x"], "z": port["z"], "course": None,
        "docked": port["name"], "discovered": [port["name"]]}
    ensure_boat_room(player)
    player.room_vnum = boat_room_vnum(player)
    session._boat_port_ranges = {}
    session._boat_departing_port = None
    session._boat_progress_seconds = 0.0
    _save(player)
    session.send(f"You rent and board a public boat for {RENTAL_PRICE:,} ryo. LAUNCH to depart; the rental disappears when you reach a harbor.")
    import commands
    commands.cmd_look(session, [])


def _finish_rental(session, port):
    player = session.player
    room_vnum = boat_room_vnum(player)
    player.room_vnum = port["room_vnum"]
    player.boat_state.pop("rental", None)
    world.WORLD.rooms.pop(room_vnum, None)
    _save(player)
    session.send(f"You arrive at {port['name']} and step ashore. The public rental boat disappears.")
    import commands
    commands.cmd_look(session, [])


def _distance(boat: dict, port: dict) -> float:
    return math.hypot(float(boat.get("x", 0)) - port["x"],
                      float(boat.get("z", 0)) - port["z"])


def _navigation_line(boat: dict, *, piloted=True) -> str:
    x, z = float(boat["x"]), float(boat["z"])
    goal = boat.get("course")
    moving = goal is not None and not boat.get("docked") and piloted
    cruise = _speed(boat)
    speed = cruise if moving else 0.0
    status = (f"Docked at {boat['docked']}" if boat.get("docked") else
              "Underway" if moving else "At sea (stopped)")
    text = (f"{status} | X {x:.1f}, Z {z:.1f} | Speed {speed:g} units/sec"
            f" (cruise {cruise:g})")
    if goal is None:
        return text + " | Course: none"
    distance = math.hypot(goal[0] - x, goal[1] - z)
    text += f" | Course: X {goal[0]:.1f}, Z {goal[1]:.1f} | {distance:.1f} units remaining"
    if moving:
        seconds = math.ceil(distance / cruise)
        minutes, seconds = divmod(seconds, 60)
        text += f" | ETA {minutes}m {seconds:02d}s"
    return text


def _describe(boat: dict, *, piloted=True) -> str:
    return ("A small wooden cabin and a steering helm overlook the water. "
            "Use LAUNCH to depart a harbor, then steer with COURSE <x> <z>.\n"
            + _navigation_line(boat, piloted=piloted) + "\n"
            "Use STAT for navigation status, DOCK to scan within 100 units, "
            "DOCK <name> within 50 units, or LEAVE when berthed.")


def _proximity_alerts(session, boat, entries):
    # Remember only current range per session, not discovery history. A port
    # can alert again on a later approach, but never every server pulse.
    previous = getattr(session, "_boat_port_ranges", {})
    current = {}
    departing = getattr(session, "_boat_departing_port", None)
    discovered = boat.setdefault("discovered", [])
    changed = False
    for port in entries:
        if world.WORLD.get(port["room_vnum"]) is None:
            continue
        name = port["name"]
        key = _port_key(name)
        distance = _distance(boat, port)
        if distance > DETECT_RADIUS + 1e-8:
            continue
        band = 2 if distance <= DOCK_RADIUS + 1e-8 else 1
        current[key] = band
        # Suppress alerts for the port we just launched from until clear.
        if key == departing:
            prior_distance = getattr(session, "_boat_departing_distance", 0.0)
            session._boat_departing_distance = distance
            if distance >= prior_distance:
                continue
            # Reversing toward the departure port is a new approach.
            session._boat_departing_port = None
            departing = None
            previous = {k: v for k, v in previous.items() if k != key}
        if previous.get(key, 0) < band:
            if band == 2:
                session.send(f"&G[Port proximity] {name} is {distance:.1f} units away. "
                             f"In docking range! Use DOCK {name}.&x")
            else:
                session.send(f"&Y[Port proximity] {name} detected {distance:.1f} units away. "
                             "Approach within 50 units to dock.&x")
            if name not in discovered:
                discovered.append(name)
                changed = True
    session._boat_port_ranges = current
    if departing not in current:
        session._boat_departing_port = None
    return changed


def ensure_boat_room(player):
    """Rebuild the ONE physical interior after restart/reconnect, if owned."""
    boat = state(player)
    if not boat.get("owned"):
        return None
    boat.setdefault("x", 0.0)
    boat.setdefault("z", 0.0)
    boat.setdefault("course", None)
    boat.setdefault("docked", None)
    boat.setdefault("discovered", [])
    vnum = boat_room_vnum(player)
    room = world.WORLD.get(vnum)
    title = f"Public Rental ({player.name}) - Helm" if boat.get("rental_trip") else f"{player.name}'s Boat - Helm"
    if room is None:
        room = world.Room(vnum=vnum, name=title,
                          description="", safe=True, flags=["boat"])
        world.WORLD.add_room(room)
    elif room.name != title:
        raise ValueError("Private boat room vnum collision")
    room.description = _describe(boat)
    return room


def _save(player):
    ensure_boat_room(player)
    storage.save_player(player)


def _can_act(session) -> bool:
    if getattr(session, "combat_target", None) is not None or getattr(session, "pvp_target", None) is not None:
        session.send("You cannot handle the boat while fighting.")
        return False
    return True


def command_setport(session, args):
    if not session.account or session.account.staff_level == "player":
        session.send("Only immortals may place or remove ports.")
        return
    if not args:
        session.send("Usage: SETPORT <x> <z> <name> (in existing land room); SETPORT LIST; SETPORT REMOVE <name>.")
        return
    try:
        entries = ports()
    except (OSError, ValueError) as exc:
        session.send(f"Port registry unavailable: {exc}")
        return
    if args[0].casefold() == "list":
        session.send("Registered ocean ports:\n" + ("\n".join(
            f"  {p['name']} - X {p['x']}, Z {p['z']} - room {p['room_vnum']}" for p in entries
        ) if entries else "  (none)"))
        return
    if args[0].casefold() in ("remove", "delete"):
        name = " ".join(args[1:]).strip()
        if not name or _find_port(name, entries) is None:
            session.send("That port is not registered.")
            return
        removed = _find_port(name, entries)
        if removed.get("temporary"):
            session.send("Temporary islands expire automatically.")
            return
        entries.remove(removed)
        save_ports(entries)
        session.send(f"Port {removed['name']} removed. Boats already docked there retain their saved coordinates.")
        return
    if len(args) < 3:
        session.send("Usage: SETPORT <x> <z> <port name> (while standing in its shoreline room).")
        return
    try:
        x, z = float(args[0]), float(args[1])
    except ValueError:
        session.send("Port X and Z must be numbers between 0 and 20,000.")
        return
    if not (math.isfinite(x) and math.isfinite(z) and 0 <= x <= OCEAN_SIZE and 0 <= z <= OCEAN_SIZE):
        session.send("Port coordinates must lie within X/Z 0 to 20,000.")
        return
    import ocean_expansion
    if is_aboard(session.player) or ocean_expansion.is_temporary(session.player.room_vnum) or world.WORLD.get(session.player.room_vnum) is None:
        session.send("Stand in a real shoreline room to create a port, not aboard a boat.")
        return
    name = " ".join(args[2:]).strip()
    if not name or len(name) > 60 or any(c in name for c in "\r\n\x1e"):
        session.send("Give the port a name of 1-60 characters.")
        return
    existing = _find_port(name, entries)
    updated = {"name": name, "x": x, "z": z, "room_vnum": session.player.room_vnum}
    if existing and existing.get("temporary"):
        session.send("Temporary islands cannot be modified as permanent ports.")
        return
    if existing:
        entries[entries.index(existing)] = updated
    else:
        entries.append(updated)
    save_ports(entries)
    session.send(f"Port {name} {'updated' if existing else 'created'} at X {x:g}, Z {z:g}, linked to room {session.player.room_vnum}.")


def buy_boat(session, args=()):
    player = session.player
    if state(player).get("owned") or is_aboard(player):
        session.send(f"You already own a boat. Use BOARD {_name(player.name, state(player))} at its dock.")
        return
    if not _can_act(session):
        return
    try:
        port = next((p for p in ports() if p["room_vnum"] == player.room_vnum), None)
    except (OSError, ValueError):
        session.send("The harbor registry is unavailable.")
        return
    if not port:
        session.send("Buy your boat at a registered harbor (an immortal places one with SETPORT).")
        return
    rows = _stock(session, port)
    matches = _match(" ".join(args), rows, lambda row: row[0]) if args else rows[:1]
    if len(matches) != 1:
        session.send("Choose one available boat with BUY BOAT <name>. Use BOAT LIST to view stock.")
        return
    name, price, speed = matches[0]
    if player.ryo < price:
        session.send(f"{name} costs {price:,} ryo; you have {player.ryo:,}.")
        return
    player.ryo -= price
    player.boat_state = {"owned": True, "x": port["x"], "z": port["z"],
                         "course": None, "docked": port["name"], "discovered": [port["name"]],
                         "cruise_speed": speed, "purchase_price": price}
    if _port_key(port["name"]) == "mist harbor":
        player.boat_state.update(name=name, stock_id=name)
    _save(player)
    session.send(f"You buy {name} for {price:,} ryo, berthed at {port['name']}. Use BOARD {_name(player.name, player.boat_state)} to enter its helm.")


def command_board(session, args):
    player = session.player
    query = " ".join(args).strip()
    if not query or _port_key(query) in ("boat", "my boat"):
        session.send("Usage: BOARD <boat name>. LOOK lists moored vessels.")
        return
    if not _can_act(session):
        return
    boat = state(player)
    if not boat.get("owned"):
        session.send("You don't own a boat. Use BUY BOAT at a registered harbor.")
        return
    if is_aboard(player):
        session.send("You're already aboard your boat.")
        return
    name = _name(player.name, boat)
    if not _match(query, [name], lambda n: n):
        session.send(f"You do not own that vessel. Your boat is named {name}.")
        return
    try:
        port = _find_port(boat.get("docked") or "")
    except (OSError, ValueError):
        session.send("The harbor registry is unavailable.")
        return
    if not port or player.room_vnum != port["room_vnum"]:
        if port:
            session.send(f"{_name(player.name, boat)} remains berthed at {port['name']}. "
                         "Travel there with BOAT RENT, or use BOAT RECOVER at a registered harbor for 1,000 ryo.")
        else:
            session.send("Your boat is not berthed at a registered port. Use BOAT RECOVER at a registered harbor if it is empty.")
        return
    matches = _match(query, _harbor_vessels(session, port), lambda row: row[0])
    if len(matches) != 1 or matches[0][1] != player.name:
        session.send("Choose your boat by its exact name; that name is ambiguous or belongs to another vessel.")
        return
    ensure_boat_room(player)
    player.room_vnum = boat_room_vnum(player)
    session._boat_port_ranges = {}
    session._boat_departing_port = None
    session._boat_progress_seconds = 0.0
    _save(player)
    session.send(f"You board {name} and step into the helm cabin.")
    import commands
    commands.cmd_look(session, [])


def rename_boat(session, args):
    """Rename only the character's permanent vessel, never a public rental."""
    player = session.player
    boat = state(player)
    if not boat.get("owned") or boat.get("rental_trip"):
        session.send("You must own a permanent boat and not be on a rental to name it.")
        return
    if not _can_act(session):
        return
    name = " ".join(" ".join(args).split())
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 '\-]{0,39}", name):
        session.send("Usage: BOAT NAME <name> (1-40 letters, numbers, spaces, apostrophes or hyphens).")
        return
    if _port_key(name) in {"boat", "my boat", "basic boat", *(_port_key(row[0]) for row in MIST_STOCK if row[0] != boat.get("stock_id"))}:
        session.send("That name is reserved for a harbor boat. Choose a different name.")
        return
    if any(owner.casefold() != player.name.casefold() and _port_key(_name(owner, other)) == _port_key(name)
           for owner, other in _boats(session)):
        session.send("Another boat already uses that name. Choose a different name.")
        return
    boat["name"] = name
    _save(player)
    session.send(f"Your boat is now named {name}. Its name will appear at its harbor and in STAT BOAT.")


def recover_boat(session):
    """Paid harbor recovery of an empty permanent boat, even underway."""
    player = session.player
    boat = state(player)
    if not boat.get("owned") or boat.get("rental_trip") or in_boat_room(player):
        session.send("You must own a permanent boat and be on land, not aboard a boat.")
        return
    if not _can_act(session):
        return
    try:
        current = _current_port(player)
        previous = _find_port(boat.get("docked") or "")
    except (OSError, ValueError):
        session.send("The harbor registry is unavailable.")
        return
    if not current or world.WORLD.get(current["room_vnum"]) is None:
        session.send("Use BOAT RECOVER at a registered harbor.")
        return
    try:
        occupied = _boat_occupied(session, boat_room_vnum(player))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        session.send("Boat occupancy could not be verified. Recovery cancelled.")
        return
    if occupied:
        session.send("Your boat cannot be recovered while someone is aboard, including AFK or offline characters.")
        return
    if previous and previous["room_vnum"] == current["room_vnum"]:
        session.send(f"Your boat is already berthed here. BOARD {_name(player.name, boat)} to enter it.")
        return
    if player.ryo < RECOVERY_PRICE:
        session.send(f"Boat recovery costs {RECOVERY_PRICE:,} ryo; you have {player.ryo:,}.")
        return
    old_balance, old_boat = player.ryo, copy.deepcopy(boat)
    player.ryo -= RECOVERY_PRICE
    boat.update(x=current["x"], z=current["z"], docked=current["name"], course=None)
    discovered = boat.setdefault("discovered", [])
    if current["name"] not in discovered:
        discovered.append(current["name"])
    try:
        _save(player)
    except (OSError, ValueError):
        player.ryo = old_balance
        boat.clear()
        boat.update(old_boat)
        ensure_boat_room(player)
        session.send("Recovery could not be saved. Your boat and ryo have not changed.")
        return
    session._boat_port_ranges = {}
    session._boat_departing_port = None
    session._boat_progress_seconds = 0.0
    origin = previous["name"] if previous else "open water"
    session.send(f"For {RECOVERY_PRICE:,} ryo, {_name(player.name, boat)} has been returned from "
                 f"{origin} to {current['name']}. BOARD {_name(player.name, boat)} to enter it.")


def purchase_price(boat):
    # Existing vessels did not record price. Recover it from the original hull,
    # never from the editable display name or the owner's current balance.
    catalog = {name: price for name, price, _ in MIST_STOCK}
    original = boat.get("purchase_price")
    if isinstance(original, int) and not isinstance(original, bool) and original > 0:
        return original
    return catalog.get(boat.get("stock_id"), BOAT_PRICE_RYO)


def sell_boat(session, args=()):
    player = session.player
    boat = state(player)
    if not boat.get("owned") or boat.get("rental_trip") or is_aboard(player):
        session.send("You must be on land and own a permanent boat to sell it. Rentals cannot be sold.")
        return
    if not _can_act(session):
        return
    name = _name(player.name, boat)
    if args and not _match(" ".join(args), [name], lambda n: n):
        session.send(f"You do not own that vessel. Your boat is named {name}.")
        return
    try:
        port = _current_port(player)
    except (OSError, ValueError):
        port = None
    if not port or _port_key(boat.get("docked") or "") != _port_key(port["name"]):
        session.send("You can sell your boat only at the registered harbor where it is currently moored.")
        return
    refund = purchase_price(boat) * RESALE_PERCENT // 100
    vnum = boat_room_vnum(player)
    old_balance, old_state = player.ryo, player.boat_state
    player.ryo += refund
    player.boat_state = {}
    try:
        storage.save_player(player)
    except (OSError, ValueError):
        player.ryo, player.boat_state = old_balance, old_state
        session.send("The sale could not be saved. Your boat and ryo have not changed.")
        return
    room = world.WORLD.get(vnum)
    if room and "boat" in room.flags:
        world.WORLD.rooms.pop(vnum, None)
    session.send(f"You sell {name} for {refund:,} ryo (80% of its original purchase price).")


def command_status(session, args):
    if args and args[0].casefold()=='locate':
        query=" ".join(args[1:]).casefold()
        try:
            entries=ports()
        except (OSError,ValueError):
            entries=[]
        names=("Turtle Island Harbor","Tengu Island Harbor")
        matches=[p for p in entries if p["name"] in names and (not query or query in p["name"].casefold())]
        if not matches:
            session.send("No matching offshore island is currently charted.")
        for port in matches:
            label="Turtle Island" if port.get("moving_turtle") else "Tengu Island"
            session.send(f"{label}: X {port['x']:.1f}, Z {port['z']:.1f}. COURSE {label.upper()} to navigate.")
        return
    if args and args[0].casefold() in ("name", "rename"):
        return rename_boat(session, args[1:])
    if args and args[0].casefold() in ("recover", "return"):
        return recover_boat(session)
    if args and args[0].casefold() == "sell":
        return sell_boat(session, args[1:])
    if args and args[0].casefold() == "list":
        return list_boats(session)
    if args and args[0].casefold() == "rent":
        return rent_boat(session)
    if not state(session.player).get("owned"):
        session.send(f"You do not own a boat. Buy one for {BOAT_PRICE_RYO:,} ryo at a registered harbor.")
        return
    boat = state(session.player)
    session.send(_describe(boat, piloted=is_aboard(session.player)))


def command_stat(session, args):
    if args and args[0].casefold() != "boat":
        session.send("Usage: STAT [BOAT [name]]")
        return
    if len(args) > 1:
        if not inspect_harbor_boat(session, " ".join(args[1:])):
            session.send("No boat by that name is moored at this port.")
        return
    boat = state(session.player)
    if not boat.get("owned"):
        session.send("You do not own a boat.")
        return
    session.send(f"&C[Boat status]&x {_name(session.player.name, boat)} | " + _navigation_line(boat, piloted=is_aboard(session.player)))


def command_launch(session, args):
    player = session.player
    if not is_aboard(player):
        session.send("You must board your named boat before launching.")
        return
    if args:
        session.send("Usage: LAUNCH")
        return
    if not _can_act(session):
        return
    boat = state(player)
    if not boat.get("docked"):
        session.send("Your boat is already at sea. Use COURSE to steer.")
        return
    try:
        port = _find_port(boat["docked"])
    except (OSError, ValueError):
        session.send("The harbor registry is unavailable.")
        return
    if not port or world.WORLD.get(port["room_vnum"]) is None:
        session.send("Your berth no longer exists. Ask an immortal to restore it.")
        return
    # The ocean has no terrain grid or shoreline normals. Start toward the
    # center of its navigable coordinate square, away from the outer bounds.
    x, z = float(port["x"]), float(port["z"])
    dx, dz = OCEAN_SIZE / 2 - x, OCEAN_SIZE / 2 - z
    length = math.hypot(dx, dz)
    if length < LAUNCH_DISTANCE:
        dx, dz, length = 1.0, 0.0, 1.0
    boat["x"], boat["z"] = x, z
    boat.pop('tracked_port',None)
    boat["docked"] = None
    session._boat_departing_port = _port_key(port["name"])
    session._boat_departing_distance = 0.0
    session._boat_port_ranges = {}
    session._boat_progress_seconds = 0.0
    boat["course"] = [x + LAUNCH_DISTANCE * dx / length,
                      z + LAUNCH_DISTANCE * dz / length]
    _save(player)
    session.send(f"You release the moorings and pull away from {port['name']}. "
                 "Your boat heads out to sea. Use COURSE <x> <z> to navigate.")


def command_course(session, args):
    player = session.player
    if not is_aboard(player):
        session.send("You must board your named boat and steer from its helm.")
        return
    if not _can_act(session):
        return
    if state(player).get("docked"):
        session.send("Your boat is moored. Use LAUNCH to depart first.")
        return
    query=' '.join(args).casefold()
    if query in ('turtle island','turtle island harbor','tengu island','tengu island harbor'):
        name='Turtle Island Harbor' if query.startswith('turtle') else 'Tengu Island Harbor'
        try:
            target=_find_port(name)
        except (OSError,ValueError):
            target=None
        if not target:
            session.send(f'{name} is not charted.')
            return
        boat=state(player)
        boat.pop('tracked_port',None)
        if target.get('moving_turtle'):
            boat['tracked_port']=target['name']
        boat['course']=[target['x'],target['z']]
        session._boat_progress_seconds=0.0
        _save(player)
        session.send(f'Course locked on {name}.')
        return
    if len(args) != 2:
        session.send("Usage: COURSE <x> <z>, COURSE TURTLE ISLAND or COURSE TENGU ISLAND; ocean boundary 0-20,000.")
        return
    try:
        x, z = float(args[0]), float(args[1])
    except ValueError:
        session.send("Enter numeric X and Z coordinates.")
        return
    if not all(math.isfinite(n) and 0 <= n <= OCEAN_SIZE for n in (x, z)):
        session.send("Course coordinates must be between 0 and 20,000 on both axes.")
        return
    boat = state(player)
    boat.pop('tracked_port',None)
    if math.hypot(x - boat["x"], z - boat["z"]) <= 0.01:
        boat["course"] = None
        session.send("You're already at those coordinates. Engines stopped.")
    else:
        boat["course"] = [x, z]
        boat["docked"] = None
        session._boat_progress_seconds = 0.0
        session.send(f"Course locked: X {x:g}, Z {z:g}. Your boat turns toward the coordinates and gets underway.")
    _save(player)


def command_anchor(session, args):
    if not is_aboard(session.player):
        session.send("You must be aboard your boat to anchor it.")
        return
    boat = state(session.player)
    boat["course"] = None
    boat.pop('tracked_port',None)
    _save(session.player)
    session.send("You cut the engines and hold position.")


def command_dock(session, args):
    player = session.player
    if not is_aboard(player):
        session.send("You must be aboard your boat to search for docks.")
        return
    if not _can_act(session):
        return
    try:
        near = sorted([( _distance(state(player), port), port) for port in ports()
                       if world.WORLD.get(port["room_vnum"]) is not None], key=lambda item:item[0])
    except (OSError, ValueError):
        session.send("The harbor registry is unavailable.")
        return
    visible = [(d, port) for d, port in near if d <= DETECT_RADIUS + 1e-8]
    boat = state(player)
    if not args:
        if not visible:
            session.send("DOCK: No ports detected within 100 ocean units. Change COURSE and search again.")
            return
        for distance, port in visible:
            if port["name"] not in boat["discovered"]:
                boat["discovered"].append(port["name"])
            label = "in docking range" if distance <= DOCK_RADIUS + 1e-8 else "approach closer"
            session.send(f"DOCK: {port['name']} - {distance:.1f} units away ({label}).")
        _save(player)
        session.send("Use DOCK <port name> within 50 units to berth.")
        return
    name = " ".join(args)
    matches = _match(name, visible, lambda row: row[1]["name"])
    if len(matches) > 1:
        session.send("Ambiguous port: " + ", ".join(p["name"] for _, p in matches) + ". Be more specific.")
        return
    if not matches:
        session.send("That port is not detected within 100 ocean units. Use DOCK to scan.")
        return
    distance, port = matches[0]
    if distance > DOCK_RADIUS + 1e-8:
        session.send(f"{port['name']} is {distance:.1f} units away. Steer within 50 units before docking.")
        return
    if boat.get("rental_trip"):
        if port.get("temporary"):
            session.send("Public rentals cannot dock at uncharted islands.")
            return
        return _finish_rental(session, port)
    import ocean_expansion
    ocean_expansion.visit(session, port)
    boat["course"] = None
    boat.pop('tracked_port',None)
    boat["x"], boat["z"] = port["x"], port["z"]
    boat["docked"] = port["name"]
    session._boat_port_ranges = {}
    session._boat_departing_port = None
    session._boat_progress_seconds = 0.0
    if port["name"] not in boat["discovered"]:
        boat["discovered"].append(port["name"])
    _save(player)
    session.send(f"You secure your boat at {port['name']}. LEAVE to enter the port room.")


def command_disembark(session, args):
    player = session.player
    if not is_aboard(player):
        session.send("You are not aboard a boat.")
        return
    if not _can_act(session):
        return
    boat = state(player)
    try:
        port = _find_port(boat.get("docked") or "")
    except (OSError, ValueError):
        session.send("The harbor registry is unavailable.")
        return
    if not port or world.WORLD.get(port["room_vnum"]) is None:
        session.send("You must DOCK at a registered port before disembarking.")
        return
    if boat.get("rental_trip"):
        return _finish_rental(session, port)
    player.room_vnum = port["room_vnum"]
    _save(player)
    session.send(f"You disembark at {port['name']}.")
    import commands
    commands.cmd_look(session, [])


def tick_boats(sessions, dt=1.0):
    """One vector step per server pulse for each online piloted vessel."""
    if not math.isfinite(dt) or dt <= 0:
        return
    entries = None
    for session in list(sessions):
        if (getattr(getattr(session, "state", None), "name", "") != "PLAYING"
                or not getattr(session, "player", None)):
            continue
        player = session.player
        boat = state(player)
        if not boat.get("owned") or not is_aboard(player) or boat.get("course") is None:
            continue
        if boat.get('tracked_port'):
            if entries is None:
                try:
                    entries=ports()
                except (OSError,ValueError):
                    entries=[]
            target=_find_port(boat['tracked_port'],entries)
            if target:
                boat['course']=[target['x'],target['z']]
            else:
                boat.pop('tracked_port',None)
        try:
            dx = float(boat["course"][0]) - float(boat["x"])
            dz = float(boat["course"][1]) - float(boat["z"])
            distance = math.hypot(dx, dz)
        except (ValueError, TypeError, IndexError, KeyError):
            boat["course"] = None
            _save(player)
            continue
        if distance < 0.001:
            boat["course"] = None
            _save(player)
            continue
        step = min(_speed(boat) * dt, distance)
        current_x = float(boat["x"]) + dx / distance * step
        current_z = float(boat["z"]) + dz / distance * step
        boat["x"] = max(0.0, min(OCEAN_SIZE, current_x))
        boat["z"] = max(0.0, min(OCEAN_SIZE, current_z))
        if entries is None:
            try:
                entries = ports()
            except (OSError, ValueError):
                entries = []
        discovered = _proximity_alerts(session, boat, entries)
        session._boat_progress_seconds = getattr(session, "_boat_progress_seconds", 0.0) + dt
        hit_x = ((boat["x"] <= 0.0001 and dx < 0) or (boat["x"] >= OCEAN_SIZE - 0.0001 and dx > 0))
        hit_z = ((boat["z"] <= 0.0001 and dz < 0) or (boat["z"] >= OCEAN_SIZE - 0.0001 and dz > 0))
        if hit_x or hit_z:
            # Reverse any boundary-facing component, no escape/soft-lock.
            inland_x = (BORDER_RETREAT if boat["x"] <= 0.001 else
                        OCEAN_SIZE - BORDER_RETREAT if boat["x"] >= OCEAN_SIZE - 0.001
                        else boat["x"])
            inland_z = (BORDER_RETREAT if boat["z"] <= 0.001 else
                        OCEAN_SIZE - BORDER_RETREAT if boat["z"] >= OCEAN_SIZE - 0.001
                        else boat["z"])
            boat["course"] = [inland_x, inland_z]
            session.send("&YThe ocean boundary rises ahead! Your boat turns around toward open water.&x")
            session._boat_progress_seconds = 0.0
            _save(player)
        elif step >= distance - 0.0001:
            if boat.get('tracked_port') and not boat.get('rental_trip'):
                # Keep pace with the island until manually docked/anchored.
                if session._boat_progress_seconds>=PROGRESS_INTERVAL:
                    session._boat_progress_seconds=0.0
                    session.send('You are alongside Turtle Island. DOCK TURTLE ISLAND to berth.')
                ensure_boat_room(player)
                continue
            if boat.get("rental_trip"):
                arrived = [p for p in entries if not p.get("temporary") and world.WORLD.get(p["room_vnum"]) is not None
                           and _distance(boat, p) <= DOCK_RADIUS + 1e-8]
                if arrived:
                    _finish_rental(session, min(arrived, key=lambda p: _distance(boat, p)))
                    continue
            boat["course"] = None
            session._boat_progress_seconds = 0.0
            session.send(f"&CYou arrive at X {boat['x']:.0f}, Z {boat['z']:.0f}. Engines idle. Use DOCK to scan for nearby ports.&x")
            _save(player)
        else:
            if session._boat_progress_seconds >= PROGRESS_INTERVAL:
                session._boat_progress_seconds %= PROGRESS_INTERVAL
                session.send("&C[Sailing]&x " + _navigation_line(boat) + "\r\n")
            # Autosave periodically during long voyages; never persist every tick.
            boat["unsaved_seconds"] = float(boat.get("unsaved_seconds", 0)) + dt
            if discovered or boat["unsaved_seconds"] >= 10:
                boat["unsaved_seconds"] = 0.0
                _save(player)
        ensure_boat_room(player)
