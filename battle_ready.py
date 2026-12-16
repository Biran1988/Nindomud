"""Per-character Battle Ready macro for ordinary combat preparation.

Never grants or bypasses an ability: each option calls the real existing
jutsu/skill command (with its normal costs, cooldowns and practice gate).
Already-active effects are skipped, so repeated BATTLE READY cannot
accidentally switch any toggle off or refresh a paid buff.
"""
import time

# Existing default preparations stay unchanged. Extra learned jutsu are opt-in.
# Advanced bloodline/tailed-beast modes retain their real activation gates.
# Mutually exclusive stances are ordered strongest first; never replace an
# already active stance. Hand-sign casts go last so they cannot interrupt buffs.
BARRIERS = ("fortress barrier", "reinforced barrier", "barrier")
OPTIONS = (
    ("sanctuary", True),
    *((key, True) for key in BARRIERS),
    ("elemental shield", True),
    ("focused mind", True),
    ("sensory detect", True),
    ("samurai sabre", True),
    ("eight gates", False),
    ("sharingan", False),
    ("byakugan", False),
    ("celestial byakugan", False),
    ("tenseigan chakra mode", False),
    ("sage mode", False),
    ("six paths mode", False),
    ("tailed beast mode", False),
    ("bijuu cloak", False),
    ("susanoo", False),
    ("kamui intangibility", False),
    ("sanchin dachi", False),
    ("neko ashi dachi", False),
    ("kihon dachi", False),
    ("silent movement", False),
    ("camouflage", False),
    ("chisei", False),
    ("hidden mist jutsu", False),
)

OPTION_DEFAULTS = dict(OPTIONS)
ALIASES = {
    "sanc": "sanctuary",
    "focus": "focused mind",
    "sensory": "sensory detect",
    "sabre": "samurai sabre",
    "gates": "eight gates",
    "gate": "eight gates",
    "sage": "sage mode",
    "eyes": "sharingan",
    "mist": "hidden mist jutsu",
    "sixpaths": "six paths mode",
    "six paths": "six paths mode",
    "beast mode": "tailed beast mode",
    "tailed beast": "tailed beast mode",
    "cloak": "bijuu cloak",
    "tenseigan": "tenseigan chakra mode",
    "celestial": "celestial byakugan",
    "intangibility": "kamui intangibility",
}


def settings(player):
    """Return effective settings; older character files have sensible defaults."""
    overrides = getattr(player, "battle_ready_settings", None) or {}
    return {key: bool(overrides.get(key, default)) for key, default in OPTIONS}


def _active(player, key):
    import general_skills
    if key in ("focused mind", "sensory detect", "silent movement", "camouflage"):
        return general_skills.active(player, general_skills.EFFECT_KEYS[key])
    if key in BARRIERS or key in general_skills.DEFENSIVE_TOGGLES:
        return key.replace(" ", "_") in player.active_status_effects
    if key == "samurai sabre":
        return bool(player.samurai_sabre_active)
    if key == "eight gates":
        import eight_gates
        return eight_gates.active(player) > 0
    if key == "sharingan":
        return bool(player.sharingan_active)
    if key == "byakugan":
        return bool(player.byakugan_active)
    if key == "celestial byakugan":
        return bool(player.celestial_byakugan_active)
    if key == "tenseigan chakra mode":
        return bool(player.tenseigan_active)
    if key == "six paths mode":
        return bool(player.six_paths_active)
    if key == "tailed beast mode":
        return bool(player.tailed_beast_mode_active)
    if key == "bijuu cloak":
        # Never replace a stronger Bijuu form with the weaker cloak.
        return getattr(player, "bijuu_form", 0) >= 2
    if key in ("sanchin dachi", "neko ashi dachi", "kihon dachi"):
        return player.taijutsu_stance == key
    if key == "kamui intangibility":
        return getattr(player, "kamui_intangibility_rounds_left", 0) > 0
    if key == "hidden mist jutsu":
        import hidden_mist
        # A caster may still maintain mist in a room they have left.
        return hidden_mist.owned_room(player) is not None
    if key == "sage mode":
        import sage_mode
        return bool(sage_mode.active_contract(player))
    if key == "susanoo":
        import susanoo
        return bool(susanoo.active(player))
    if key == "chisei":
        return "chisei" in player.active_status_effects
    return False


