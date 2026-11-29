"""Leveling, experience curve, and level-based jutsu unlocking.

Ninja levels use a cumulative SMAUG-style progressive curve:
``(level - 1) ** 3 * 1000`` total experience marks the start of a level.
Existing characters are migrated once while preserving their percentage
through the level they were already working on.
"""

from typing import List

import config
import data_jutsu
import samurai_sabre_progression
import storage
import shinobi_notices
from models import Player

MAX_LEVEL = 250
# Earning the last 25 levels (226-250) costs progressively more XP.
FINAL_STRETCH_START_LEVEL = 225
FINAL_STRETCH_BASE_XP_PERCENT = 150
FINAL_STRETCH_STEP_XP_PERCENT = 5
SCAN_LEVEL = 3
EXPERIENCE_CURVE_VERSION = 2
SAME_LEVEL_MOB_REWARD_PERCENT = 5
EASIER_MOB_PENALTY_PER_LEVEL = 0.10
HARDER_MOB_BONUS_PER_LEVEL = 0.03
HARDER_MOB_REWARD_CAP = 1.30

# Modest per-level resource growth; a real balance pass belongs to
# actual playtesting, not this initial slice.
HEALTH_PER_LEVEL = 8
CHAKRA_PER_LEVEL = 5
STAMINA_PER_LEVEL = 6


def initial_proficiency(player: Player) -> int:
    """Immortal staff learn new skills fully mastered; players start at zero."""
    return 100 if getattr(player, "_immortal_skill_mastery", False) else 0


def grant_immortal_jutsu(player: Player) -> bool:
    """Backfill the complete current skill catalog for authenticated staff."""
    if not getattr(player, "_immortal_skill_mastery", False):
        return False
    import commands
    import data_passives
    import tracking
    import tailed_beasts
    before = set(player.learned_skills)
    tailed_beasts.sync_tailed_beast_bomb(player)
    # Build from the live catalog, not the staff character's class or level.
    restricted = {j["display_name"] for j in data_jutsu.JUTSU.values()
                  if j.get("jinchuriki_only") and not (
                      player.jinchuriki_beast_key and player.jinchuriki_mastery >= 100)}
    names = dict.fromkeys(
        [j["display_name"] for j in data_jutsu.JUTSU.values()]
        + [name for category in commands.PRAC_CATEGORY_ORDER
           for name, _level in commands._skill_catalog_for_category(category)]
        + list(data_jutsu.UNIVERSAL_STARTING_SKILLS)
        + list(data_passives.PASSIVE_SKILLS)
        + [tracking.HIDDEN_TRACK_SKILL])
    changed = before != set(player.learned_skills)
    for name in names:
        if name in restricted or name.lower() == "sharingan genjutsu":
            continue
        if name not in player.learned_skills:
            player.learned_skills.append(name)
            changed = True
        if player.skill_proficiencies.get(name, 0) < 100:
            player.skill_proficiencies[name] = 100
            changed = True
    return changed


TRAINING_POINTS_PER_LEVEL = 6  # preserve progression through level 100
HIGH_LEVEL_TRAINING_POINTS_PER_LEVEL = 2  # preserve stat-training value without 900 excess points
PRACTICE_POINTS_BASE_PER_LEVEL = 3   # everyone gets at least this many

# Extra practice points per level scale with Wisdom, up to this many bonus
# points at the real attribute cap (config.MAX_ATTRIBUTE_VALUE = 40) --
# base 3 + bonus 6 = 9 pracs/level at maxed Wisdom. Below the default
# starting Wisdom (10) there's no bonus.
PRACTICE_BONUS_MAX = 6


