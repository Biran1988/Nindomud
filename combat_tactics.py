"""Damage interrupts pending hand signs; NPCs choose situational attacks."""
import random
import status_effects

def cancel_cast(session):
    if getattr(session, "pending_cast", None) is None:
        return False
    session.pending_cast = None
    # Only the active cast is interrupted; queued follow-ups remain.
    session.send("&RYour concentration breaks and your hand signs unravel!&x")
    return True

def hard_control(session):
    if getattr(session, "pending_cast", None) is None:
        return False
    return any(status_effects.EFFECT_DEFS.get(name, {}).get(flag)
               for name in session.player.active_status_effects
               for flag in ("blocks_action", "blocks_jutsu")) or (
                   "fuinjutsu_no_handsigns" in session.player.active_status_effects)

def interrupt_on_hit(session, damage, school=None):
    if damage <= 0:
        return False
    if getattr(session, "pending_cast", None) is None:
        return False
    if hard_control(session):
        return cancel_cast(session)
    player = session.player
    mastery = max(0, min(100, player.skill_proficiencies.get("Handsigns", 0)))
    base = 30 if school in ("taijutsu", "bukijutsu") else 15
    heavy = min(20, max(0, int(100 * damage / max(1, player.maximum_health)) - 10))
    chance = max(5, base + heavy - mastery // 5)
    if random.randint(1, 100) <= chance:
        return cancel_cast(session)
    return False

def npc_score(session, mob, art):
    """Rank only already-legal candidates; never bypass resource or level gates."""
    import elemental_counters
    player = session.player
    school = art.get("class_requirement")
    lo, hi = art.get("damage") or (0, 0)
    damage = (lo + hi) / 2
    # Specialists should build control instead of repeatedly choosing the
    # highest player damage rating (NPC damage is independently capped).
    specialist = getattr(mob, "primary_class", None) == "genjutsu"
    score = damage / max(1, mob.level) * 10
    if specialist:
        score = min(score, 12)
    effect = art.get("effect")
    definition = status_effects.EFFECT_DEFS.get(effect, {})
    active = player.active_status_effects.get(effect, {})
    chance = art.get("effect_chance_pct", 100) / 100
    if getattr(session, "pending_cast", None):
        if school in ("taijutsu", "bukijutsu"):
            score += 30
        if definition.get("blocks_action") or definition.get("blocks_jutsu"):
            score += 45 * chance
    if school == "genjutsu" and effect:
        if specialist:
            effects = player.active_status_effects
            if definition.get("blocks_action"):
                score += -100 if status_effects.disabling_illusion(effects) else 35
            elif effect in ("frightened", "weakened") and not active:
                score += 32
            elif definition.get("accuracy_penalty") and not status_effects.accuracy_illusion(effects):
                score += 30
        if status_effects.is_stackable_genjutsu(effect):
            score += (35 if not active else 24 if status_effects.effect_stack_count(active) < 3 else -20) * chance
        elif not active:
            score += 20 * chance
    if school == "bukijutsu" and effect and not active:
        score += 18 * chance
    if school == "ninjutsu":
        if (art.get("element") in elemental_counters.ELEMENT_COUNTERS
                and getattr(player, "chakra_nature", None) in elemental_counters.ELEMENT_COUNTERS
                and elemental_counters.is_counter(art.get("element"), player.chakra_nature)):
            score += 25
        if player.health <= player.maximum_health * .25:
            score += damage / max(1, mob.level) * 8
    return score

def choose_npc_jutsu(session, mob, choices):
    scored = [(npc_score(session, mob, art), key, art) for key, art in choices]
    best = max(row[0] for row in scored)
    return random.choice([(key, art) for score, key, art in scored if score >= best - 5])
