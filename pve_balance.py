"""Dependent ordinary-PvE power budgets for the melee-first mob curve.

The reference is the NEW unmodified 100% curve, never the target's live
maximum HP or a staff percentage. Staff increasing HP therefore really
makes encounters longer. Overlevelled players retain their advantage.
Player techniques use their full calculated damage; separate autonomous
companion and NPC attack budgets remain.
"""
import mob_balance

CLONE_HIT_PERCENT = 2
SUMMON_HIT_PERCENT = 4


def ordinary(mob):
    return getattr(mob, "balanced_defense_dexterity", None) is not None


def reference_hp(level):
    return mob_balance.base_hp(level)


def player_jutsu_damage(actor, art, mob, damage):
    """No level/tier/target-HP compression on player technique damage."""
    return damage

def companion_damage(actor, mob, damage, *, clone=False, tier_number=5):
    if not ordinary(mob) or damage <= 0:
        return damage
    # Tier progression remains meaningful even when raw summon damage is capped.
    # 2%, 2.5%, 3%, 3.5%, 4% of baseline HP, independent of staff multipliers.
    per_thousand = CLONE_HIT_PERCENT*10 if clone else 15+5*max(1,min(5,int(tier_number)))
    return min(damage, max(1, reference_hp(actor.level)*per_thousand//1000))

def stomach_damage(actor, mob, damage):
    return damage

def slug_healing(player, percent):
    """Sustained combat recovery is support, not full invulnerability.
    Keep tier differentiation, require a small ongoing chakra payment.
    """
    rate = max(2, min(6, (int(percent)+4)//5))
    missing = max(0, player.maximum_health-player.health)
    healed = min(missing, max(1, player.maximum_health*rate//100),
                 max(0, player.chakra)*2)
    return healed, (healed+1)//2

def npc_jutsu_cap(mob):
    """Use the actual spawned damage dice, not a freshly edited global scale."""
    import dice
    hit = max(0, dice.average(mob.damage_dice)+mob.strength-10)
    return max(5, hit*2)

def npc_effect_duration(mob, effect, duration):
    if not ordinary(mob):
        return duration
    import status_effects
    definition = status_effects.EFFECT_DEFS.get(effect, {})
    if definition.get("blocks_action"):
        return min(duration,3)
    if definition.get("blocks_jutsu"):
        return min(duration,6)
    if definition.get("accuracy_penalty") or definition.get("damage_penalty_pct"):
        return min(duration,12)
    return duration

def delayed_trap_damage(mob, owner_level, damage):
    if not ordinary(mob) or not owner_level or damage <= 0:
        return damage
    # Keep the authored damage and level scaling without a hard ceiling.
    return max(damage, reference_hp(owner_level)*damage//1000)

def lingering_damage(mob, damage):
    if not ordinary(mob) or damage <= 0:
        return damage
    # Small linear scaling, not percentage-of-target-HP damage.
    return damage + max(0, int(mob.level)-10)//25
