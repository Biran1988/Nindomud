"""Ocean exploration and private, persistent player achievements."""
import json
import math
import os
import random
import time
import uuid

import storage
import world

BASE = 8_000_000_000
LIMIT = 8_900_000_000
MAX_ISLANDS = 12
ISLAND_LIFETIME = 300
ENCOUNTER_INTERVAL = 60
UPGRADES = (25000, 50000, 100000)


def _file():
    return os.path.join(storage.DATA_DIR, 'temporary_islands.json')


def is_temporary(vnum):
    return BASE <= vnum < LIMIT


def _materialize(p):
    v = p['room_vnum']
    if world.WORLD.get(v) is None:
        world.WORLD.add_room(world.Room(v, p['name'], 'A remote beach where your boat can berth. A path leads inland.', sector='field', biome='ocean', safe=True))
        world.WORLD.add_room(world.Room(v+1, 'Island Interior', 'Wind-bent trees shelter a quiet clearing.', sector='forest', biome='forest', safe=True))
        world.WORLD.add_room(world.Room(v+2, 'Island Fishing Cove', 'Deep ocean water laps against the rocks.', sector='field', biome='ocean', safe=True))
        world.WORLD.link(v, 'north', v+1)
        world.WORLD.link(v, 'east', v+2)


def temporary_ports():
    try:
        with open(_file(), encoding='utf-8') as f:
            rows = json.load(f)
    except FileNotFoundError:
        return []
    for p in rows:
        _materialize(p)
    return rows


def _save_islands(rows):
    storage.ensure_dirs()
    storage._atomic_write_json(_file(), rows)


