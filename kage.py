"""
Kage NPCs (Sections 5-6).

Each village's Kage lives in a dedicated chamber room and responds to a
small set of recognized phrases. Kage are independent per village by
construction (a plain dict keyed by village), so editing one village's
dialogue can never affect another's, satisfying Section 35's
independent-program requirement even without a full scripting engine.
"""

from typing import List, Tuple

import data_headbands
from data_villages import VILLAGES
from models import Player

KAGE_NAMES = {
    "whirlpool": "the Whirlpool Leader",
    "leaf": "the Hokage",
    "stone": "the Tsuchikage",
    "water": "the Mizukage",
    "cloud": "the Raikage",
    "sand": "the Kazekage",
}

# Normal ranks end at Jounin. Chuunin requires the Chuunin Exam, not a Kage
# promotion. Kage is a separate Implementor-only appointment.
# Ordinary rank promotions require reaching the current rank cap plus missions.
STUDENT_LEVEL_CAP = 10
# Rank-based caps on combat levels; Kage is an Implementor appointment.
RANK_LEVEL_CAPS = {
    "student": STUDENT_LEVEL_CAP,
    "genin": 35,
    "chunin": 65,
    "special jonin": 200,
    "jonin": 250,
}

PROMOTION_LADDER: List[Tuple[int, int, str]] = [
]

RANK_ORDER = ["student", "genin", "chunin", "special jonin", "jonin"]


def rank_label(rank: str) -> str:
    """Player-facing rank spelling; saved and scripting rank IDs stay compatible."""
    if not rank:
        return "Student"
    key = str(rank).strip().lower()
    return {
        "chunin": "Chuunin", "chuunin": "Chuunin",
        "special jonin": "Special Jounin", "special jounin": "Special Jounin",
        "jonin": "Jounin", "jounin": "Jounin",
        "elite jonin": "Elite Jounin", "elite jounin": "Elite Jounin",
    }.get(key, str(rank).title())

# Kage and Village Elder are titles, not earned progression ranks.
# Kage appointment never changes earned rank or its level cap.


def display_rank(player: Player) -> str:
    """Display the earned rank and appointment without conflating them."""
    earned = rank_label(player.village_rank)
    return f"{earned} (Kage)" if getattr(player, "is_kage", False) else earned

# Standard promotions stop at Jounin; the Chuunin transition uses its exam.
PROMOTIONS_ENABLED = True


def kage_title(village: str) -> str:
    return KAGE_NAMES.get(village, "the " + VILLAGES[village]["kage_title"])


def handle_mission_redirect(player: Player) -> str:
    """The Kage no longer hands out missions directly -- only the
    village mission board does. This is just a flavor redirect."""
    return f"{kage_title(player.village)} says, \"I don't hand out missions myself -- check the mission board.\""


def rank_announcement(player_name: str, new_rank: str) -> str:
    """A rank-specific celebration, using the normal MUD color codes."""
    label = rank_label(new_rank)
    flavor = {
        "Genin": "A new shinobi rises! Their ninja journey has begun.",
        "Chuunin": "Through courage and skill, a shinobi earns greater honor.",
        "Special Jounin": "A master of their craft has risen above the ranks.",
        "Jounin": "The shinobi world welcomes a warrior of the highest rank!",
    }.get(label, "A new milestone has been reached on the shinobi path!")
    if label == "Jounin":
        return "\n".join(("", "&Y" + "=" * 70 + "&x",
            "&Y                    A LEGEND HAS RISEN&x", "",
            f"&W{player_name}&x &Yhas attained the highest ninja rank!&x",
            "&WThrough countless battles, unwavering determination and extraordinary mastery,&x",
            "&Ythe shinobi world welcomes a warrior of the highest attainable rank.&x",
            "&G                         J O U N I N&x",
            "&YLet every nation recognize this achievement!&x",
            "&Y" + "=" * 70 + "&x", ""))
    border = "=" * 62
    return "\n".join((
        "",
        f"&Y{border}&x",
        "&Y                 [ SHINOBI WORLD ANNOUNCEMENT ]&x",
        "",
        f"  &W{player_name}&x &Yhas been promoted to &G{label.upper()}&Y!&x",
        f"  &W{flavor}&x",
        "  &YJoin us in congratulating this shinobi!&x",
        "",
        f"&Y{border}&x",
        "",
    ))


def announce_rank_up(player_name: str, new_rank: str) -> None:
    """Celebrate earned rank changes across every connected playing session."""
    import session as session_module

    message = rank_announcement(player_name, new_rank)
    for s in list(session_module.ACTIVE_SESSIONS):
        if s.state.name == "PLAYING":
            s.send(message)
            s.send_prompt()


