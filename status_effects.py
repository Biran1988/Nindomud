"""
Status effect engine (Section 17).

Effects are independent dict entries keyed by name on whatever entity
carries them (Player.active_status_effects, or a Mob's in-memory dict) --
deliberately NOT one shared giant script, per the brief's requirement.
Each entry is {"duration": <pulses remaining>, "strength": int,
"source": str}.
"""

import random
from typing import Dict

EFFECT_DEFS = {
    "personal_jutsu_buff": {"display_name":"Custom Jutsu", "duration":15, "message":None},
    "personal_weak_defense": {"display_name":"Custom Jutsu Exposure", "duration":20, "message":None},
    "personal_weak_dodge": {"display_name":"Custom Jutsu Evasion Penalty", "duration":20, "message":None},
    "personal_no_regen": {"display_name":"Custom Jutsu Recovery Lock", "duration":30, "message":None},
    "personal_sealed": {"display_name":"Custom Jutsu Exhaustion", "duration":15, "message":None},
    "personal_vulnerable": {"display_name":"Exposed Reflexes", "duration":5, "message":None},
    "personal_disarmed": {"display_name":"Disarmed", "duration":5, "message":None},
    "personal_elemental_weakness": {"display_name":"Elemental Weakness", "duration":5, "message":None},
    "personal_elemental_suppression": {"display_name":"Elemental Suppression", "duration":5, "message":None},
    # Whirlpool fuinjutsu: distinct temporary locks, not permanent skill loss.
    "fuinjutsu_no_ninjutsu": {"display_name": "Ninjutsu Sealed", "duration": 18, "message": None},
    "fuinjutsu_no_genjutsu": {"display_name": "Genjutsu Sealed", "duration": 18, "message": None},
    "fuinjutsu_no_handsigns": {"display_name": "Hand Signs Sealed", "duration": 11, "message": None},
    "fuinjutsu_rooted": {"display_name": "Formula Bound", "duration": 10, "message": None},
    "fuinjutsu_chakra_locked": {"display_name": "Chakra Locked", "duration": 20, "message": None},
    "fuinjutsu_teleport_anchor": {"display_name": "Teleportation Anchored", "duration": 35, "message": None},
    "fuinjutsu_summon_locked": {"display_name": "Summoning Contract Sealed", "duration": 45, "message": None},
    # Hyuga: finite defensive windows rather than permanent invulnerability.
    "hyuga_rotation": {"display_name": "protected by Rotation", "duration": 3,
        "damage_reduction_pct": 40, "message": None},
    "hyuga_protecting": {"display_name": "guarded by Eight Trigrams", "duration": 3,
        "damage_reduction_pct": 28, "message": None},
    "hyuga_fate": {"display_name": "peering into imminent futures", "duration": 3,
        "message": None},
    "hyuga_tenseigan": {"display_name": "surrounded by Tenseigan chakra", "duration": 5,
        "damage_reduction_pct": 20, "message": None},
    "camouflage": {"display_name": "Camouflaged", "duration": 1, "toggled": True, "message": None},
    "silent_movement": {"display_name": "Moving Silently", "duration": 1,
                        "toggled": True, "message": None},
    "sensory_detect": {"display_name": "Sensory Detect", "duration": 120, "message": None},
    "focused_mind": {"display_name": "Focused Mind", "duration": 120, "message": None},
    # Legacy saved effects can finish ticking safely after Samurai Sabre's
    # migration to a persisted upkeep toggle; new casts do not apply this.
    "samurai_sabre": {
        "display_name": "Samurai Sabre", "duration": 5,
        "message": "Chakra sharpens {target}'s sword.",
    },
    "barrier": {
        "display_name": "Barrier", "duration": 1, "room_bound": True,
        "message": "A chakra barrier surrounds {target}.",
        "damage_reduction_pct": 25,
    },
    "reinforced_barrier": {
        "display_name": "Reinforced Barrier", "duration": 1, "room_bound": True,
        "message": "A layered chakra barrier surrounds {target}.",
        "damage_reduction_pct": 35,
    },
    "fortress_barrier": {
        "display_name": "Fortress Barrier", "duration": 1, "room_bound": True,
        "message": "A dense fortress of chakra surrounds {target}.",
        "damage_reduction_pct": 45,
    },
    "sanctuary": {
        "display_name": "Sanctuary", "duration": 1, "toggled": True,
        "message": None, "damage_reduction_pct": 50,
    },
    "elemental_shield": {
        "display_name": "Elemental Shield", "duration": 1, "toggled": True,
        "message": None, "damage_reduction_pct": 30,
    },
    "blinded": {
        "display_name": "Blinded", "duration": 2,
        "message": "Blinding pain disrupts {target}!",
        "accuracy_penalty": 25,
    },
    "jubaku_bind": {"display_name": "Bound by Jubaku Satsu", "duration": 90,
                    "message": "{target} is bound by Jubaku Satsu and cannot act!",
                    "blocks_action": True, "sustained": True},
    "stunned": {
        "display_name": "Stunned",
        "duration": 1,
        "message": "{target} is stunned and can't act!",
        "blocks_action": True,
    },
    "bleeding": {
        "display_name": "Bleeding",
        "duration": 3,
        "message": "{target} is bleeding.",
        "damage_per_tick": (2, 4),
    },
    "poisoned": {"display_name": "Poisoned", "duration": 3,
                 "message": "{target} is poisoned.", "damage_per_tick": (3, 5)},
    "confused": {
        "display_name": "Confused",
        "duration": 2,
        "message": "{target} looks confused.",
        "accuracy_penalty": 25,
    },
    "frightened": {
        "display_name": "Frightened",
        "duration": 2,
        "message": "{target} is frightened.",
        "damage_penalty_pct": 20,
    },
    "silenced": {
        "display_name": "Silenced",
        "duration": 2,
        "message": "{target} is silenced and cannot use jutsu!",
        "blocks_jutsu": True,
    },
    "recently defeated": {
        "display_name": "Recently Defeated",
        "duration": 45,
        "message": None,
        "protection": True,
    },
    "entangled": {
        "display_name": "Entangled",
        "duration": 15,
        "message": "{target} is entangled and can't move!",
        "blocks_movement": True,
    },
    "genjutsu_locked": {
        "display_name": "Genjutsu-Locked",
        "duration": 2,
        "message": "{target} is trapped in a genjutsu and can't act!",
        "blocks_action": True,
    },
    "narakumi": {
        "display_name": "Narakumi",
        "duration": 3,
        "message": "{target} is trapped in Narakumi's grip, their reflexes dulled.",
        "accuracy_penalty": 20,
    },
    "soundless": {"display_name": "Soundless", "duration": 3,
                  "message": "{target} loses focus in the impossible silence.", "accuracy_penalty": 12},
    "disoriented": {"display_name": "Disoriented", "duration": 2,
                    "message": "{target} is disoriented and drained.", "accuracy_penalty": 15},
    "weakened": {"display_name": "Weakened", "duration": 3,
                 "message": "{target} feels weak in the snakes' grip.", "damage_penalty_pct": 15},
    "haze": {"display_name": "Haze", "duration": 2,
             "message": "{target} loses track of the haze clones.", "accuracy_penalty": 35},
    "ringing": {"display_name": "Ringing", "duration": 2,
                "message": "{target} staggers at the sound of bells.", "accuracy_penalty": 25,
                "blocks_action": True},
    "asleep": {"display_name": "Asleep", "duration": 2,
                "message": "{target} falls asleep beneath illusory feathers.", "blocks_action": True},
    "chisei": {"display_name": "Chisei", "duration": 1, "toggled": True,
                "message": "{target}'s eyes shine with heightened focus."},
    "burning": {
        "display_name": "Burning",
        "duration": 3,
        "message": "{target} is burning.",
        "damage_per_tick": (3, 6),
    },
    "drained": {
        "display_name": "Drained",
        "duration": 3,
        "message": "{target}'s chakra is being drained away.",
        "chakra_drain_per_tick": (8, 15),
    },
    "off_balance": {
        "display_name": "Off Balance",
        "duration": 3,
        "message": "{target} is knocked off balance.",
        "stamina_drain_per_tick": (8, 15),
    },
    "paralyzed": {
        "display_name": "Paralyzed",
        "duration": 2,
        "message": "{target} is paralyzed and can't act!",
        "blocks_action": True,
    },
}