# Extra HP/Chakra/Stamina per level scale directly and linearly with
# their own real stat, per direct request/confirmation ("Put no gain
# cap on hp chakra stamina so it can give benefit up until the max
# stat is reached" -> confirmed: a fixed, real bonus per point above
# the baseline of 10, with NO separate ceiling of its own -- the only
# real limit is the stat's own cap (config.MAX_ATTRIBUTE_VALUE, now
# 75). Confirmed directly: HP from Constitution, Stamina from
# Dexterity, Chakra from a blend of Intelligence (75%) and Wisdom
# (25%) -- all three at the same real rate, +0.5 per point.
RESOURCE_BONUS_PER_ATTRIBUTE_POINT = 0.5
CHAKRA_INTELLIGENCE_WEIGHT = 0.75  # confirmed directly: Chakra is "int + wisdom but majority int"
CHAKRA_WISDOM_WEIGHT = 0.25


def _wisdom_practice_bonus(wisdom: int) -> int:
    if wisdom <= 10:
        return 0
    span = config.MAX_ATTRIBUTE_VALUE - 10
    bonus = round((wisdom - 10) / span * PRACTICE_BONUS_MAX)
    return max(0, min(PRACTICE_BONUS_MAX, bonus))


def _constitution_health_bonus(constitution: int) -> int:
    """Genuinely uncapped, per direct confirmation -- +0.5 real HP
    per level for every point of Constitution above the baseline of
    10, with no separate ceiling of its own (only the stat's own cap
    of 75 limits this in practice)."""
    if constitution <= 10:
        return 0
    return round((constitution - 10) * RESOURCE_BONUS_PER_ATTRIBUTE_POINT)


def _dexterity_stamina_bonus(dexterity: int) -> int:
    """Genuinely uncapped, per direct confirmation -- +0.5 real
    Stamina per level for every point of Dexterity above the
    baseline of 10, same real shape as the Constitution HP bonus."""
    if dexterity <= 10:
        return 0
    return round((dexterity - 10) * RESOURCE_BONUS_PER_ATTRIBUTE_POINT)


def _chakra_gain_bonus(intelligence: int, wisdom: int) -> int:
    """Genuinely uncapped, per direct confirmation -- a blended
    Int/Wis score (Intelligence weighted at 75%, Wisdom at 25%,
    confirmed directly: "int + wisdom but majority int"), then the
    same real +0.5-per-point-above-10 rate applied to that blend,
    same shape as the Constitution HP bonus and Dexterity Stamina
    bonus."""
    blended = intelligence * CHAKRA_INTELLIGENCE_WEIGHT + wisdom * CHAKRA_WISDOM_WEIGHT
    if blended <= 10:
        return 0
    return round((blended - 10) * RESOURCE_BONUS_PER_ATTRIBUTE_POINT)


def cumulative_xp_for_level(level: int) -> int:
    """Total experience required to begin ``level`` (levels start at 1)."""
    level = max(1, min(MAX_LEVEL, int(level)))
    return (level - 1) ** 3 * 1000


def xp_for_next_level(level: int) -> int:
    """Cumulative experience required to advance from ``level``."""
    level = max(1, int(level))
    if level >= MAX_LEVEL:
        return cumulative_xp_for_level(MAX_LEVEL)
    return level ** 3 * 1000


def xp_band_for_level(level: int) -> int:
    """Experience contained in the level's current progression band."""
    if level >= MAX_LEVEL:
        return 0
    return xp_for_next_level(level) - cumulative_xp_for_level(level)


def mob_base_experience(mob_level: int) -> int:
    """Reward before player/mob level-difference scaling.

    A same-level kill is worth five percent of that level's XP band,
    producing roughly twenty even-level kills per level before bonuses.
    """
    mob_level = max(1, min(MAX_LEVEL - 1, int(mob_level)))
    return max(1, round(xp_band_for_level(mob_level) * SAME_LEVEL_MOB_REWARD_PERCENT / 100))


def mob_kill_experience(player_level: int, mob_level: int) -> int:
    """Level-scaled XP for one player killing one mob.

    Easier enemies lose ten percent per level but a valid kill always gives
    at least 1 XP, regardless of the level gap. Harder enemies gain three
    percent per level, capped at 130 percent. Group XP is split separately.
    """
    difference = int(mob_level) - int(player_level)
    if difference < 0:
        multiplier = max(0.0, 1.0 + difference * EASIER_MOB_PENALTY_PER_LEVEL)
    else:
        multiplier = min(HARDER_MOB_REWARD_CAP, 1.0 + difference * HARDER_MOB_BONUS_PER_LEVEL)
    return max(1, round(mob_base_experience(mob_level) * multiplier))


