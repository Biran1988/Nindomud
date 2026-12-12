"""Restore the installed, shortened highway without undoing its 25% reduction."""
from collections import deque
from copy import deepcopy
from dataclasses import asdict

import mainland_roads
import country_expansion as layout


def restore(meta):
    import country_runtime
    import storage
    import world
    import room_flags
    Error = country_runtime.ExpansionError
    canonical, hubs = mainland_roads.build_rooms()
    retained, removed = set(meta.get("retained", ())), set(meta.get("removed", ()))
    if (len(retained) != country_runtime.TARGET_ROOMS or retained & removed
            or retained | removed != set(canonical) or not set(hubs.values()) <= retained):
        raise Error("Invalid saved shortened highway inventory; no rooms changed.")
    registry = storage.load_areas()
    if not any(e.get("name", "").casefold() == "mainland road network"
               and (e.get("vnum_start"), e.get("vnum_end")) == (20501, 30500)
               for e in registry.values()):
        raise Error("Mainland road area reservation is missing or changed.")
    state = storage.load_world_state()
    saved = state.get("rooms")
    if not isinstance(saved, dict):
        raise Error("Invalid world room snapshot; no roads changed.")
    live = world.WORLD.rooms
    staged = {}
    # Recreate the landmark and caravan flavor text from the original plan.
    landmarks = ("stone mile marker", "wooden bridge", "roadside shrine",
                 "abandoned watchtower", "roadside well", "travelers' campsite")
    details = {}
    for i, (_a, _b, _steps, _first, _final, title, _biome) in enumerate(mainland_roads.SEGMENTS):
        chain = sorted(v for v in retained if canonical[v].name.startswith(title + " - "))
        if chain:
            details[chain[len(chain)//2]] = landmarks[i % len(landmarks)]
    caravan_stops = set()
    for v in meta.get("caravans", ()):
        route = (state.get("mobs", {}).get(str(v)) or {}).get("country_caravan_route", ())
        if route:
            caravan_stops.update((route[0], route[len(route)//2], route[-1]))
    # Work on copies and use the exact VNUMs removed in the original install.
    for v in sorted(retained):
        ref = deepcopy(canonical[v])
        for d, target in list(ref.exits.items()):
            if target not in canonical:
                del ref.exits[d]  # replaced with actual country border below
                continue
            seen = {v}
            while target in removed:
                if target in seen or d not in canonical[target].exits:
                    raise Error(f"Invalid contracted corridor at road {v}.")
                seen.add(target)
                target = canonical[target].exits[d]
            if target not in retained:
                raise Error(f"Invalid contracted destination at road {v}.")
            ref.exits[d] = target
        current = live.get(v)
        if current is None or current.name == "An Unfinished Room":
            room_flags.synchronize(ref, legacy=True)
            if str(v) in meta.get("signs", {}):
                ref.description += " A permanent directional signpost stands at the crossroads."
            if v in details:
                ref.description += f" A {details[v]} marks this stretch of road."
            if v in meta.get("campfires", ()):
                ref.description += " A permanent campfire burns beside the trail."
            if v in caravan_stops:
                ref.description += " A caravan rest stop stands beside the highway."
            staged[v] = ref
        else:
            import mainland_road_names
            if not mainland_road_names.known_name(v,current.name):
                raise Error(f"Custom room occupies highway VNUM {v}; no changes made.")
            staged[v] = deepcopy(current)
            for direction, target in ref.exits.items():
                prior = current.exits.get(direction)
                if prior not in (None, target) and prior not in canonical:
                    raise Error(f"Custom exit {v}:{direction} conflicts with the highway; no changes made.")
                if prior != target and any(direction in getattr(current, field) for field in
                        ("exit_flags", "exit_key_item", "exit_passcode", "exit_door_open")):
                    raise Error(f"Custom door at {v}:{direction}; no changes made.")
                staged[v].exits[direction] = target
    opposite = world.OPPOSITE_DIRECTION

    def join(a, d, b, old=None):
        if (a not in staged and a not in live) or b not in live:
            raise Error(f"Highway boundary {a}/{b} is missing; no changes made.")
        road = staged.setdefault(a, deepcopy(live[a])) if a not in staged else staged[a]
        entry = staged.setdefault(b, deepcopy(live[b]))
        reverse = opposite[d]
        if road.exits.get(d) not in (None, b, old) or entry.exits.get(reverse) not in (None, a):
            raise Error(f"Custom border exit at {a}:{d} or {b}:{reverse}; no changes made.")
        road.exits[d] = b
        entry.exits[reverse] = a

    def border_direction(last):
        direction=meta.get("country_border_directions",{}).get(str(last))
        if direction in opposite:
            return direction
        legacy=meta.get("borders",{}).get(str(last))
        if legacy and legacy[0] in opposite:
            return legacy[0]
        return None

    countries = {c.hub: c for c in layout.COUNTRIES if c.hub}
    village_routes = {route["start"]: route for route in meta.get("village_clones", {}).values()}
    for _title, _area, gate, hub, preferred, _start, _end in mainland_roads.DESTINATIONS:
        anchor = hubs[hub]
        country = countries.get(hub)
        route = village_routes.get(gate)
        if route:
            first = route["country"]
            last = first + 24
            direction=border_direction(last)
            if direction is None:
                raise Error(f"Missing saved country border at {last}.")
            join(anchor, opposite[direction], last, old=gate)
            join(route["gate"], route["direction"], first, old=anchor)
        elif country:
            last = country.first + 24
            direction=border_direction(last)
            if direction is None:
                raise Error(f"Missing saved border direction for {country.name}.")
            join(anchor, opposite[direction], last, old=gate)
            join(gate, direction, country.first, old=anchor)
        else:
            if gate not in live:
                raise Error(f"Missing country entrance {gate}; no changes made.")
            existing = [d for d, dest in staged[anchor].exits.items() if dest == gate]
            incoming = [opposite[d] for d, dest in live[gate].exits.items()
                        if dest == anchor and d in opposite]
            choices = existing + incoming + [preferred] + list(mainland_roads.HEADINGS)
            d = next((d for d in choices if staged[anchor].exits.get(d) in (None, gate)
                      and live[gate].exits.get(opposite[d]) in (None, anchor)), None)
            if d is None:
                raise Error(f"No reciprocal exit at country entrance {gate}.")
            join(anchor, d, gate)
    # Reconnect existing roadside spurs from their saved return exits. The
    # dedicated roadside recovery can then restore any missing camp/inn rooms.
    import roadside_encounters
    _rooms, links, _templates, _points, _details = roadside_encounters.build_plan()
    for anchor, preferred, entry in links:
        if entry not in live:
            continue
        incoming = [opposite[d] for d, dest in live[entry].exits.items()
                    if dest == anchor and d in opposite]
        existing = [d for d, dest in staged[anchor].exits.items() if dest == entry]
        d = next(iter(existing + incoming), preferred)
        join(anchor, d, entry)

    for anchor, direction, port in meta.get("port_links", ()):
        if port in live:
            join(anchor, direction, port)

    seen = {min(retained)}
    q = deque(seen)
    while q:
        v = q.popleft()
        for d, target in staged[v].exits.items():
            if target in removed:
                raise Error(f"Road {v} still points to a deliberately removed room.")
            if target in retained:
                if staged[target].exits.get(opposite.get(d)) != v:
                    raise Error(f"Nonreciprocal highway link {v}:{d}.")
                if target not in seen:
                    seen.add(target)
                    q.append(target)
    if seen != retained:
        raise Error("Restored shortened highway is disconnected.")
    changes = {}
    for v, room in staged.items():
        prior = live.get(v)
        if prior == room and str(v) in saved:
            continue
        if prior is not None and prior.name != "An Unfinished Room" and str(v) in saved:
            record = deepcopy(saved[str(v)])
            record["exits"] = deepcopy(room.exits)
        else:
            record = {k: val for k, val in asdict(room).items() if k != "ground_ryo"}
        changes[v] = (room, record)
    if changes:
        merged = deepcopy(state)
        merged["rooms"].update({str(v): record for v, (_, record) in changes.items()})
        storage.save_world_state(merged)
        live.update({v: room for v, (room, _) in changes.items()})
    return len(changes)