GENIN_PROMOTION_MISSION_POINTS = 50


def grandfather_legacy_rank(player: Player) -> tuple[str, str] | None:
    """One-time upgrade for pre-rank-cap characters already ABOVE their cap.

    Give the first ordinary earned rank covering the saved level.
    Never appoint Kage or an obsolete rank. The caller handles persistence.
    """
    ordinary = ("student", "genin", "chunin", "special jonin", "jonin")
    original = player.village_rank
    if original not in ordinary:
        return None
    index = ordinary.index(original)
    while (index < len(ordinary) - 1
           and player.level > RANK_LEVEL_CAPS[ordinary[index]]):
        index += 1
    chosen = ordinary[index]
    if chosen == original:
        return None

    # Crossing Student -> Genin must grant the same 50 mission points
    # as Iruka's exam, exactly once during the old-save migration.
    if original == "student":
        player.mission_points += GENIN_PROMOTION_MISSION_POINTS
        player.mission_points_earned_total += GENIN_PROMOTION_MISSION_POINTS
    player.village_rank = chosen
    data_headbands.apply_rank_headband(player, chosen)
    return original, chosen


def migrate_removed_rank(player: Player) -> bool:
    """Convert removed legacy ranks on load without altering level or XP."""
    if player.village_rank not in ("elite jonin", "village elder"):
        return False
    player.village_rank = "jonin"
    data_headbands.apply_rank_headband(player, "jonin")
    return True


def award_genin_mission_points_if_applicable(session, player, new_rank: str) -> None:
    """Per direct request/confirmation (Section 157): "when soemone
    becomes a genin have it award 50 mission points ontop of the
    headband." Confirmed to apply regardless of which real path
    caused the promotion (Iruka's own hardcoded academy check, or the
    generic set_rank program action, if a builder ever uses it for
    genin on some other NPC) -- a single, centralized real function
    both call directly, rather than duplicating this award at every
    site that might ever promote someone to genin. A no-op for any
    other rank."""
    if new_rank != "genin":
        return
    player.mission_points += GENIN_PROMOTION_MISSION_POINTS
    player.mission_points_earned_total += GENIN_PROMOTION_MISSION_POINTS
    session.send(f"&GYou receive {GENIN_PROMOTION_MISSION_POINTS} mission point(s) for passing the Genin Exam.&x")


def handle_promotion_request(player: Player) -> str:
    if not PROMOTIONS_ENABLED:
        return (
            f"{kage_title(player.village)} says, \"Promotions aren't handled through me yet -- "
            f"focus on mastering the basics for now.\""
        )

    if player.village_rank == "student":
        return (f"{kage_title(player.village)} says, \"Students must pass their academy Genin Exam "
                "to advance to Genin rank.\"")

    current_index = RANK_ORDER.index(player.village_rank) if player.village_rank in RANK_ORDER else -1
    from mission_count import completed_count
    completed = completed_count(player)

    if player.village_rank == "genin":
        return (
            f"{kage_title(player.village)} says, \"I don't hand out that promotion myself -- "
            f"the Chuunin Exam decides who's ready. Take the exam ('exam') once you're qualified.\""
        )

    if player.village_rank == "chunin":
        return ("Special Jounin requires level 65, 75 completed missions and a 150% signature from your class or a qualifying combat technique. "
                "Ask your village Kage about the Special Jounin Exam to begin.")

    if player.village_rank == "special jonin":
        return ("The Grand Jounin Examination requires level 200, 750 completed missions, "
                "all learned combat arts at 100% and a 150% signature. Visit your Kage and type EXAM.")

    for min_level, min_missions, next_rank in PROMOTION_LADDER:
        target_index = RANK_ORDER.index(next_rank)
        if target_index != current_index + 1:
            continue
        if player.level < min_level or completed < min_missions:
            return (
                f"{kage_title(player.village)} says, \"Not yet. You need at least level "
                f"{min_level} and {min_missions} completed mission(s) for promotion to "
                f"{rank_label(next_rank)}.\""
            )
        player.village_rank = next_rank
        data_headbands.apply_rank_headband(player, next_rank)
        announce_rank_up(player.name, next_rank)
        return (
            f"{kage_title(player.village)} says, \"Well done. I hereby promote you to "
            f"{rank_label(next_rank)}.\"\n&YYou are promoted to {rank_label(next_rank)}!&x"
        )

    return f"{kage_title(player.village)} says, \"There is no further promotion available for you right now.\""