def migrate_experience_curve(player: Player) -> bool:
    """Move one legacy character to curve v2 without changing their level.

    The old curve used 1,000 XP bands. The fraction already completed in
    the current band is carried into the new cubic band. Returns whether the
    player changed so storage can persist the migration once.
    """
    if getattr(player, "experience_curve_version", 1) >= EXPERIENCE_CURVE_VERSION:
        return False

    level = max(1, min(MAX_LEVEL, int(player.level)))
    if level >= MAX_LEVEL:
        player.experience = cumulative_xp_for_level(MAX_LEVEL)
    else:
        old_floor = (level - 1) * 1000
        old_progress = max(0, min(1000, int(player.experience) - old_floor))
        progress_ratio = old_progress / 1000
        new_floor = cumulative_xp_for_level(level)
        player.experience = new_floor + round(xp_band_for_level(level) * progress_ratio)
    player.experience_curve_version = EXPERIENCE_CURVE_VERSION
    return True


def rank_level_cap(player: Player) -> int:
    """Return the maximum level permitted by this character's ninja rank."""
    import kage
    return min(MAX_LEVEL, kage.RANK_LEVEL_CAPS.get(player.village_rank, MAX_LEVEL))


def endgame_xp_cost_percent(level: int) -> int:
    """100% in regular levels; gradually 150%-270% for the last 25."""
    if level < FINAL_STRETCH_START_LEVEL:
        return 100
    return FINAL_STRETCH_BASE_XP_PERCENT + min(
        level - FINAL_STRETCH_START_LEVEL,
        MAX_LEVEL - FINAL_STRETCH_START_LEVEL - 1,
    ) * FINAL_STRETCH_STEP_XP_PERCENT