def _available(player, key):
    """Check what the player genuinely learned, without exposing hidden bloodlines."""
    import combat
    import data_jutsu
    import skill_training
    if key in ("celestial byakugan", "tenseigan chakra mode"):
        import hyuga
        return (hyuga.unlocked(player, key)
                and not skill_training.needs_first_practice(
                    player, data_jutsu.JUTSU[key]["display_name"]))
    if key in data_jutsu.JUTSU:
        jutsu = data_jutsu.JUTSU[key]
        available = bool(combat._can_use_jutsu(player, jutsu, key)
                         and not skill_training.needs_first_practice(
                             player, jutsu["display_name"]))
        if key == "kamui intangibility" and not combat._staff_testing_mangekyo(player):
            return available and bool(player.sharingan_active)
        return available
    if key == "sharingan":
        return ((player.bloodline_id == "sharingan" and player.bloodline_tomoe >= 1)
                or combat._staff_testing_mangekyo(player))
    if key == "byakugan":
        import hyuga
        return hyuga.unlocked(player, "byakugan")
    if key == "sage mode":
        import sage_mode
        chosen = sage_mode.chosen_contract(player)
        return bool(chosen and player.sage_mastery.get(chosen, 0) >= sage_mode.MASTERY_REQUIRED)
    if key == "susanoo":
        import susanoo
        return susanoo.eligible(player)
    if key == "eight gates":
        import eight_gates
        return bool(eight_gates.highest_safe(player))
    if key == "six paths mode":
        import six_paths
        return six_paths.eligible(player)
    if key == "tailed beast mode":
        import data_tailed_beasts
        return (player.jinchuriki_beast_key in data_tailed_beasts.TAILED_BEASTS_BY_KEY
                and player.jinchuriki_mastery >= 100)
    if key == "bijuu cloak":
        import data_tailed_beasts
        return (player.jinchuriki_beast_key in data_tailed_beasts.TAILED_BEASTS_BY_KEY
                and player.level >= 25 and player.bijuu_control >= 20
                and player.jinchuriki_mastery >= 10)
    return False


def _set_setting(session, name, enabled):
    import storage
    player = session.player
    old = dict(getattr(player, "battle_ready_settings", None) or {})
    updated = dict(old)
    updated[name] = enabled
    player.battle_ready_settings = updated
    try:
        storage.save_player(player)
    except OSError as exc:
        player.battle_ready_settings = old
        session.send(f"&RUnable to save Battle Ready settings: {exc}&x")
        return
    session.send(f"&GBattle Ready: {name.title()} {'ON' if enabled else 'OFF'} (saved).&x")


def _show_config(session):
    player = session.player
    configured = settings(player)
    lines = ["&WBattle Ready configuration&x",
             "  The command attempts enabled, learned buffs in sequence."]
    for name, _ in OPTIONS:
        state = "&GON&x " if configured[name] else "&DOFF&x"
        availability = ("active" if _active(player, name)
                        else "learned" if _available(player, name) else "locked")
        lines.append(f"  {name.title():18s} [{state}]  {availability}")
    lines.extend(("", "Syntax:",
                  "  battle ready                  Activate configured preparations",
                  "  battle ready config           View this menu",
                  "  battle ready <jutsu> on|off    Save one selection",
                  "  config battle ready <jutsu> on|off",
                  "  config battle ready           View this menu",
                  "  battle ready status           Show currently active preparations",
                  "Already active buffs are never toggled off. Chakra and Stamina are",
                  "paid normally; unavailable or unpracticed skills are skipped.",
                  "High-tier eyes, stances, beast modes and Mist are opt-in.",
                  "Stances never replace another active stance; one hand-sign",
                  "cast may be queued at a time."))
    session.send("\n".join(lines))


def _cast(session, key):
    """Call the original implementation, never fake a buff or skip resource checks."""
    import commands
    player = session.player
    if key in BARRIERS:
        commands.cmd_use_jutsu(session, key, [])
    elif key in ("sanctuary", "elemental shield", "focused mind", "sensory detect", "silent movement", "camouflage"):
        commands.cmd_use_jutsu(session, key, ["on"])
    elif key == "samurai sabre":
        commands.cmd_use_jutsu(session, key, [])
    elif key == "eight gates":
        import eight_gates
        eight_gates.command(session, ["safe"])
    elif key == "sharingan":
        commands.cmd_sharingan(session, [])
    elif key == "byakugan":
        import hyuga
        hyuga.cmd_byakugan(session, ["on"])
    elif key in ("celestial byakugan", "tenseigan chakra mode"):
        import hyuga
        hyuga.cast(session, key, ["on"])
    elif key == "six paths mode":
        import six_paths
        six_paths.command(session, ["on"])
    elif key == "tailed beast mode":
        commands.cmd_tailed_beast_mode(session, [])
    elif key == "bijuu cloak":
        import bijuu_chakra
        bijuu_chakra.command(session, ["cloak"])
    elif key in ("sanchin dachi", "neko ashi dachi", "kihon dachi"):
        commands.cmd_use_jutsu(session, key, [])
    elif key in ("kamui intangibility", "hidden mist jutsu"):
        commands.cmd_use_jutsu(session, key, [] if key == "kamui intangibility" else ["on"])
    elif key == "sage mode":
        import sage_mode
        sage_mode.command(session, ["on"])
    elif key == "susanoo":
        import susanoo
        susanoo.command(session, ["on"])
    elif key == "chisei":
        commands.cmd_use_jutsu(session, key, ["on"])