# Explicit recipient-facing wording avoids substituting "You" into a
# third-person sentence (including possessives and irregular verbs).
RECIPIENT_MESSAGES = {
    "samurai_sabre": "Chakra sharpens your sword.",
    "barrier": "A chakra barrier surrounds you.",
    "reinforced_barrier": "A layered chakra barrier surrounds you.",
    "fortress_barrier": "A dense fortress of chakra surrounds you.",
    "blinded": "Blinding pain disrupts you!",
    "jubaku_bind": "Jubaku Satsu binds you! Use KAI to break free.",
    "stunned": "You are stunned and can't act!",
    "bleeding": "You are bleeding.",
    "poisoned": "You are poisoned.",
    "confused": "You look confused.",
    "frightened": "You are frightened.",
    "silenced": "You are silenced and cannot use jutsu!",
    "entangled": "You are entangled and can't move!",
    "genjutsu_locked": "You are trapped in a genjutsu and can't act!",
    "narakumi": "You are trapped in Narakumi's grip, your reflexes dulled.",
    "soundless": "You lose focus in the impossible silence.",
    "disoriented": "You are disoriented and drained.",
    "weakened": "You feel weak in the snakes' grip.",
    "haze": "You lose track of the haze clones.",
    "ringing": "You stagger at the sound of bells.",
    "asleep": "You fall asleep beneath illusory feathers.",
    "chisei": "Your eyes shine with heightened focus.",
    "burning": "You are burning.",
    "drained": "Your chakra is being drained away.",
    "off_balance": "You are knocked off balance.",
    "paralyzed": "You are paralyzed and can't act!",
}