def new_island(boat, ports):
    rows = temporary_ports()
    if len(rows) >= MAX_ISLANDS:
        return None
    x = min(19990, max(10, boat['x'] + random.choice((-35, 35))))
    z = min(19990, max(10, boat['z'] + random.choice((-15, 15))))
    if any(math.hypot(x-p['x'], z-p['z']) < 250 for p in ports):
        return None
    token = uuid.uuid4().hex[:10]
    v = BASE + 3*(int(token, 16) % ((LIMIT-BASE)//3))
    if any(world.WORLD.get(i) for i in range(v, v+3)):
        return None
    p = dict(name='Uncharted Island '+token[:6], x=x, z=z, room_vnum=v,
             temporary=True, created=time.time(), visited=False)
    _save_islands(rows+[p])
    _materialize(p)
    return p


def _log(player, message):
    player.captain_log.append({'time': time.time(), 'entry': message})
    del player.captain_log[:-100]


def visit(session, port):
    if port.get('temporary'):
        rows = temporary_ports()
        for p in rows:
            if p['name'] == port['name']:
                p['visited'] = True
        _save_islands(rows)
    _log(session.player, 'Docked at '+port['name'])


def cleanup(sessions):
    import water_travel as ocean
    rows = temporary_ports()
    if not rows:
        return
    # Saved offline characters and live/link-dead sessions all count.
    try:
        players = {p.name.casefold(): p for p in storage.all_players()}
        for s in sessions:
            if getattr(s, 'player', None) and getattr(getattr(s, 'state', None), 'name', '') != 'CLOSED':
                players[s.player.name.casefold()] = s.player
    except (OSError, ValueError):
        return
    occupied = {p.room_vnum for p in players.values()}
    keep = []
    for p in rows:
        v = p['room_vnum']
        moored = any(ocean.state(a).get('docked') == p['name'] and ocean.boat_room_vnum(a) in occupied for a in players.values())
        if moored or occupied.intersection(range(v, v+3)) or (not p['visited'] and time.time()-p['created'] < ISLAND_LIFETIME):
            keep.append(p)
        else:
            for i in range(v, v+3):
                world.WORLD.rooms.pop(i, None)
    if len(keep) != len(rows):
        _save_islands(keep)


def tick(sessions, dt):
    import water_travel as ocean
    for s in sessions:
        p = getattr(s, 'player', None)
        if not p or getattr(getattr(s, 'state', None), 'name', '') != 'PLAYING':
            continue
        b = ocean.state(p)
        if not ocean.is_aboard(p) or b.get('rental_trip') or b.get('docked') or not b.get('course'):
            continue
        s._ocean_elapsed = getattr(s, '_ocean_elapsed', 0)+dt
        if s._ocean_elapsed < ENCOUNTER_INTERVAL:
            continue
        s._ocean_elapsed = 0
        roll = random.random()
        if roll < .20:
            island = new_island(b, ocean.ports())
            if island:
                msg = f"Uncharted land sighted: {island['name']} at X {island['x']:.0f}, Z {island['z']:.0f}. DOCK to investigate."
            else:
                continue
        elif roll < .35:
            b['course'] = None
            b.pop('tracked_port', None)
            msg = 'A sudden squall forces you to anchor. Set a new COURSE when ready.'
        elif roll < .50:
            msg = 'A pod of dolphins escorts your vessel through the waves.'
        else:
            continue
        s.send(msg)
        _log(p, msg)
        storage.save_player(p)
    tick.elapsed = getattr(tick, 'elapsed', 0)+dt
    if tick.elapsed >= 10:
        tick.elapsed = 0
        cleanup(sessions)


def log_command(session, args):
    entries = session.player.captain_log[-20:]
    session.send('Captain\'s log (last 20 events):\n'+'\n'.join(time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime(e['time']))+' '+e['entry'] for e in entries) if entries else 'Your captain\'s log is empty.')


def upgrade(session, args):
    import water_travel as ocean
    p = session.player
    b = ocean.state(p)
    port = ocean._current_port(p)
    if not b.get('owned') or b.get('rental_trip') or not port or port.get('temporary') or b.get('docked') != port['name']:
        session.send('Your permanent boat must be berthed at your current registered harbor.')
        return
    if not ocean._can_act(session):
        return
    tier = b.get('upgrade_tier', 0)
    if tier >= len(UPGRADES):
        session.send('Your boat is fully upgraded.')
        return
    cost = UPGRADES[tier]
    if args != ['buy']:
        session.send(f'Boat upgrade {tier+1}: +10 speed for {cost:,} ryo. BOATUPGRADE BUY to confirm.')
        return
    if p.ryo < cost:
        session.send('Not enough ryo.')
        return
    before = dict(b)
    p.ryo -= cost
    b.update(upgrade_tier=tier+1, cruise_speed=ocean._speed(b)+10)
    try:
        ocean._save(p)
    except (OSError, ValueError):
        p.ryo += cost
        b.clear(); b.update(before)
        session.send('Upgrade could not be saved.')
        return
    session.send(f'Boat upgrade {tier+1} installed. Speed: {ocean._speed(b):g}.')


def record_area(player):
    import areas
    a = areas.find_area_for_vnum(player.room_vnum)
    if a and not a.prototype and a.name not in player.discovered_areas:
        player.discovered_areas.append(a.name)


def record_boss(player, mob, template):
    t = template or {}
    scaling = t.get('leveling_balance') or t.get('temple_balance') or (0,)
    if not (t.get('boss') or 'Boss' in t.get('act_flags', ()) or t.get('_custom_boss_balance') or scaling[0] >= 120):
        return
    key = str(mob.template_vnum)
    row = player.boss_kills.setdefault(key, {'name': mob.name, 'count': 0})
    row['count'] += 1


def exploration(session, args):
    p = session.player
    session.send(f'Areas discovered since tracking began: {len(p.discovered_areas)}\n'+ '\n'.join(sorted(p.discovered_areas)))


def bosskills(session, args):
    rows = session.player.boss_kills.values()
    session.send('Boss defeats since tracking began: '+str(sum(r['count'] for r in rows))+'\n'+'\n'.join(f"{r['name']}: {r['count']}" for r in rows))


def _biran(session):
    import config
    a = getattr(session, 'account', None)
    if a and a.staff_level == 'implementor' and a.name.casefold() == config.ADMIN_NAME.casefold():
        return True
    session.send('Only the primary Implementor may use this command.')
    return False


def playerstats(session, args):
    if not _biran(session):
        return
    import immortal_practice, mission_count
    matches = [p for p, _ in immortal_practice._characters() if p.name.casefold() == ' '.join(args).casefold()]
    if len(matches) != 1:
        session.send('Usage: PLAYERSTATS <exact character name>')
        return
    p = matches[0]
    session.send(f'{p.name}: level {p.level}, NPC kills {p.npc_kills}, missions {mission_count.completed_count(p)}, areas discovered {len(p.discovered_areas)}, boss defeats {sum(r["count"] for r in p.boss_kills.values())}, captain log entries {len(p.captain_log)}')
    session.send('Areas: '+', '.join(p.discovered_areas)+'\nBosses: '+', '.join(f"{r['name']} ({r['count']})" for r in p.boss_kills.values()))


def geometryaudit(session, args):
    if not _biran(session):
        return
    import areas, water_travel
    issues = []
    for v, room in world.WORLD.rooms.items():
        for direction, dest in room.exits.items():
            if world.WORLD.get(dest) is None:
                issues.append(f'{v} {direction}: missing destination {dest}')
    for port in water_travel.ports():
        if world.WORLD.get(port['room_vnum']) is None:
            issues.append(f"{port['name']}: missing room {port['room_vnum']}")
    for a in areas.all_areas().values():
        if a.get('prototype'):
            issues.append(f"Prototype area: {a['name']}")
    session.send(f'Geometry audit: {len(issues)} issue(s).\n'+'\n'.join(issues[:100]))


def oceanstatus(session, args):
    if not _biran(session):
        return
    rows = temporary_ports()
    session.send(f'Temporary islands: {len(rows)}\n'+'\n'.join(f"{p['name']}: X {p['x']:.0f}, Z {p['z']:.0f}, room {p['room_vnum']}" for p in rows))
