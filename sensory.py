"""General chakra sensing pulse; independent of custom jutsu and local stealth toggle."""
from collections import deque
import time

SKILL = "Sensory Detect"
KEY = "sensory_pulse"
COOLDOWN = 15


def rank(player):
    # Rank I starts at first practice; the final rank requires full mastery.
    pct = player.skill_proficiencies.get(SKILL, 0)
    return 1 + sum(pct >= threshold for threshold in (25, 50, 75, 100))


def distances(rooms, origin, radius):
    if rooms.get(origin) is None:
        return {}
    visited = {origin: 0}
    queue = deque([origin])
    while queue:
        here = queue.popleft()
        if visited[here] >= radius:
            continue
        room = rooms.get(here)
        for target in room.exits.values():
            neighbor = rooms.get(target)
            if target in visited or neighbor is None or not getattr(neighbor, 'enabled', True):
                continue
            visited[target] = visited[here] + 1
            queue.append(target)
    return visited


def contacts(session, rooms, sessions, radius):
    from staff_invisibility import hidden_player
    player = session.player
    reachable = distances(rooms, player.room_vnum, radius)
    found = []
    for other in sessions:
        target = getattr(other, 'player', None)
        if (other is session or target is None or target is player or target.health <= 0
                or getattr(getattr(other, 'state', None), 'name', 'PLAYING') != 'PLAYING'
                or hidden_player(player, target) or target.room_vnum not in reachable):
            continue
        found.append((reachable[target.room_vnum], target.name))
    return sorted(set(found), key=lambda item: (item[0], item[1].casefold()))


def report(session):
    import world
    tier = rank(session.player)
    radius = tier * 5
    from session import ACTIVE_SESSIONS
    found = contacts(session, world.WORLD, getattr(session, "active_sessions", lambda: ACTIVE_SESSIONS)(), radius)
    session.send(f"&CSensory Rank {tier}/5 -- Chakra signatures within {radius} rooms:&x")
    for steps, name in found:
        session.send(f'  &W{name}&x - {"here" if steps == 0 else str(steps) + " room(s) away"}')
    if not found:
        session.send("You sense no other shinobi within range.")


def command(session, args):
    import combat, data_jutsu, skill_training, world, jutsu_balance, whirlpool_fuinjutsu
    import healing_channel, status_effects
    player = session.player
    if args and args[0].lower() == 'detect':
        import commands
        return commands.cmd_use_jutsu(session, 'sensory detect', args[1:])
    if args and args[0].lower() in ('on', 'off') and len(args) == 1:
        import commands
        return commands.cmd_use_jutsu(session, 'sensory detect', args)
    if args and args != ['scan']:
        session.send('Usage: sensory [scan|on|off]')
        return
    info = data_jutsu.JUTSU['sensory detect']
    if (player.level < 20 or SKILL not in player.learned_skills
            or skill_training.needs_first_practice(player, SKILL)):
        session.send('Learn and practice Sensory Detect at level 20 first.')
        return
    if (player.health <= 0 or player.reaper_seal_id or combat._is_action_blocked(player)
            or status_effects.has_effect(player.active_status_effects, 'silenced')
            or status_effects.has_effect(player.active_status_effects, 'personal_sealed')
            or whirlpool_fuinjutsu.blocked_jutsu(player, info)
            or getattr(session, 'pending_cast', None) or healing_channel.active(session)):
        session.send('You cannot concentrate on sensing chakra right now.')
        return
    now = time.time()
    if player.cooldowns.get(KEY, 0) > now:
        return
    cost = jutsu_balance.cast_cost(player, info, 'chakra')
    if player.chakra < cost:
        session.send('You do not have enough Chakra.')
        return
    player.chakra -= cost
    player.cooldowns[KEY] = now + COOLDOWN
    report(session)
    combat.grow_skill_from_usage(player, SKILL, session=session)