def effect_message(effect: str, target: str = None):
    """Return the victim's own message, or a named observer-facing message."""
    template = EFFECT_DEFS[effect].get("message")
    if template is None:
        return None
    if target is None:
        return RECIPIENT_MESSAGES[effect]
    return template.format(target=target)


# A pulse is one second. These durations apply only when the status comes
# from Genjutsu; other attacks using the same status keep EFFECT_DEFS timing.
GENJUTSU_DURATIONS = {
    "frightened": 20, "narakumi": 24, "soundless": 24,
    "disoriented": 20, "confused": 20, "weakened": 24,
    "haze": 24, "blinded": 20,
    "stunned": 10, "paralyzed": 10, "ringing": 10,
    "asleep": 12, "genjutsu_locked": 10,
}


def genjutsu_duration(name: str) -> int:
    """Status lifetime in seconds when inflicted by a Genjutsu technique."""
    return GENJUTSU_DURATIONS.get(name, EFFECT_DEFS[name]["duration"])


# Willpower is trainable from 10 to 75. At maximum Willpower, ordinary
# Genjutsu has a 30% chance to fail on application and a 13% chance to
# break on each later one-second pulse. Neither roll negates direct jutsu
# damage, and neither bypasses Mangekyo's unique puzzle/dimension rules.
WILLPOWER_BASE = 10
WILLPOWER_RESIST_CAP = 30
WILLPOWER_ESCAPE_CAP = 13


