"""Equipment workmanship and rare forging patterns, stored per unique VNUM."""
import random

# Stat and durability percentages are applied once at creation, never on equip.
QUALITIES = {
    "ordinary": (100, 100),
    "superior": (105, 110),
    "exceptional": (110, 120),
    "masterwork": (120, 135),
}
ODDS = (
    (100, (25, 40, 25, 10)),
    (75, (45, 35, 18, 2)),
    (50, (65, 30, 5, 0)),
    (25, (85, 15, 0, 0)),
    (0, (100, 0, 0, 0)),
)
# Patterns are sidegrades; a recipe does not require any additional material.
# These are learned independently for each MAKE skill through successful crafts.
PATTERNS = {
    "tempered": {"minimum": 80, "chance": 5, "stats": 90, "durability": 150},
    "refined": {"minimum": 95, "chance": 2, "stats": 110, "durability": 80},
}


def proficiency(player, skill):
    return max(0, min(100, int(player.skill_proficiencies.get(skill, 0))))


def odds(percent):
    percent = max(0, min(100, int(percent)))
    return next(weights for minimum, weights in ODDS if percent >= minimum)


def roll_quality(percent, randint=None):
    weights = odds(percent)
    if weights[0] == 100:
        return "ordinary"
    roll = (randint or random.randint)(1, 100)
    for quality, weight in zip(QUALITIES, weights):
        roll -= weight
        if roll <= 0:
            return quality
    return "ordinary"


def known(player, skill, pattern):
    return pattern in PATTERNS and pattern in player.forge_recipes.get(skill, [])


def pattern_allowed(player, skill, pattern):
    return not pattern or (known(player, skill, pattern)
                           and proficiency(player, skill) >= PATTERNS[pattern]["minimum"])


def discover(player, skill, randint=None):
    """At most one new pattern per successful standard forge, per family."""
    percent = proficiency(player, skill)
    for pattern, data in reversed(tuple(PATTERNS.items())):
        if percent < data["minimum"] or known(player, skill, pattern):
            continue
        if (randint or random.randint)(1, 100) <= data["chance"]:
            player.forge_recipes.setdefault(skill, []).append(pattern)
            return pattern
    return None


def scale(value, quality, pattern=None, *, durability=False):
    index = 1 if durability else 0
    q = QUALITIES.get(quality, QUALITIES["ordinary"])[index]
    p = PATTERNS.get(pattern, {}).get("durability" if durability else "stats", 100)
    return max(1, (int(value) * q * p + 5000) // 10000) if value > 0 else 0


def description(proto):
    if not proto or not proto.get("craft_materials"):
        return None
    quality = proto.get("craft_quality", "ordinary")
    pattern = proto.get("craft_pattern", "")
    return quality.title() + (" / " + pattern.title() + " pattern" if pattern in PATTERNS else "")


def recipe_lines(player):
    import data_crafting
    lines = ["&WCrafting recipes and workmanship&x",
             "Weapons: first eligible matching ingot pair. Armor and backpacks: first eligible matching fabric pair. See HELP TAILORING.",
             "Known patterns: append 'pattern tempered' or 'pattern refined' after the item name.",
             "Discover patterns through successful standard crafts at the required proficiency.",
             "Tempered: 80%, 5% discovery; -10% stats, +50% durability.",
             "Refined: 95%, 2% discovery; +10% stats, -20% durability.",
             "Quality odds (ordinary / superior / exceptional / masterwork):"]
    for kind, (skill, _) in data_crafting.FORGE_SKILLS.items():
        if skill not in player.learned_skills:
            continue
        percent = proficiency(player, skill)
        names = [p.title() for p in PATTERNS if known(player, skill, p)]
        lines.append(f"{skill} {percent}%: {'/'.join(str(x) for x in odds(percent))}% | "
                     + (", ".join(names) if names else "No rare patterns discovered"))
    return lines
