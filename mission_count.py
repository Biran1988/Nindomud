"""Persistent administrative mission-count adjustment; never grant mission rewards."""
import config
import storage

MAX_COUNT = 1_000_000
USAGE = "Usage: setmissions <player> <0-1000000>"

def completed_count(player):
    """Actual recorded completions plus a signed staff correction."""
    return max(0, len(player.completed_missions) + getattr(player, "mission_completion_adjustment", 0))

def command(session, args):
    """Biran only: set the effective mission total on a named character."""
    account = getattr(session, "account", None)
    if (not account or account.staff_level != "implementor"
            or account.name.casefold() != config.ADMIN_NAME.casefold()):
        session.send("You don't have access to that.")
        return
    if len(args) != 2 or not args[1].isascii() or not args[1].isdigit() or len(args[1]) > 7:
        session.send(USAGE)
        return
    amount = int(args[1])
    if not 0 <= amount <= MAX_COUNT:
        session.send(USAGE)
        return
    import immortal_practice
    try:
        matches = [p for p, _ in immortal_practice._characters()
                   if p.name.casefold() == args[0].casefold()]
    except (OSError, ValueError) as error:
        session.send(f"Could not read player saves: {error}")
        return
    if len(matches) != 1:
        session.send("No character with that exact name was found.")
        return
    player = matches[0]
    previous = getattr(player, "mission_completion_adjustment", 0)
    old_total = completed_count(player)
    player.mission_completion_adjustment = amount - len(player.completed_missions)
    try:
        storage.save_player(player)
    except (OSError, ValueError) as error:
        player.mission_completion_adjustment = previous
        session.send(f"Could not save {player.name}: {error}")
        return
    session.send(f"&Y{player.name}: completed missions set to {amount} (previously {old_total}).&x")
