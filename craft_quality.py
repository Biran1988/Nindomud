"""Equipment workmanship, stored per unique VNUM."""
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


def scale(value, quality, *, durability=False):
    index = 1 if durability else 0
    q = QUALITIES.get(quality, QUALITIES["ordinary"])[index]
    return max(1, (int(value) * q + 50) // 100) if value > 0 else 0


def description(proto):
    if not proto or not proto.get("craft_materials"):
        return None
    quality = proto.get("craft_quality", "ordinary")
    return quality.title()


def recipe_lines(player):
    import data_crafting
    lines = ["&WCrafting recipes and workmanship&x",
             "Weapons: first eligible matching ingot pair. Armor and backpacks: first eligible matching fabric pair. See HELP TAILORING.",
             "Quality odds (ordinary / superior / exceptional / masterwork):"]
    for kind, (skill, _) in data_crafting.FORGE_SKILLS.items():
        if skill not in player.learned_skills:
            continue
        percent = proficiency(player, skill)
        if kind == "backpack":
            lines.append(f"{skill} {percent}%: fixed fabric-based capacity; no workmanship roll.")
            continue
        lines.append(f"{skill} {percent}%: {'/'.join(str(x) for x in odds(percent))}%")
    return lines
