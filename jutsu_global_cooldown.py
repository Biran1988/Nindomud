"""Sequential active-jutsu queue; unlimited FIFO waiting commands per live session."""
import time
from collections import deque

DURATION_SECONDS = 2.0
COOLDOWN_KEY = "_global_jutsu_cooldown"

# Passive skills, out-of-combat utility skills, stance/mode toggles and
# maintenance commands should not interrupt combat's jutsu cadence.
EXEMPT_TYPES = frozenset({
    "combat_passive", "counter", "silent_genjutsu_passive",
    "numbered_attack_scroll",
    "general_utility", "track", "track_upgrade", "work_clone", "room_trap",
    "stance", "dual_wield", "mist", "sabre_buff", "hyuga_mode", "eight_gate",
    "six_paths_mode", "chisei",
})
EXEMPT_KEYS = frozenset({"soto uke", "weapon expert"})


def applies(jutsu_key: str, target_words) -> bool:
    import data_jutsu

    jutsu = data_jutsu.JUTSU.get(jutsu_key)
    if not jutsu or jutsu_key in EXEMPT_KEYS:
        return False
    if jutsu.get("jutsu_type") in EXEMPT_TYPES:
        return False
    # Dismissing an already active Mangekyo flame is not a new cast.
    if (jutsu_key == "amaterasu" and target_words
            and target_words[0].casefold() == "extinguish"):
        return False
    # Closing an existing pocket is a release, not a new cast.
    if (jutsu_key == "kamui pocket dimension" and target_words
            and target_words[0].casefold() in {"close", "collapse", "dismiss"}):
        return False
    return True


def mastery(session, key):
    import data_jutsu
    if key == "_personal_jutsu":
        value = getattr(session.player, "custom_jutsu_mastery", 0)
    else:
        name = data_jutsu.JUTSU.get(key, {}).get("display_name", "")
        value = session.player.skill_proficiencies.get(name, 0)
    return max(0, min(100, value)) / 100.0


def mastery_factor(session, key):
    return 1.0 - 0.25 * mastery(session, key)


def native_windup(session, key):
    """Only routes that actually start a native hand-sign cast bypass recovery."""
    import data_jutsu, data_handsigns, commands
    if key == "_personal_jutsu":
        drawbacks = (getattr(session.player, "custom_jutsu", None) or {}).get("drawbacks", ())
        return "cast2" in drawbacks or "cast5" in drawbacks
    art = data_jutsu.JUTSU.get(key, {})
    if not art or not data_handsigns.has_handsigns(art):
        return False
    if key == "kamui limb removal":
        return True
    if commands.has_silent_genjutsu(session.player):
        return False
    return art.get("jutsu_type") in {
        None, "attack", "area", "ambush", "mirror", "sevenfold", "illusion_walk",
        "weapon_art", "disguise", "item_illusion", "item_decoy", "room_sleep",
        "mangekyo_tsukuyomi", "mangekyo_amaterasu", "mangekyo_izanami",
        "mangekyo_kekkei_no_me",
    }


def busy(session):
    action = getattr(session, "pending_action", None)
    return (getattr(session, "pending_cast", None) is not None
            or (action is not None and action.get("label") in {
                "custom jutsu", "water release: glue technique"}))


def ready(session, now=None, key=None):
    now = time.time() if now is None else now
    if busy(session):
        return False
    # Keep the head queued until its own technique is ready, too.
    if key is not None and session.player.cooldowns.get(key, 0.0) > now:
        return False
    if key is not None and native_windup(session, key):
        return True
    remaining = session.player.cooldowns.get(COOLDOWN_KEY, 0.0) - now
    reduction = DURATION_SECONDS * (1.0 - mastery_factor(session, key)) if key else 0
    return remaining <= reduction


def clear(session):
    session.queued_jutsu = None


def _opponent(session):
    return getattr(session, "pvp_target", None) or getattr(session, "combat_target", None)


def _alive_in_room(target, room):
    if target is None:
        return True
    if hasattr(target, "player"):
        player = target.player
        return (player is not None and player.health > 0 and player.room_vnum == room
                and getattr(getattr(target, "state", None), "name", "PLAYING") == "PLAYING")
    import combat
    return (getattr(target, "health", 0) > 0 and getattr(target, "room_vnum", None) == room
            and any(m is target for m in combat.mobs_in_room(room)))


