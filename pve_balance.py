"""Dependent ordinary-PvE power budgets for the melee-first mob curve.

The reference is the NEW unmodified 100% curve, never the target's live
maximum HP or a staff percentage. Staff increasing HP therefore really
makes encounters longer. Overlevelled players retain their advantage.
Custom bosses and PvP are not subject to the ordinary PvE damage budgets.
"""
import mob_balance

TIER_DAMAGE_PERCENT = {1: 12, 2: 16, 3: 20, 4: 25, 5: 30}
CLONE_HIT_PERCENT = 2
SUMMON_HIT_PERCENT = 4

def ordinary(mob):
    return getattr(mob, "balanced_defense_dexterity", None) is not None

def reference_hp(level):
    return mob_balance.base_hp(level)

def technique_budget(level, art):
    level = max(1, min(250, int(level)))
    unlock = max(1, min(level, int(art.get("level_requirement", 1))))
    # Old starter moves remain useful but cannot scale into capstone attacks.
    reference = min(level, unlock + max(10, (level-unlock)//3))
    tier = max(1, min(5, int(art.get("tier",1) or 1)))
    return max(1, reference_hp(reference)*TIER_DAMAGE_PERCENT[tier]//100)

def soft_limit(damage, budget):
    """Keep low damage unchanged, compress high rolls without flattening all."""
    if damage <= 0:
        return damage
    budget = max(1, int(budget))
    knee = budget//2
    if damage <= knee:
        return damage
    span = budget-knee
    excess = damage-knee
    return max(1, knee + (span*excess)//(span+excess))

def player_jutsu_damage(actor, art, mob, damage):
    if not ordinary(mob) or damage <= 0:
        return damage
    return soft_limit(damage, technique_budget(actor.level, art))

def companion_damage(actor, mob, damage, *, clone=False, tier_number=5):
    if not ordinary(mob) or damage <= 0:
        return damage
    # Tier progression remains meaningful even when raw summon damage is capped.
    # 2%, 2.5%, 3%, 3.5%, 4% of baseline HP, independent of staff multipliers.
    per_thousand = CLONE_HIT_PERCENT*10 if clone else 15+5*max(1,min(5,int(tier_number)))
    return min(damage, max(1, reference_hp(actor.level)*per_thousand//1000))

def stomach_damage(actor, mob, damage):
    if not ordinary(mob):
        return damage
    return min(damage, max(1, reference_hp(actor.level)//100),
               max(1, mob.max_health//100))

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
    # Retain the authored distinctions between smoke, poison and explosive
    # tags. A capstone trap remains useful without becoming a nuke.
    scaled = max(damage, reference_hp(owner_level)*damage//1000)
    return min(scaled, max(damage, reference_hp(owner_level)*8//100))

def lingering_damage(mob, damage):
    if not ordinary(mob) or damage <= 0:
        return damage
    # Small linear scaling, not percentage-of-target-HP damage.
    return damage + max(0, int(mob.level)-10)//25