def _prepare(session):
    import combat
    import status_effects
    player = session.player
    if player is None:
        return
    if combat._is_action_blocked(player) or status_effects.has_effect(
            player.active_status_effects, "silenced"):
        session.send("You cannot focus your chakra to prepare for battle right now.")
        return
    if (getattr(session, "pending_cast", None) is not None
            or getattr(session, "pending_action", None) is not None):
        session.send("Finish your current action before using Battle Ready.")
        return
    if getattr(session, "is_busy", lambda: False)():
        session.send("Finish your current action before using Battle Ready.")
        return
    enabled = settings(player)
    activated = already = waiting = False
    errors = []
    queued = {entry[0] for entry in getattr(session, "queued_jutsu", None) or ()}
    for key, _default in OPTIONS:
        if key == BARRIERS[0]:
            barrier = _best_barrier(player, enabled)
        if not enabled[key]:
            continue
        if _active(player, key):
            already = True
            continue
        if key in queued or (key in BARRIERS and queued.intersection(BARRIERS)):
            waiting = True
            continue
        if key in BARRIERS and key != barrier:
            continue
        if not _available(player, key):
            continue
        if key == "camouflage" and (
                getattr(session, "combat_target", None) is not None
                or getattr(session, "pvp_target", None) is not None):
            continue
        if key in ("sanchin dachi", "neko ashi dachi", "kihon dachi"):
            # Never override an existing manually chosen or earlier stance.
            if player.taijutsu_stance:
                continue
        if key == "six paths mode" and getattr(player, "sage_active_contract", ""):
            continue
        if key == "tailed beast mode" and getattr(player, "rampage_until", 0):
            continue
        if key == "celestial byakugan" and not player.byakugan_active:
            continue
        if key == "tenseigan chakra mode" and not player.celestial_byakugan_active:
            continue
        result, messages = _attempt(session, key, lambda: _cast(session, key))
        if result == "casting":
            session.send("&CBattle Ready: forming hand signs.&x")
            return
        activated |= result == "active"
        waiting |= result == "queued"
        errors.extend(messages)
        if getattr(session, "pending_action", None) or getattr(session, "is_busy", lambda: False)():
            break
    if errors:
        session.send(" ".join(dict.fromkeys(errors)))
    elif waiting:
        session.send("&CBattle Ready queued.&x")
    elif activated:
        session.send("&GBattle Ready.&x")
    elif already:
        session.send("&GAlready active.&x")
    else:
        session.send("No preparations available.")


def _best_barrier(player, enabled):
    """Choose one affordable upgrade without spending chakra on lower tiers."""
    import data_jutsu, jutsu_balance
    now = time.time()
    for key in BARRIERS:
        if _active(player, key):
            break
        if (enabled[key] and _available(player, key)
                and player.cooldowns.get(key, 0) <= now
                and player.chakra >= jutsu_balance.cast_cost(player, data_jutsu.JUTSU[key], "chakra")):
            return key
    return None


def _attempt(session, key, invoke):
    """Collect only the caster's synchronous output. Keep failure messages."""
    output = []
    had_send = "send" in vars(session)
    send = session.send
    session.send = lambda text, **kwargs: output.append(text)
    session._battle_preparation = True
    try:
        invoke()
    finally:
        del session._battle_preparation
        if had_send:
            session.send = send
        else:
            del session.send
    pending = getattr(session, "pending_cast", None)
    if pending is not None:
        if hasattr(pending, "jutsu_key"):
            pending.battle_preparation = True
        return "casting", []
    if _active(session.player, key):
        return "active", []
    if any(entry[0] == key for entry in getattr(session, "queued_jutsu", None) or ()):
        return "queued", []
    return "failed", output


def queued_preparation(session, key, words):
    import commands
    if _active(session.player, key):
        return
    _, errors = _attempt(session, key, lambda: commands.cmd_use_jutsu(session, key, words))
    for error in errors:
        session.send(error)


def command(session, args):
    """BATTLE READY [CONFIG|STATUS|<name> ON/OFF]; also accepts BREADY."""
    words = [str(a).casefold() for a in args]
    if words and words[0] == "ready":
        words = words[1:]
    if words and words[0] == "config":
        words = words[1:]
        if not words:
            _show_config(session)
            return
    if not words or words == ["on"]:
        _prepare(session)
        return
    if words == ["status"]:
        player = session.player
        lines = ["&WBattle Ready status&x"]
        for key, _ in OPTIONS:
            if _active(player, key):
                lines.append("  &GActive&x  " + key.title())
        if len(lines) == 1:
            lines.append("  No configured preparation is currently active.")
        session.send("\n".join(lines))
        return
    if len(words) >= 2 and words[-1] in ("on", "off"):
        name = " ".join(words[:-1])
        name = ALIASES.get(name, name)
        if name in OPTION_DEFAULTS:
            _set_setting(session, name, words[-1] == "on")
            return
    _show_config(session)
