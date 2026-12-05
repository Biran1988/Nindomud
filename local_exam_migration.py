"""One-time world-only additions for the existing village trial layouts."""
from copy import deepcopy
from pathlib import Path
import re
import shutil
import tempfile
import storage

MARKER = '.local_exam_routes_15_558.json'
FILES = ('world_state.json', 'templates.json', 'spawn_points.json')
SHIFT = 77500  # Stone layout -> existing island reservation, same Leaf topology.


def themed(value):
    if isinstance(value, list):
        return [themed(v) for v in value]
    if isinstance(value, dict):
        return {k: themed(v) for k, v in value.items()}
    if not isinstance(value, str):
        return value
    replacements = [('Shattered Peaks', 'Spiral Tide Labyrinth'), ('shattered peaks', 'spiral tide labyrinth'),
                    ('Tsuchikage', 'Whirlpool Leader'), ('Hidden Stone', 'Hidden Whirlpool'),
                    ('Granite Avenue', 'Spiral Avenue'), ('Quarry Market Street', 'Tide Market Street'),
                    ('Eastern Quarry', 'Eastern Reef'), ('Western Quarry', 'Western Reef'),
                    ('Akio', 'Kaien'), ('Iwa', 'Uzushio'), ('Stone', 'Whirlpool'),
                    ('stone shinobi', 'Whirlpool shinobi'), ('stone village', 'Whirlpool village'),
                    ('kanji for Earth', 'spiral seal of the Uzumaki')]
    for old, new in replacements:
        value = re.sub(r'\b'+re.escape(old)+r'\b', new, value)
    return value


def plan(state, custom, spawns, baseline):
    state, custom, spawns = map(deepcopy, (state, custom, spawns))
    meta = state['country_expansion_v1']; routes = meta['village_clones']
    rooms = state['rooms']; mobs = state['mobs']; templates = custom.setdefault('mobs', {})
    points = spawns.setdefault('points', {})
    source = baseline['world_state']; original = source['country_expansion_v1']['village_clones']['stone']
    if 'whirlpool' not in routes:
        route = deepcopy(original)
        for field in ('start', 'gate', 'entrance', 'tower', 'arena'):
            route[field] += SHIFT
        route.update(country=36001, direction='south', theme='Spiral Tide Labyrinth', kage='Whirlpool Leader',
                     exam_rooms=[v+SHIFT for v in original['exam_rooms']],
                     mob_map={k:v+SHIFT for k,v in original['mob_map'].items()})
        room_ids = {int(k) for k in source['rooms'] if 2501 <= int(k) <= 3291}
        for old in sorted(room_ids):
            new = old + SHIFT; key = str(new)
            if key in rooms and new != 80001:
                raise ValueError(f'Occupied village room {new}; no migration applied')
            r = themed(deepcopy(source['rooms'][str(old)])); r['vnum'] = new
            r['exits'] = {d:v+SHIFT for d,v in r['exits'].items() if v in room_ids}
            if old == original['gate']:
                r['exits']['south'] = 36001
            if new == 80001:
                stub = rooms.get(key, {})
                if stub.get('name') not in (None, 'Uzushio Sealing Hall', 'Uzushio Kage Chamber'):
                    raise ValueError('Existing island hall is customized; no migration applied')
                r['name'] = 'Uzushio Sealing Hall'
                r['description'] = stub.get('description') or 'The Uzumaki leader oversees the village from a hall carved with spiral seals.'
                r['flags'] = list(dict.fromkeys(r['flags'] + stub.get('flags', [])))
                r['ground_items'] = stub.get('ground_items', [])
                r['programs'] = stub.get('programs', [])
            if new in route['exam_rooms'] and new not in (route['entrance'],route['tower'],route['arena']):
                r['description'] = 'Salt spray drifts over narrow reef paths and spiral-marked tidal pools. Carved seals warn candidates of the treacherous currents.'
                r['sector'] = 'field'
                # use an existing supported biome rather than creating one
                r['biome'] = 'forest'; r['flags'] = [f for f in r['flags'] if not f.startswith('biome_')] + ['biome_forest']
            rooms[key] = r
        for old in original['mob_map'].values():
            new = old+SHIFT; key = str(new)
            if key in mobs or key in templates:
                raise ValueError(f'Occupied village mob {new}; no migration applied')
            t = themed(deepcopy(source['mobs'][str(old)])); mobs[key] = t; templates[key] = deepcopy(t)
        for p in baseline['spawn_points']['points'].values():
            if p['room_vnum'] in room_ids and p['vnum'] in original['mob_map'].values():
                q = deepcopy(p); q['room_vnum'] += SHIFT; q['vnum'] += SHIFT
                points[f"mob:{q['vnum']}:{q['room_vnum']}"] = q
        country = rooms['36001']; country['exits']['north'] = route['gate']
        meta['borders'].pop('80001', None); meta['borders'][str(route['gate'])] = ['south','genin']
        group = meta['groups']['36001']; group['allowed'] = sorted(set(group['allowed'])-{80001}|{route['gate']})
        group['targets'].pop('80001', None); group['targets'][str(route['gate'])] = 'Village gate'
        routes['whirlpool'] = route
    # Every existing local exam needs both guaranteed scroll sources.
    for village, route in routes.items():
        if not all(str(route[f]) in rooms for f in ('entrance','tower','arena')):
            raise ValueError(f'Missing current trial rooms for {village}')
        for guardian, offset in ((6900,1),(6901,3)):
            place=route['entrance']+offset
            if place not in route['exam_rooms'] or str(place) not in rooms:
                raise ValueError(f'Missing guardian room for {village}')
            points.setdefault(f'mob:{guardian}:{place}', dict(kind='mob',vnum=guardian,room_vnum=place,total_cap=1,per_period_cap=1))
    return state, custom, spawns


def install_once():
    dest = Path(storage.DATA_DIR)
    if (dest/MARKER).exists():
        return False
    import village_world_payload
    state = storage.load_world_state()
    if not state.get('country_expansion_v1', {}).get('village_clones'):
        return False
    output = plan(state, storage.load_custom_templates(), storage.load_spawn_points(), village_world_payload.load()['world'])
    backup=Path(tempfile.mkdtemp(prefix='before-local-exams-',dir=dest))
    for name in FILES:
        if (dest/name).exists(): shutil.copy2(dest/name,backup/name)
    try:
        storage.save_world_state(output[0]); storage.save_custom_templates(output[1]); storage.save_spawn_points(output[2])
        storage._atomic_write_json(str(dest/MARKER), {'version':15558,'backup':backup.name})
    except BaseException:
        for name in FILES:
            if (backup/name).exists(): shutil.copy2(backup/name,dest/name)
            else: (dest/name).unlink(missing_ok=True)
        raise
    return True