def credited_experience(player: Player, amount: int, cap: int) -> int:
    """Charge XP by level band, so a large gain cannot skip the endgame tax."""
    earned = max(0, int(amount))
    level = player.level
    progress = player.experience
    while earned > 0 and level < cap:
        threshold = xp_for_next_level(level)
        if progress >= threshold:
            level += 1
            continue
        distance = threshold - progress
        percent = endgame_xp_cost_percent(level)
        price = (distance * percent + 99) // 100
        if earned >= price:
            progress = threshold
            earned -= price
            level += 1
        else:
            progress += min(distance, earned * 100 // percent)
            break
    ceiling = (cumulative_xp_for_level(MAX_LEVEL) if cap == MAX_LEVEL
               else xp_for_next_level(cap) - 1)
    return min(progress, ceiling)


def grant_experience(player: Player, amount: int) -> List[str]:
    """Apply combat, skill or job experience without passing the rank cap."""
    cap = rank_level_cap(player)
    if player.level >= MAX_LEVEL or player.level >= cap:
        return []

    lines = []
    reached_levels = []
    # The selected prompt format determines an extra fractional award.
    # Import here because prompt.py imports leveling.py for token expansion.
    import prompt
    base_amount = max(0, int(amount))
    if base_amount and player.prompt_string == prompt.PRESETS["biran"]:
        bonus, player.xp_bonus_remainder = divmod(
            base_amount + player.xp_bonus_remainder, 20
        )
        amount = base_amount + bonus
    # Do not bank enough XP to skip levels after promotion.
    player.experience = credited_experience(player, amount, cap)

    while player.level < cap and player.level < MAX_LEVEL and player.experience >= xp_for_next_level(player.level):
        player.level += 1
        reached_levels.append(player.level)
        health_gain = HEALTH_PER_LEVEL + _constitution_health_bonus(player.constitution)
        chakra_gain = CHAKRA_PER_LEVEL + _chakra_gain_bonus(player.intelligence, player.wisdom)
        stamina_gain = STAMINA_PER_LEVEL + _dexterity_stamina_bonus(player.dexterity)
        import reincarnation
        health_gain = reincarnation.augment_resource_gain(player, "health", health_gain)
        chakra_gain = reincarnation.augment_resource_gain(player, "chakra", chakra_gain)
        stamina_gain = reincarnation.augment_resource_gain(player, "stamina", stamina_gain)
        training_gain = (TRAINING_POINTS_PER_LEVEL if player.level <= 100
                         else HIGH_LEVEL_TRAINING_POINTS_PER_LEVEL)
        practice_gain = PRACTICE_POINTS_BASE_PER_LEVEL + _wisdom_practice_bonus(player.wisdom)

        player.maximum_health += health_gain
        player.maximum_chakra += chakra_gain
        player.maximum_stamina += stamina_gain
        player.health = player.maximum_health
        player.chakra = player.maximum_chakra
        player.stamina = player.maximum_stamina
        player.training_points += training_gain
        player.practice_points += practice_gain

        lines.append(f"&YYou have reached level {player.level}!&x")
        if player.level >= 100 and player.level % 25 == 0:
            lines.append("&CYour fully mastered jutsu benefit from increased combat breakthrough power. Unmastered techniques do not.&x")
        lines.append(
            f"  &R+{health_gain} Max Health&x  &B+{chakra_gain} Max Chakra&x  "
            f"&G+{stamina_gain} Max Stamina&x  &C+{training_gain} Training Point(s)&x  "
            f"&W+{practice_gain} Practice Point(s)&x"
        )
        if player.level == 10 and not player.chakra_nature_revealed:
            lines.append("&CYour first chakra nature can now be revealed with 'channel chakra paper'.&x")
        if player.level == 25 and not player.chakra_nature_secondary_revealed:
            lines.append("&CYour second chakra nature is available. Channel another Sheet of Chakra Paper before choosing in your village Kage chamber.&x")

        import data_crafting
        for name in data_crafting.sync_forge_skills(player,initial_proficiency(player)):
            lines.append(f"You have unlocked:\n  {name}")
        unlocked = data_jutsu.jutsu_for_class_at_level(player.primary_class, player.level)
        for key in unlocked:
            display = data_jutsu.JUTSU[key]["display_name"]
            if display not in player.learned_skills:
                player.learned_skills.append(display)
                player.skill_proficiencies[display] = initial_proficiency(player)
                lines.append(f"You have unlocked:\n  {display}")

        import whirlpool_fuinjutsu
        for name in whirlpool_fuinjutsu.sync_skills(player):
            lines.append(f"You have unlocked:\n  {name}")

        import data_kekkei_genkai
        known_before = set(player.learned_skills)
        data_kekkei_genkai.sync_elemental_techniques(player)
        for name in set(player.learned_skills) - known_before:
            lines.append(f"You have unlocked:\n  {name}")

        if player.level >= data_jutsu.APPRAISAL_LEVEL_REQUIREMENT and "Examine" not in player.learned_skills:
            player.learned_skills.append("Examine")
            player.skill_proficiencies["Examine"] = initial_proficiency(player)
            lines.append("You have unlocked:\n  Examine")

        if player.level >= SCAN_LEVEL and "Scan" not in player.learned_skills:
            player.learned_skills.append("Scan")
            player.skill_proficiencies["Scan"] = initial_proficiency(player)
            lines.append("You have unlocked:\n  Scan")

        import tracking
        if player.level >= tracking.HIDDEN_TRACK_LEVEL and tracking.HIDDEN_TRACK_SKILL not in player.learned_skills:
            player.learned_skills.append(tracking.HIDDEN_TRACK_SKILL)
            player.skill_proficiencies[tracking.HIDDEN_TRACK_SKILL] = initial_proficiency(player)
            lines.append("You have unlocked:\n  Hidden Tracking (passive)")

        if player.level >= data_jutsu.CHAKRA_CHARGE_LEVEL and "Chakra Charge" not in player.learned_skills:
            player.learned_skills.append("Chakra Charge")
            player.skill_proficiencies["Chakra Charge"] = initial_proficiency(player)
            lines.append("You have unlocked:\n  Chakra Charge")

        import data_handsigns
        if player.level >= data_handsigns.HANDSIGNS_MIN_LEVEL and "Handsigns" not in player.learned_skills:
            player.learned_skills.append("Handsigns")
            player.skill_proficiencies["Handsigns"] = initial_proficiency(player)
            lines.append("You have unlocked:\n  Handsigns")

        # Every class automatically gains Second/Third Attack at 25/75.
        # Fourth/Fifth Attack remain Bukijutsu-only, scroll learned.
        for skill_name, required_level, _required_class in data_jutsu.MULTI_ATTACK_SKILLS:
            if skill_name not in data_jutsu.AUTO_MULTI_ATTACK_SKILLS:
                continue
            if player.level >= required_level and skill_name not in player.learned_skills:
                player.learned_skills.append(skill_name)
                player.skill_proficiencies.setdefault(skill_name, initial_proficiency(player))
                lines.append(f"You have unlocked:\n  {skill_name}")

        for passive in samurai_sabre_progression.sync_passives(player):
            lines.append(f"You have unlocked:\n  {passive} (passive +5% Samurai Sabre damage)")

        import sword_styles
        if player.primary_class == "bukijutsu":
            for school, details in sword_styles.STYLES.items():
                if player.level >= details["level"] and school not in player.learned_skills:
                    player.learned_skills.append(school)
                    player.skill_proficiencies.setdefault(school, initial_proficiency(player))
                    lines.append(f"You have unlocked:\n  {school}")

        import hyuga
        for new_skill in hyuga.sync(player):
            lines.append(f"You have unlocked:\\n  {new_skill}")
        import six_paths
        lines.extend(six_paths.sync_skills(player))
        # Save immediately -- a crash right after a level-up shouldn't cost
        # the player the level they just earned.
        storage.save_player(player)

    if reached_levels and player.level == cap and cap < MAX_LEVEL:
        lines.append(f"&YRank cap reached: level {cap}. Earn the next ninja rank to continue leveling.&x")
    for reached_level in reached_levels:
        shinobi_notices.announce_level(player, reached_level)
    return lines


def sync_universal_skills(player: Player) -> List[str]:
    """Called once at login (both a returning player AND an immortal --
    every account has a Player underneath) to bring an older character
    up to date with anything added or renamed since they were created:
    a skill renamed since (data_jutsu.SKILL_RENAMES) is migrated in
    place, keeping its current proficiency; any universal starting
    skill (data_jutsu.UNIVERSAL_STARTING_SKILLS) the character doesn't
    have yet -- because it was added to the game after their character
    was made -- is granted at 0%; and (Section 135, per direct
    request/confirmation: "make sure that all skills that have been
    added are being allocated when a player logs in") any class jutsu
    the player's CURRENT level already qualifies for, added to the
    game since their last login, is granted the same way -- catching
    what the ordinary level-up mechanism (data_jutsu.
    jutsu_for_class_at_level) can never retroactively catch on its
    own, since it only fires on an active level-up event. Kekkei
    Genkai-gated jutsu are deliberately excluded from this last check.
    Returns messages to show the player; empty if nothing changed. A
    freshly-created character already has everything, so this is a
    harmless no-op for them."""
    lines = []
    changed = "Sharingan Genjutsu" in player.skill_proficiencies or any(
        skill.lower() == "sharingan genjutsu" for skill in player.learned_skills)
    player.learned_skills = [skill for skill in player.learned_skills
                             if skill.lower() != "sharingan genjutsu"]
    player.skill_proficiencies.pop("Sharingan Genjutsu", None)
    # Remove legacy Bukijutsu-only passive attacks from other classes.
    # Leave proficiency saved so switching back to Bukijutsu can restore
    # progress, but no one can practice or use them in the wrong class.
    if player.primary_class != "bukijutsu" and not getattr(player, "_immortal_skill_mastery", False):
        buki_attacks = {name for name, _level, requirement in data_jutsu.MULTI_ATTACK_SKILLS
                        if requirement == "bukijutsu"}
        if any(name in buki_attacks for name in player.learned_skills):
            changed = True
        player.learned_skills = [name for name in player.learned_skills
                                 if name not in buki_attacks]

    for old_name, new_name in data_jutsu.SKILL_RENAMES.items():
        if old_name == new_name:
            continue
        if old_name in player.learned_skills:
            if new_name in player.learned_skills:
                player.learned_skills.remove(old_name)
            else:
                idx = player.learned_skills.index(old_name)
                player.learned_skills[idx] = new_name
            lines.append(f"&Y(Your existing {old_name} skill is now named {new_name}.)&x")
        if old_name in player.skill_proficiencies:
            changed = True
            previous = player.skill_proficiencies.pop(old_name)
            player.skill_proficiencies[new_name] = max(
                previous, player.skill_proficiencies.get(new_name, 0))
        for attribute in ("practiced_skills", "practice_exempt_skills"):
            skills = getattr(player, attribute, None)
            if skills is not None and old_name in skills:
                changed = True
                skills[:] = list(dict.fromkeys(
                    new_name if skill == old_name else skill for skill in skills))
        if getattr(player, "signature_move", None) == old_name:
            changed = True
            player.signature_move = new_name

    for skill in data_jutsu.UNIVERSAL_STARTING_SKILLS:
        # Resolve through any rename first -- UNIVERSAL_STARTING_SKILLS
        # might still list the pre-rename name if it wasn't updated
        # alongside SKILL_RENAMES; without this, a just-renamed skill
        # would look "missing" under its old name and get re-granted,
        # undoing the rename above.
        current_name = data_jutsu.SKILL_RENAMES.get(skill, skill)
        if current_name not in player.learned_skills:
            player.learned_skills.append(current_name)
            player.skill_proficiencies[current_name] = initial_proficiency(player)
            lines.append(f"&Y(New since your last login: you have learned {current_name}!)&x")

    if (
        player.level >= data_jutsu.APPRAISAL_LEVEL_REQUIREMENT
        and "Examine" not in player.learned_skills
    ):
        player.learned_skills.append("Examine")
        player.skill_proficiencies["Examine"] = initial_proficiency(player)
        lines.append("&Y(New since your last login: you have learned Examine!)&x")

    if player.level >= SCAN_LEVEL and "Scan" not in player.learned_skills:
        player.learned_skills.append("Scan")
        player.skill_proficiencies["Scan"] = initial_proficiency(player)
        lines.append("&Y(New since your last login: you have learned Scan!)&x")

    import tracking
    if player.level >= tracking.HIDDEN_TRACK_LEVEL and tracking.HIDDEN_TRACK_SKILL not in player.learned_skills:
        player.learned_skills.append(tracking.HIDDEN_TRACK_SKILL)
        player.skill_proficiencies[tracking.HIDDEN_TRACK_SKILL] = initial_proficiency(player)
        lines.append("&Y(New since your last login: you have learned Hidden Tracking!)&x")

    if player.level >= data_jutsu.CHAKRA_CHARGE_LEVEL and "Chakra Charge" not in player.learned_skills:
        player.learned_skills.append("Chakra Charge")
        player.skill_proficiencies["Chakra Charge"] = initial_proficiency(player)
        lines.append("&Y(New since your last login: you have learned Chakra Charge!)&x")

    # Backfill previously missed level-unlocked skills on every login.
    import data_handsigns
    if (player.level >= data_handsigns.HANDSIGNS_MIN_LEVEL
            and "Handsigns" not in player.learned_skills):
        player.learned_skills.append("Handsigns")
        player.skill_proficiencies.setdefault("Handsigns", initial_proficiency(player))
        lines.append("&Y(New since your last login: you have learned Handsigns!)&x")

    # Catch up all returning characters who missed universal extra attacks.
    # Preserve existing proficiency, including on characters who previously
    # learned them under the older scroll-only release.
    for skill_name, required_level, _required_class in data_jutsu.MULTI_ATTACK_SKILLS:
        if skill_name not in data_jutsu.AUTO_MULTI_ATTACK_SKILLS:
            continue
        if player.level >= required_level and skill_name not in player.learned_skills:
            player.learned_skills.append(skill_name)
            player.skill_proficiencies.setdefault(skill_name, initial_proficiency(player))
            lines.append(f"&Y(New since your last login: you have learned {skill_name}!)&x")

    # Fourth/Fifth Attack are still scroll-only, never login backfilled.

    for passive in samurai_sabre_progression.sync_passives(player):
        lines.append(f"&Y(New since your last login: you have learned {passive}!)&x")

    import sword_styles
    if player.primary_class == "bukijutsu":
        for school, details in sword_styles.STYLES.items():
            if player.level >= details["level"] and school not in player.learned_skills:
                player.learned_skills.append(school)
                player.skill_proficiencies.setdefault(school, initial_proficiency(player))
                lines.append(f"&Y(New since your last login: you have learned {school}!)&x")

    # Per direct request/confirmation (Section 135): "make sure that
    # all skills that have been added are being allocated when a
    # player logs in." A real, genuine gap found here: any jutsu with
    # a real level_requirement is correctly auto-granted the moment a
    # matching-class player LEVELS UP into it (data_jutsu.
    # jutsu_for_class_at_level, called from an active level-up event)
    # -- but a returning player whose level ALREADY qualifies for a
    # jutsu added to the game since their last login (e.g. Silent
    # Genjutsu, Counter Kunai) never received it at all, since that
    # function is never called at login, only on an actual level-up.
    # all_unlocked_for_class uses <= rather than ==, so it correctly
    # catches every such jutsu regardless of when the player first
    # crossed that level threshold.
    import data_crafting
    for name in data_crafting.sync_forge_skills(player,initial_proficiency(player)):
        lines.append(f"&Y(New since your last login: you have learned {name}!)&x")
    for jutsu_key in data_jutsu.all_unlocked_for_class(player.primary_class, player.level):
        jutsu_data = data_jutsu.JUTSU[jutsu_key]
        if jutsu_data.get("kkg_gate"):
            # A Kekkei Genkai-gated jutsu (e.g. Mangekyo techniques) is
            # deliberately excluded from learned_skills entirely, per
            # its own real, existing design -- gated by the bloodline
            # ability itself, not a normal class/level unlock.
            continue
        display_name = jutsu_data["display_name"]
        if display_name not in player.learned_skills:
            player.learned_skills.append(display_name)
            player.skill_proficiencies[display_name] = initial_proficiency(player)
            lines.append(f"&Y(New since your last login: you have learned {display_name}!)&x")

    import whirlpool_fuinjutsu
    for name in whirlpool_fuinjutsu.sync_skills(player):
        lines.append(f"&Y(New Whirlpool sealing art: {name}!)&x")

    import data_kekkei_genkai
    known_before = set(player.learned_skills)
    ice_changed = data_kekkei_genkai.sync_elemental_techniques(player)
    for name in player.learned_skills:
        if name not in known_before:
            lines.append(f"&Y(New since your last login: you have learned {name}!)&x")

    import hyuga
    for new_skill in hyuga.sync(player):
        lines.append(f"&Y(New Byakugan technique: {new_skill}!)&x")
    import six_paths
    lines.extend(six_paths.sync_skills(player))
    import tailed_beasts
    bomb_changed = tailed_beasts.sync_tailed_beast_bomb(player)
    staff_changed = grant_immortal_jutsu(player)
    if lines or ice_changed or bomb_changed or changed or staff_changed:
        storage.save_player(player)

    return lines