def willpower_resist_chance(willpower: int) -> int:
    """Percentage chance to shrug off an ordinary Genjutsu status on cast."""
    return min(WILLPOWER_RESIST_CAP, max(0, (willpower - WILLPOWER_BASE) // 2))


def willpower_escape_chance(willpower: int) -> int:
    """Per-second chance to force an ordinary active Genjutsu effect off."""
    return min(WILLPOWER_ESCAPE_CAP, max(0, (willpower - WILLPOWER_BASE) // 5))


def willpower_resists(player) -> bool:
    chance = willpower_resist_chance(getattr(player, "willpower", WILLPOWER_BASE))
    return chance > 0 and random.randint(1, 100) <= chance


def willpower_breaks(player) -> bool:
    chance = willpower_escape_chance(getattr(player, "willpower", WILLPOWER_BASE))
    return chance > 0 and random.randint(1, 100) <= chance


def break_genjutsu_effects(effects: Dict[str, dict], player) -> list:
    """Remove ONLY statuses explicitly tagged as ordinary Genjutsu.

    Never free a target from Mangekyo-specific frozen/loop states or
    natural sleep, poison, ordinary non-Genjutsu stuns, or physical traps.
    """
    broken = []
    for name, state in list(effects.items()):
        if (state.get("genjutsu") and not EFFECT_DEFS.get(name, {}).get("sustained")
                and willpower_breaks(player)):
            effects.pop(name, None)
            broken.append(name)
    return broken


def dispel_genjutsu_effects(effects: Dict[str, dict]) -> list:
    """Remove every ordinary Genjutsu-tagged status, regardless of its name.

    Source tags are written by the Genjutsu status engine on real victims.
    Do not strip the same stunned, asleep, silenced or poisoned statuses
    when they came from another source; Mangekyo states are separate.
    """
    removed = []
    for name, state in list(effects.items()):
        if isinstance(state, dict) and state.get("genjutsu"):
            effects.pop(name, None)
            removed.append(name)
    return removed


MAX_GENJUTSU_STACKS = 3

def is_stackable_genjutsu(name: str) -> bool:
    definition = EFFECT_DEFS.get(name, {})
    return (bool(definition)
            and not any(definition.get(flag) for flag in
                        ("blocks_action", "blocks_movement", "blocks_jutsu",
                         "toggled", "protection"))
            and bool(definition.get("accuracy_penalty")
                     or definition.get("damage_penalty_pct")))

def effect_stack_count(state: dict) -> int:
    return max(1, len(state.get("genjutsu_stacks", []))) if state.get("genjutsu") else 1


def apply_effect(effects: Dict[str, dict], name: str, source: str = "",
                 duration_override: int = None, *, genjutsu: bool = False) -> None:
    defn = EFFECT_DEFS[name]
    duration = (1 if defn.get("room_bound") else
                duration_override if duration_override is not None else defn["duration"])
    previous = effects.get(name, {})
    if (genjutsu and previous.get("genjutsu") and defn.get("blocks_action")
            and not defn.get("sustained") and previous["duration"] > duration):
        return
    if genjutsu and is_stackable_genjutsu(name):
        stacks = []
        if previous.get("genjutsu") and previous.get("duration", 0) > 0:
            stacks = list(previous.get("genjutsu_stacks", [previous["duration"]]))
        if len(stacks) < MAX_GENJUTSU_STACKS:
            stacks.append(duration)
        else:
            shortest = stacks.index(min(stacks))
            stacks[shortest] = max(stacks[shortest], duration)
        effects[name] = {"duration": max(stacks), "source": source,
                         "genjutsu": True, "genjutsu_stacks": stacks}
        return
    effects[name] = {"duration": duration, "source": source}
    if genjutsu:
        effects[name]["genjutsu"] = True


def has_effect(effects: Dict[str, dict], name: str) -> bool:
    return name in effects


def reduce_incoming_damage(effects: Dict[str, dict], amount: int, penetration: int = 0) -> int:
    """Apply the strongest active protection, never multiply stacked shields."""
    if amount <= 0:
        return amount
    reduction = max((EFFECT_DEFS.get(name, {}).get("damage_reduction_pct", 0)
                     for name in effects), default=0)
    reduction = max(reduction, effects.get("personal_jutsu_buff", {}).get("damage_reduction_pct", 0))
    reduction = max(0, reduction - penetration)
    if "personal_weak_defense" in effects:
        reduction -= 15
    return max(1, amount * (100 - reduction) // 100)


def disabling_illusion(effects):
    return any(state.get("genjutsu") and EFFECT_DEFS.get(name, {}).get("blocks_action")
               for name, state in effects.items())


def accuracy_illusion(effects):
    return any(state.get("genjutsu") and EFFECT_DEFS.get(name, {}).get("accuracy_penalty")
               and is_stackable_genjutsu(name) for name, state in effects.items())


def illusion_penalty(effects):
    """Stack fear and weakness additively. Mixing both rewards a control rotation."""
    penalties = [EFFECT_DEFS[name]["damage_penalty_pct"] * effect_stack_count(effects[name])
                 for name in ("frightened", "weakened") if effects.get(name, {}).get("genjutsu")]
    combo = 0
    if len(penalties) == 2:
        combo = 30 + (25 if accuracy_illusion(effects) else 0)
    return min(90, sum(penalties) + combo)


def reduce_outgoing_damage(effects: Dict[str, dict], amount: int) -> int:
    if amount <= 0:
        return amount
    if "weakened" not in effects and "frightened" not in effects:
        return amount
    amount = max(1, amount * (100 - illusion_penalty(effects)) // 100)
    for name in ("weakened", "frightened"):
        if name in effects and not effects[name].get("genjutsu"):
            for _ in range(effect_stack_count(effects[name])):
                amount = max(1, amount * (100 - EFFECT_DEFS[name]["damage_penalty_pct"]) // 100)
    return amount


def tick_effects(effects: Dict[str, dict]) -> list:
    """Tick timed effects; toggles stay on until explicitly removed."""
    expired = []
    for name in list(effects.keys()):
        if name == "personal_jutsu_buff" and effects[name].get("mode") == "sustained":
            continue
        if EFFECT_DEFS.get(name, {}).get("room_bound"):
            # Migrate already-active legacy barriers without any countdown.
            effects[name]["duration"] = 1
            continue
        if (EFFECT_DEFS.get(name, {}).get("toggled")
                and effects[name].get("duration", 0) > 0):
            continue
        state = effects[name]
        if state.get("genjutsu") and "genjutsu_stacks" in state:
            stacks = [seconds - 1 for seconds in state["genjutsu_stacks"] if seconds > 1]
            state["genjutsu_stacks"] = stacks
            state["duration"] = max(stacks, default=0)
        else:
            state["duration"] -= 1
        if effects[name]["duration"] <= 0:
            del effects[name]
            expired.append(name)
    return expired


def bleeding_damage() -> int:
    lo, hi = EFFECT_DEFS["bleeding"]["damage_per_tick"]
    return random.randint(lo, hi)


def burning_damage() -> int:
    lo, hi = EFFECT_DEFS["burning"]["damage_per_tick"]
    return random.randint(lo, hi)


def drained_chakra_loss() -> int:
    lo, hi = EFFECT_DEFS["drained"]["chakra_drain_per_tick"]
    return random.randint(lo, hi)


def off_balance_stamina_loss() -> int:
    lo, hi = EFFECT_DEFS["off_balance"]["stamina_drain_per_tick"]
    return random.randint(lo, hi)
