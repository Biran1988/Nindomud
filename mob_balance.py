"""Adjustable, level-based PvE difficulty for ordinary mobs.

All normal spawned mobs share one baseline at each assigned level. The
multipliers are persisted outside the repository's tracked source, so staff
can balance fights without rewriting any world or player data.

Bosses / unusual scripted mobs can opt out with mset <vnum> autobalance off.
Only newly spawned mobs receive changes; live fights are never silently reset.
"""
from copy import deepcopy
import json
import os
import tempfile

DEFAULT_SETTINGS = {"hp_percent": 100, "damage_percent": 100, "hitroll_percent": 100}
# Ordinary PvE is calibrated for trained, normally equipped melee-only
# players. Active jutsu are an advantage, not an entry requirement.
_MIN_PERCENT = {"hp_percent": 1, "damage_percent": 25, "hitroll_percent": 25}
_MAX_PERCENT = 5000
_cached_path = None
_cached_settings = None


def _settings_path():
    import storage
    return os.path.join(storage.DATA_DIR, "mob_balance.json")


def rank_brackets():
    """Mob level bands, inclusive and non-overlapping, using earned rank caps."""
    import kage
    start = 1
    result = []
    for rank in kage.RANK_ORDER:
        end = kage.RANK_LEVEL_CAPS[rank]
        result.append((rank, start, end))
        start = end + 1
    return result


def rank_for_level(level):
    brackets = rank_brackets()
    level = max(1, min(brackets[-1][2], int(level)))
    return next(rank for rank, low, high in brackets if low <= level <= high)


def resolve_bracket(value):
    key = value.strip().lower().replace("_", " ").replace("jounin", "jonin").replace("chuunin", "chunin")
    aliases = {"academy": "student", "special": "special jonin", "special-jonin": "special jonin"}
    key = aliases.get(key, key)
    return next((rank for rank, low, high in rank_brackets()
                 if key in (rank, f"{low}-{high}")), None)


def _valid_percent(field, value):
    return type(value) is int and _MIN_PERCENT[field] <= value <= _MAX_PERCENT


def _load_settings():
    global _cached_path, _cached_settings
    path = _settings_path()
    if _cached_path != path or _cached_settings is None:
        values = dict(DEFAULT_SETTINGS)
        stored = {}
        try:
            with open(path, encoding="utf-8") as handle:
                candidate = json.load(handle)
            if isinstance(candidate, dict):
                stored = candidate
        except (OSError, ValueError, TypeError):
            pass
        for field in DEFAULT_SETTINGS:
            if _valid_percent(field, stored.get(field)):
                values[field] = stored[field]
        # Migrate legacy global percentages to independent copies. Missing
        # or invalid fields inherit the legacy value only on load.
        overrides = stored.get("brackets", {})
        if not isinstance(overrides, dict):
            overrides = {}
        bands = {}
        for rank, _, _ in rank_brackets():
            values_for_rank = dict(values)
            record = overrides.get(rank, {})
            if isinstance(record, dict):
                for field in DEFAULT_SETTINGS:
                    if _valid_percent(field, record.get(field)):
                        values_for_rank[field] = record[field]
            bands[rank] = values_for_rank
        values["brackets"] = bands
        _cached_path, _cached_settings = path, values
    return deepcopy(_cached_settings)


def settings(level=None, *, rank=None):
    """Return a copy of the selected band; no-argument legacy global view."""
    current = _load_settings()
    if level is not None:
        rank = rank_for_level(level)
    if rank is not None:
        return current["brackets"][rank]
    return {field: current[field] for field in DEFAULT_SETTINGS}


def set_percent(field, percent, *, rank=None):
    if field not in DEFAULT_SETTINGS:
        raise ValueError("Unknown balance setting.")
    if not _valid_percent(field, percent):
        raise ValueError(f"Percent must be between {_MIN_PERCENT[field]} and {_MAX_PERCENT} for that setting.")
    import storage
    current = _load_settings()
    if rank is None:
        # Legacy global syntax intentionally updates this stat in ALL
        # bands. Other stats remain independent and unchanged.
        current[field] = percent
        for values in current["brackets"].values():
            values[field] = percent
    else:
        if rank not in current["brackets"]:
            raise ValueError("Unknown rank bracket.")
        current["brackets"][rank][field] = percent
    storage.ensure_dirs()
    path = _settings_path()
    fd, temp_path = tempfile.mkstemp(prefix=".mob_balance_", suffix=".json", dir=storage.DATA_DIR)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(current, stream, indent=2)
        os.replace(temp_path, path)
    finally:
        if os.path.exists(temp_path):
            os.unlink(temp_path)
    global _cached_path, _cached_settings
    _cached_path, _cached_settings = path, current
    return settings(rank=rank)