def _queue_art(session, key):
    import data_jutsu
    if key == "_personal_jutsu":
        import custom_jutsu
        design = getattr(session.player, "custom_jutsu", None)
        if design:
            return custom_jutsu.tech(session.player, design)
    return data_jutsu.JUTSU.get(key, {})


def _needs_opponent(session, key):
    if key == "_personal_jutsu":
        return (getattr(session.player, "custom_jutsu", None) or {}).get("mode") == "instant"
    art = _queue_art(session, key)
    return (art.get("damage") is not None or art.get("jutsu_type") in {
        "attack", "ambush", "area", "thrown", "blade_strike", "fan_art",
        "instant_kill", "sealing", "beast_bomb", "illusion_walk", "trap",
        "mangekyo_tsukuyomi", "mangekyo_amaterasu", "mangekyo_kamui_pocket_dimension",
        "mangekyo_kamui_limb_removal", "mangekyo_izanami", "mirror", "sevenfold",
    } or key == "reaper death seal")


def _explicit_mob(session, key, words):
    # These ordinary combat routes use the same mob-first indexed lookup
    # as the command handler. Special syntax (fan directions, seals, etc.)
    # remains with its own handler.
    art = _queue_art(session, key)
    if not words or not _needs_opponent(session, key) or art.get("jutsu_type") not in {
        None, "attack", "ambush", "area", "thrown", "blade_strike",
    } or key == "_personal_jutsu":
        return None
    import combat
    return combat.find_mob(session.player.room_vnum, " ".join(words))


def _discard_stale_heads(session):
    """A dead/departed opponent must not strand a later, valid command.

    Discard only invalid entries at the front. An out-of-combat entry or a
    new fight in the same room can continue without moving or retargeting
    attacks that were queued for the previous opponent.
    """
    waiting = getattr(session, "queued_jutsu", None)
    if not waiting:
        return
    room = session.player.room_vnum
    import combat
    while waiting:
        key, words, _, queued_room, opponent = waiting[0]
        if queued_room != room:
            clear(session)
            return
        if opponent is None or (_alive_in_room(opponent, room)
                and (words or busy(session) or _opponent(session) is None or _opponent(session) is opponent
                     or (not hasattr(opponent, "player") and combat.is_engaged(session, opponent)))):
            return
        waiting.popleft()
    clear(session)


def queue_or_wait(session, key, words, callback):
    """Return True when the input was queued, never emit countdown chatter."""
    if getattr(session, "_dispatching_queued_jutsu", False):
        return False
    # Preserve the rite handler's staff exemption and emergency release
    # path. The handler still enforces all normal mortal restrictions.
    if key in {"reaper death seal", "reverse reaper seal"}:
        import reaper_seal
        if reaper_seal._immortal(session) or (key == "reverse reaper seal"
                and reaper_seal.imprisoned(session.player)):
            return False
    _discard_stale_heads(session)
    if ready(session, key=key) and not getattr(session, "queued_jutsu", None):
        return False
    opponent = None
    if _needs_opponent(session, key):
        if words:
            opponent = _explicit_mob(session, key, words)
        else:
            opponent = _opponent(session)
            cast = getattr(session, "pending_cast", None)
            target = getattr(cast, "target", None)
            if not _alive_in_room(opponent, session.player.room_vnum):
                opponent = None
            if not opponent and getattr(cast, "start_combat_on_resolve", False) and _alive_in_room(target, session.player.room_vnum):
                opponent = target
    if getattr(session, "queued_jutsu", None) is None:
        session.queued_jutsu = deque()
    session.queued_jutsu.append((key, list(words), callback, session.player.room_vnum, opponent))
    return True


def track(session, key):
    """A native windup owns the cast until its actual resolution pulse."""
    if busy(session):
        session.jutsu_inflight = (key, getattr(session, "pending_cast", None),
                                  getattr(session, "pending_action", None))
    else:
        start(session)


