"""Choose permanent, publicly reachable country-wilderness sanctuary entrances."""
from collections import deque
from world import OPPOSITE_DIRECTION

MARKER = 'summon_wilderness_v2'
TERRAIN = {'snake': ('mountain', 'forest'), 'salamander': ('swamp', 'forest')}
EXIT_FIELDS = ('exit_flags', 'exit_door_open', 'exit_key_item', 'exit_passcode')


def candidates(state, registry, first, family, headings, entrance=None):
    rooms = state['rooms']
    ids = set(state['country_expansion_v1']['country_rooms'][str(first)])
    country = next(a for a in registry.values() if a['vnum_start'] == first)
    if country.get('prototype'):
        raise ValueError('Country area is not live')
    ids = {v for v in ids if country['vnum_start'] <= v <= country['vnum_end']
           and str(v) in rooms and rooms[str(v)].get('enabled', True)}
    # Start at the public mainland end; traverse only ordinary country exits.
    start = first + 24
    highway = next((a for a in registry.values() if a['name'].casefold() == 'mainland road network'), None)
    if start not in ids or not highway or not any(
            highway['vnum_start'] <= dest <= highway['vnum_end']
            and rooms.get(str(dest), {}).get('exits', {}).get(OPPOSITE_DIRECTION[d]) == start
            and not rooms[str(start)].get('exit_flags', {}).get(d)
            and not rooms[str(dest)].get('exit_flags', {}).get(OPPOSITE_DIRECTION[d])
            for d, dest in rooms[str(start)]['exits'].items()):
        raise ValueError('Missing public country approach')
    seen = {start}; q = deque([start])
    while q:
        v = q.popleft(); room = rooms[str(v)]
        for d, dest in room['exits'].items():
            if dest not in ids or dest in seen or room.get('exit_flags', {}).get(d):
                continue
            other = rooms[str(dest)]; rev = OPPOSITE_DIRECTION[d]
            if other['exits'].get(rev) != v or other.get('exit_flags', {}).get(rev):
                continue
            if other.get('apartment') or other.get('player_shop') or any(f.startswith('temple_') for f in other.get('flags', [])):
                continue
            seen.add(dest); q.append(dest)
    for biome in TERRAIN.get(family, ('forest',)):
        result = []
        for v in sorted(seen):
            room = rooms[str(v)]
            if v < first+25 or room.get('biome') != biome or 'road' in room['name'].casefold():
                continue
            if room.get('name', '').endswith('Entrance'):
                continue
            for d in headings:
                if any(d in room.get(f, {}) for f in ('exits', *EXIT_FIELDS)):
                    continue
                if entrance is not None and any(OPPOSITE_DIRECTION[d] in entrance.get(f, {}) for f in ('exits', *EXIT_FIELDS)):
                    continue
                result.append((v,d))
        if result:
            return result
    raise ValueError('No reachable neutral wilderness entrance for '+family)


def relocate(state, registry, records, specs, headings, rng):
    """Preserve room/NPC IDs and all unrelated exits when moving old entrances."""
    rooms = state['rooms']
    for family, rec in records.items():
        old, direction, base = rec['anchor'], rec['direction'], rec['first']
        origin = rooms[str(old)]; entry = rooms[str(base)]; reverse = OPPOSITE_DIRECTION[direction]
        if (origin['exits'].get(direction) != base or entry['exits'].get(reverse) != old
                or origin.get('exit_flags', {}).get(direction) != ['hidden']):
            raise ValueError('Custom or missing original sanctuary entrance: '+family)
        del origin['exits'][direction]; del entry['exits'][reverse]
        for f in EXIT_FIELDS:
            origin.get(f, {}).pop(direction, None)
            entry.get(f, {}).pop(reverse, None)
        anchor, d = rng.choice(candidates(state, registry, specs[family][0], family, headings, entry))
        rooms[str(anchor)]['exits'][d] = base
        rooms[str(anchor)].setdefault('exit_flags', {})[d] = ['hidden']
        entry['exits'][OPPOSITE_DIRECTION[d]] = anchor
        entry['description'] = entry['description'].replace('away from the road', 'through the wilderness')
        rec.update(anchor=anchor, direction=d)
