"""Shared bridge repair jobs. Leave saved room exits intact."""
import json
import logging
from pathlib import Path
import random
import time
import uuid

import inventory
import lumberjack
import storage

WOOD = {row[0].casefold(): value for row, value in zip(lumberjack.FIND_TABLE, (1, 2, 3, 5, 7, 10, 12))}
GOAL = 40
INTERVAL = 6 * 3600
_state = None
_path = None


def _write(state):
    global _state
    storage._atomic_write_json(str(_path), state)
    _state = state


def load():
    global _state, _path
    _path = Path(storage.DATA_DIR) / 'bridge_events.json'
    _state = None
    if not _path.exists():
        return
    state = json.loads(_path.read_text(encoding='utf-8'))
    # A player save is the commit point for a delivery interrupted by a crash.
    if 'pending' in state:
        pending = state.pop('pending')
        player = Path(storage.player_path(pending['name']))
        if player.exists() and json.loads(player.read_text(encoding='utf-8')).get('bridge_receipt') == pending['receipt']:
            state = pending['next']
        _write(state)
    else:
        _state = state


def sites(rooms):
    import mainland_road_names
    for v, room in rooms.items():
        if not room.enabled:
            continue
        named = (v, room.name) in ((24003, 'Kannabi Bridge - Bridge Span'), (24023, 'Tenchi Bridge - Bridge Span'))
        if not named and not ('Wooden Bridge' in room.name or 'A wooden bridge marks' in room.description):
            continue
        if not named and not mainland_road_names.known_name(v, room.name):
            continue
        banks = [n for d,n in room.exits.items() if n in rooms and rooms[n].enabled
                 and v in rooms[n].exits.values() and 'hidden' not in room.exit_flags.get(d, [])
                 and (named or mainland_road_names.known_name(n, rooms[n].name))]
        if len(set(banks)) == 2:
            yield dict(span=v, name=room.name, banks=banks)


def blocked(destination):
    return bool(_state and _state.get('span') == destination)


def crew(vnum):
    return bool(_state and vnum in _state.get('banks', ()))


def status():
    if not _state or 'span' not in _state:
        return 'All event bridges are open.'
    return (f"&Y{_state['name']} is closed due to {_state['cause']}. "
            f"Repairs: {_state['progress']}/{GOAL}.&x Bring chopped wood to the crew on either bank. HELP BRIDGE.")


def tick(broadcast, now=None):
    import weather
    import world
    now = time.time() if now is None else now
    try:
        if _path != Path(storage.DATA_DIR) / 'bridge_events.json':
            load()
        if _state is None:
            _write({'due': now + INTERVAL})
            return
        if 'span' in _state or now < _state['due']:
            return
        storm = weather.CURRENT_WEATHER in ('storm', 'rain', 'snow')
        if random.random() >= (0.5 if storm else 0.15):
            _write({'due': now + INTERVAL})
            return
        choices = list(sites(world.WORLD.rooms))
        if not choices:
            _write({'due': now + INTERVAL})
            return
        event = random.choice(choices)
        cause = {'storm':'storm damage', 'rain':'flooding', 'snow':'heavy snow'}.get(weather.CURRENT_WEATHER, 'sabotage')
        _write(dict(event, cause=cause, progress=0, contributions={}))
        broadcast(status())
    except Exception:
        logging.exception('Bridge event check failed')


def command(session, args):
    """Check public bridge closures or deliver lumber to a construction crew."""
    global _state
    import commands
    player = session.player
    words = ' '.join(args).casefold().split()
    if not words or words == ['status']:
        session.send(status())
        return
    if words[0] != 'give':
        session.send('Usage: BRIDGE STATUS | BRIDGE GIVE <wood type|all> [quantity]')
        return
    if not crew(player.room_vnum):
        session.send('There is no construction crew here. ' + status())
        return
    if getattr(session, 'combat_target', None) or getattr(session, 'pvp_target', None):
        session.send('Finish fighting before delivering wood.')
        return
    words = words[1:]
    limit = len(player.inventory) if words == ['all'] else 1
    if words and words[-1].isdigit() and len(words[-1]) <= 6:
        limit = int(words.pop())
    query = ' '.join(words)
    matches = [k for k in WOOD if query in k] if query else []
    if query not in ('wood', 'all') and len(matches) != 1:
        session.send('Specify one kind of wood, such as BIRCH or STURDY OAK, or use BRIDGE GIVE ALL.')
        return
    if query in ('wood', 'all'):
        matches = list(WOOD)
    selected = []
    points = 0
    remaining = GOAL - _state['progress']
    for i, item in enumerate(player.inventory):
        if len(selected) >= limit or points >= remaining:
            break
        if item.casefold() in matches:
            selected.append(i)
            points += min(remaining - points, WOOD[item.casefold()])
    if not selected:
        session.send('Carry matching CHOP materials in your inventory first.')
        return
    totals = _state['contributions'].copy()
    key = player.name.casefold()
    prior = totals.get(key, 0)
    totals[key] = prior + points
    done = points == remaining
    updated = ({'due': time.time() + INTERVAL} if done else
               dict(_state, progress=_state['progress'] + points, contributions=totals))
    old = _state
    receipt = uuid.uuid4().hex
    fields = ('inventory','backpack_contents','ryo','mission_points','mission_points_earned_total','bridge_receipt')
    snapshot = {k:getattr(player,k) for k in fields}
    ryo = 100 * points
    mp = totals[key] // 5 - prior // 5
    bonus = ''
    try:
        player.inventory = player.inventory.copy()
        for index in reversed(selected):
            inventory.remove_carried_at(player, index)
        if prior < 10 <= totals[key]:
            medal = "a Bridgewright's Commendation"
            if inventory.add_item(player.inventory, medal)[0]:
                bonus = f" You earn {medal}!"
            else:
                ryo += 1000
                bonus = ' Your inventory is full, so the crew paid a 1,000 ryo bonus.'
        player.ryo += ryo
        player.mission_points += mp
        player.mission_points_earned_total += mp
        player.bridge_receipt = receipt
        _write(dict(old, pending=dict(name=player.name, receipt=receipt, next=updated)))
        storage.save_player(player)
    except Exception:
        for k, value in snapshot.items():
            setattr(player,k,value)
        logging.exception('Delivery cancelled')
        session.send('The crew could not record the delivery. You keep your wood.')
        return
    try:
        _write(updated)
    except OSError:
        # The persisted journal can recover on reboot. Keep live progress correct.
        _state = updated
        logging.exception('Bridge delivery committed with recovery pending')
    session.send(f"The crew takes {len(selected)} piece(s) of wood. +{points} repairs, +{ryo:,} ryo, +{mp} mission points.{bonus}")
    if done:
        commands._broadcast_globally(f"&G{old['name']} has been rebuilt! The crossing is open again.&x")
    else:
        session.send(status())