def process(session, now=None):
    """Run after cast/action resolution; never count down a waiting command."""
    now = time.time() if now is None else now
    inflight = getattr(session, "jutsu_inflight", None)
    if inflight and not busy(session):
        session.jutsu_inflight = None
        start(session, now)
    _discard_stale_heads(session)
    waiting = getattr(session, "queued_jutsu", None)
    if not waiting:
        return
    key, words, callback, room, opponent = waiting[0]
    player = session.player
    import combat, status_effects, whirlpool_fuinjutsu, healing_channel
    if (player.room_vnum != room or player.health <= 0 or player.downed_by
            or player.reaper_seal_id):
        clear(session)
        return
    # Temporary control interrupts the current cast, not the remaining queue.
    if (player.position == "sleeping" or "personal_sealed" in player.active_status_effects
            or combat._is_action_blocked(player)
            or any(status_effects.EFFECT_DEFS.get(name, {}).get("blocks_jutsu")
                   for name in player.active_status_effects)
            or whirlpool_fuinjutsu.blocked_jutsu(player, _queue_art(session, key), now=now)
            or status_effects.has_effect(player.active_status_effects, "silenced")):
        return
    if healing_channel.active(session) and key not in healing_channel.KEYS.values():
        return
    if not ready(session, now, key):
        return
    # An interrupted opening cast may not have started combat yet. Restore
    # the captured target only for a queued offensive command with no explicit target.
    if not words and opponent is not None and _opponent(session) is not opponent:
        import data_jutsu
        art = data_jutsu.JUTSU.get(key, {})
        if art.get("damage") is not None or art.get("jutsu_type") in {"attack", "ambush", "area", "thrown", "blade_strike", "fan_art", "instant_kill"}:
            if hasattr(opponent, "player"):
                words = [opponent.player.name]
            else:
                matches = [mob for mob in combat.mobs_in_room(room)
                           if opponent.name.casefold() in mob.name.casefold()]
                index = next((i for i, mob in enumerate(matches, 1) if mob is opponent), None)
                if index is not None:
                    words = [f"{index}.{opponent.name}"]
    if words and opponent is not None and not hasattr(opponent, "player"):
        # The original indexed target may have shifted when another mob died.
        # Rebuild the argument from the stored live instance, not its old index.
        matches = [mob for mob in combat.mobs_in_room(room)
                   if opponent.name.casefold() in mob.name.casefold()]
        index = next((i for i, mob in enumerate(matches, 1) if mob is opponent), None)
        if index is not None:
            words = [f"{index}.{opponent.name}"]
    waiting.popleft()
    if not waiting:
        clear(session)
    # Let the selected head execute even when more commands are waiting.
    session._dispatching_queued_jutsu = True
    try:
        callback(session, key, words)
    finally:
        session._dispatching_queued_jutsu = False


def snapshot(session) -> tuple:
    """Inspect all common cast-start markers without altering combat."""
    player = session.player
    return (
        dict(player.cooldowns),
        player.health, player.chakra, player.stamina,
        list(player.inventory),
        dict(player.active_status_effects),
        getattr(session, "pending_cast", None),
        getattr(session, "pending_action", None),
    )


def succeeded(session, before: tuple) -> bool:
    """True if the engine actually started or resolved an active ability."""
    player = session.player
    (cooldowns_before, health, chakra, stamina,
     inventory, effects, pending_cast, pending_action) = before
    # The timer itself must not count as proof of a successful cast.
    cooldowns_before.pop(COOLDOWN_KEY, None)
    cooldowns_now = {k: v for k, v in player.cooldowns.items()
                     if k != COOLDOWN_KEY}
    if cooldowns_before != cooldowns_now:
        return True
    if (player.health, player.chakra, player.stamina) != (health, chakra, stamina):
        return True
    if list(player.inventory) != inventory:
        return True
    if dict(player.active_status_effects) != effects:
        return True
    if getattr(session, "pending_cast", None) is not pending_cast:
        return True
    if getattr(session, "pending_action", None) is not pending_action:
        return True
    return False


def start(session, now=None) -> None:
    now = time.time() if now is None else now
    player = session.player
    player.cooldowns[COOLDOWN_KEY] = max(
        player.cooldowns.get(COOLDOWN_KEY, 0.0),
        now + DURATION_SECONDS,
    )
