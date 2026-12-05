"""Narrow commissioned-world repairs; never overwrite custom rooms or exits."""
from copy import deepcopy
from pathlib import Path
import shutil
import tempfile

from data_villages import VILLAGES

# Regional names without the repetitive country-name prefixes.
ROAD_NAMES = {
    32501: 'Bamboo Road', 33001: 'Cedarwood Road', 33501: 'Dune Road',
    34001: 'Thunder Ridge Road', 34501: 'Granite Road', 35001: 'Rainwater Road',
    35501: 'Cascade Road', 36001: 'Spiral Coast Road', 36501: 'Echo Road',
    37001: 'Frostwind Road', 37501: 'Hot Springs Road',
    38001: 'Mistveil Road', 38501: 'Moonstone Road',
}
PATH_NAMES = {
    'leaf': 'Forest Training Path', 'stone': 'Rocky Training Path',
    'water': 'Mistveil Training Path', 'cloud': 'Thundercrest Training Path',
    'sand': 'Dune Training Path', 'grass': 'Bamboo Training Path',
    'rain': 'Rainwater Training Path', 'waterfall': 'Cascade Training Path',
    'sound': 'Echo Training Path', 'frost': 'Frostwind Training Path',
    'hotwater': 'Steam Training Path', 'moon': 'Moonstone Training Path',
    'whirlpool': 'Spiral Coast Training Path',
}
MARKER = '.village_shop_roads_15_571.json'


def plan(state, custom, spawn):
    """Update only known commissioned labels; preserve existing shop layout."""
    rooms = state.get('rooms', {})
    for first, title in ROAD_NAMES.items():
        for v in range(first, first+25):
            r = rooms.get(str(v), {})
            name = r.get('name', '')
            if name == 'Country Road' or name.startswith('Country Road - '):
                r['name'] = title + name[len('Country Road'):]
                desc = r.get('description', '')
                if desc.startswith('The country road leads'):
                    r['description'] = desc.replace('The country road', f'The {title}', 1)
    for village, title in PATH_NAMES.items():
        start = VILLAGES[village]['starting_room_vnum']
        for v in range(start+38, start+43):
            r = rooms.get(str(v), {})
            if r.get('name', '').casefold() == 'a dirt path':
                r['name'] = title
    for v, old, label in ((5034, 'Sand', 'Mist'), (85034, 'Sand', 'Moon'),
                          (80034, 'Stone', 'Whirlpool')):
        r = rooms.get(str(v), {})
        if r.get('name') == f'&M{old} Village General Store - Jobs Shop':
            r['name'] = f'&M{label} Village General Store - Jobs Shop'
    # The Mist and Moon markets inherited Sand's titles; the clone pass
    # also repeated the market's thematic word in several side streets.
    markets = {'stone': 'Quarry', 'water': 'Oasis', 'cloud': 'Sky',
               'sand': 'Oasis', 'grass': 'Meadow', 'rain': 'Canal',
               'waterfall': 'River', 'sound': 'Resonance', 'frost': 'Snow',
               'hotwater': 'Spring', 'moon': 'Oasis'}
    for village, old in markets.items():
        start = VILLAGES[village]['starting_room_vnum']
        new = {'water': 'Harbor', 'moon': 'Moonlight'}.get(village, old)
        replacements = {f'{old} Market Street': f'{new} Market Street'}
        for direction in ('Eastern', 'Western'):
            for duplicate in (f'{old} {old}', old):
                replacements[f'{direction} {duplicate} Market Street'] = f'{direction} {new} Market Street'
        for v in range(start+744, start+763):
            r = rooms.get(str(v), {})
            if r.get('name') in replacements:
                r['name'] = replacements[r['name']]
    return state, custom, spawn


def install_once():
    import storage
    root = Path(storage.DATA_DIR)
    if (root / MARKER).exists():
        return False
    state = storage.load_world_state()
    if not state.get('country_expansion_v1', {}).get('village_clones'):
        return False
    output = plan(state, storage.load_custom_templates(), storage.load_spawn_points())
    files = ('world_state.json','templates.json','spawn_points.json')
    backup = Path(tempfile.mkdtemp(prefix='before-shop-roads-', dir=root))
    for name in files:
        if (root/name).exists():
            shutil.copy2(root/name, backup/name)
    try:
        storage.save_world_state(output[0])
        storage.save_custom_templates(output[1])
        storage.save_spawn_points(output[2])
        storage._atomic_write_json(str(root/MARKER), {'version':15571,'backup':backup.name})
    except BaseException:
        for name in files:
            if (backup/name).exists():
                shutil.copy2(backup/name, root/name)
            else:
                (root/name).unlink(missing_ok=True)
        raise
    return True


def stock_general_stores():
    """Stock actual spawned general merchants in village shops, not only legacy IDs."""
    import combat, farming, shop_flags, storage, world
    seeds = farming.register_seeds()
    # Identify the actual merchants from registered village shop spawn points.
    candidates = set()
    # Include builder-placed general merchants in named general stores.
    for point in storage.load_spawn_points().get('points', {}).values():
        if point.get('kind') != 'mob':
            continue
        room = world.WORLD.get(point['room_vnum'])
        if room and 'general store' in room.name.casefold() and not room.player_shop:
            candidates.add(point['vnum'])
    count = 0
    for vnum in candidates:
        t = combat.MOB_TEMPLATES.get(vnum)
        if not shop_flags.is_shopkeeper_template(t) or shop_flags.specialty_from_flags(t) != 'general':
            continue
        stock = t.setdefault('shop_items', [])
        for seed in seeds:
            if seed not in stock:
                stock.append(seed)
        count += 1
    return count