def base_hp(level):
    """Melee-first curve; no hidden fivefold health multiplier."""
    level = max(1, min(250, int(level)))
    return 65 + 28 * level + level * level // 50 + min(900, max(0, level - 25) * 12)

def hp_for_level(level, setting=None):
    percent = (setting or settings(level))["hp_percent"]
    return max(1, base_hp(level) * percent // 100)


def hit_roll_for_level(level, setting=None):
    """Accuracy tracks trained players; it does not also inflate NPC defense."""
    level = max(1, min(250, int(level)))
    baseline = round(min(100, 2.8 * level) + max(0, level - 35) * 0.65)
    percent = (setting or settings(level))["hitroll_percent"]
    return max(1, round(baseline * percent / 100))

def defense_dexterity_for_level(level):
    """Independent, bounded ordinary mob defensive Dexterity."""
    level = max(1, min(250, int(level)))
    return min(75, 10 + round(0.16 * level))


def target_damage_for_level(level, setting=None):
    """Expected total outgoing hit, including derived Strength damage_roll."""
    level = max(1, min(250, int(level)))
    amount = round(3 + 0.50 * level + 0.0015 * level * level
                   + min(35, max(0, level - 25) * 0.65))
    percent = (setting or settings(level))["damage_percent"]
    return max(2, amount * percent // 100)


def damage_dice_for_level(level, setting=None):
    """Create dice that produce the intended damage after Strength bonuses.

    The existing combat engine adds both rolled dice and a Strength modifier
    derived from their average, so we calibrate for BOTH, not just the roll.
    """
    target = target_damage_for_level(level, setting)
    sides = max(1, target // 3)
    average = (sides + 1) // 2
    bonus = max(0, round(target / 2) - average)
    return f"1d{sides}+{bonus}"


def cmd_mobscale(session, args):
    """Administrator controls for independently saved rank-level bands."""
    from kage import rank_label
    if (not getattr(session, "account", None)
            or session.account.staff_level not in {"administrator", "implementor"}):
        session.send("Only administrators may tune mob difficulty.")
        return
    usage = ("Usage: mobscale | mobscale preview <level> | "
             "mobscale <rank or level-range> <hp|damage|hitroll> <percent>\n"
             "       mobscale all <hp|damage|hitroll> <percent>\n"
             f"HP: 1-{_MAX_PERCENT}%. Damage and hitroll: 25-{_MAX_PERCENT}%. 100% is the baseline.")
    if not args:
        lines = ["Melee-first mob scaling (100% = revised baseline; applies on next spawn):",
                 f"{'Rank':17} {'Levels':9} {'HP':>5} {'Damage':>7} {'Hitroll':>7}"]
        for rank, low, high in rank_brackets():
            values = settings(rank=rank)
            lines.append(f"{rank_label(rank):17} {f'{low}-{high}':9} "
                         f"{values['hp_percent']:4}% {values['damage_percent']:6}% "
                         f"{values['hitroll_percent']:6}%")
        session.send("\n".join(lines) + "\n" + usage)
        return
    if args[0].lower() == "preview":
        if len(args) != 2 or not args[1].isdigit() or not 1 <= int(args[1]) <= 250:
            session.send("Usage: mobscale preview <level 1-250>")
            return
        level = int(args[1])
        session.send(f"Level {level} standard mob ({rank_label(rank_for_level(level))} bracket): "
                     f"{hp_for_level(level):,} HP; "
                     f"about {target_damage_for_level(level):,} damage per hit; "
                     f"+{hit_roll_for_level(level)} hitroll; "
                     f"{10 - 2 * defense_dexterity_for_level(level)} base AC "
                     f"({damage_dice_for_level(level)} before the derived Strength bonus).")
        return
    keys = {"hp": "hp_percent", "damage": "damage_percent", "hitroll": "hitroll_percent"}
    rank = None
    if len(args) == 2 and args[0].lower() in keys:
        # Keep the existing global command syntax compatible.
        field, number = args
    elif len(args) >= 3:
        scope = " ".join(args[:-2]).lower()
        field, number = args[-2:]
        if scope != "all":
            rank = resolve_bracket(scope)
            if rank is None:
                session.send(usage)
                return
    else:
        session.send(usage)
        return
    key = keys.get(field.lower())
    if key is None or not number.isdigit():
        session.send(usage)
        return
    try:
        values = set_percent(key, int(number), rank=rank)
    except (ValueError, OSError) as exc:
        session.send(f"Mob balance was not changed: {exc}")
        return
    scope = rank_label(rank) if rank is not None else "ALL rank brackets"
    session.send(f"Mob balance saved: {scope} - HP {values['hp_percent']}%, "
                 f"Damage {values['damage_percent']}%, Hitroll {values['hitroll_percent']}%. "
                 "Newly spawned mobs use the new standard; existing fights are unchanged.")
