"""Administrator bulk proficiency editor for existing learned skills.

All reads include offline character saves and live or link-dead characters.
This command never awards a skill the character has not already learned.
"""
import data_jutsu
import skill_training
import storage


USAGE = (
    "Usage: setallprac who <skill or jutsu> | "
    "setallprac <skill or jutsu> <1-100>"
)


def _characters():
    """Live state overrides disk snapshots, including protected link-dead players."""
    import session as session_module
    players = {p.name.casefold(): (p, False) for p in storage.all_players()}
    for s in session_module.ACTIVE_SESSIONS:
        if s.player and getattr(s.state, "name", "") not in ("CLOSED",):
            players[s.player.name.casefold()] = (s.player, True)
    return [players[key] for key in sorted(players)]


def _resolve_name(query, characters):
    query = query.strip().casefold()
    names = {}
    for key, spec in data_jutsu.JUTSU.items():
        name = spec["display_name"]
        names[name.casefold()] = name
        names.setdefault(key.casefold(), name)
    for player, _ in characters:
        for name in (*player.learned_skills, *player.skill_proficiencies.keys()):
            names.setdefault(name.casefold(), name)

    if query in names:
        return names[query], ()
    # Unique prefixes are useful for lengthy jutsu names, but a partial
    # match must not silently select one of multiple real techniques.
    found = sorted({name for key, name in names.items() if key.startswith(query)})
    if len(found) == 1:
        return found[0], ()
    return None, tuple(found)


def _learned(player, skill_name):
    return any(s.casefold() == skill_name.casefold()
               for s in (*player.learned_skills, *player.skill_proficiencies.keys()))


def _actual_key(player, skill_name):
    for name in (*player.skill_proficiencies.keys(), *player.learned_skills):
        if name.casefold() == skill_name.casefold():
            return name
    return skill_name


def command(session, args):
    if not session.account or session.account.staff_level not in ("administrator", "implementor"):
        session.send("Only Administrators and Implementors may change global skill proficiency.")
        return

    if not args:
        session.send(USAGE)
        return

    listing = args[0].casefold() == "who"
    if listing:
        query = " ".join(args[1:]).strip()
    else:
        if len(args) < 2:
            session.send(USAGE)
            return
        query = " ".join(args[:-1]).strip()
        try:
            percentage = int(args[-1])
        except ValueError:
            session.send(USAGE)
            return
        if not 1 <= percentage <= 100:
            session.send("Proficiency must be a whole percentage from 1 to 100.")
            return

    if not query:
        session.send(USAGE)
        return

    try:
        characters = _characters()
    except (OSError, ValueError) as error:
        session.send(f"Could not read player saves: {error}")
        return

    skill_name, ambiguous = _resolve_name(query, characters)
    if skill_name is None:
        if ambiguous:
            session.send("Ambiguous skill or jutsu. Be more specific: "
                         + ", ".join(ambiguous[:12]))
        else:
            session.send(f"Unknown skill or jutsu: {query}.")
        return

    applicable = [(player, live) for player, live in characters
                  if _learned(player, skill_name)]

    if listing:
        lines = [f"&W{skill_name}: existing character proficiencies&x"]
        for player, live in applicable:
            key = _actual_key(player, skill_name)
            amount = player.skill_proficiencies.get(key, 0)
            tag = "online" if live else "offline"
            lines.append(f"  {player.name:<20} {amount:>3}% ({tag})")
        lines.append(f"{len(applicable)} character(s) know this skill.")
        session.send_paginated("\n".join(lines))
        return

    updated = 0
    errors = []
    for player, live in applicable:
        key = _actual_key(player, skill_name)
        previous = player.skill_proficiencies.get(key)
        practiced_before = list(player.practiced_skills)
        player.skill_proficiencies[key] = percentage
        # This is an administrator-granted teacher-equivalent proficiency,
        # not a new jutsu unlock. Preserve the ordinary practiced-once
        # gate by marking skills already learned, never adding new skills.
        if any(name.casefold() == key.casefold() for name in player.learned_skills):
            skill_training.mark_practiced(player, key)
        try:
            storage.save_player(player)
        except (OSError, ValueError) as error:
            if previous is None:
                player.skill_proficiencies.pop(key, None)
            else:
                player.skill_proficiencies[key] = previous
            player.practiced_skills = practiced_before
            errors.append(f"{player.name}: {error}")
            continue
        updated += 1

    session.send(
        f"&YSet {skill_name} to {percentage}% for {updated} existing "
        f"character(s); {len(characters) - len(applicable)} without that "
        f"skill skipped, {len(errors)} save failure(s).&x"
    )
    for error in errors[:5]:
        session.send(f"&R{error}&x")


NAMED_USAGE = "Usage: setprac <player> <skill or jutsu> [1-100] | setprac <player> all [1-100] | setallskills <player>"


def named_command(session, args):
    """Set existing learned skills for one named online or offline character."""
    import config
    if not session.account or session.account.staff_level not in config.STAFF_LEVELS[1:]:
        session.send("Only immortals may change a named player's mastery.")
        return
    if len(args) < 2:
        session.send(NAMED_USAGE)
        return
    percentage = 100
    query_parts = args[1:]
    if query_parts[-1].lstrip("+-").isdigit():
        percentage = int(query_parts[-1])
        query_parts = query_parts[:-1]
    if not query_parts or not 1 <= percentage <= 100:
        session.send(NAMED_USAGE)
        return
    try:
        characters = _characters()
    except (OSError, ValueError) as error:
        session.send(f"Could not read player saves: {error}")
        return
    matches = [p for p, _ in characters if p.name.casefold() == args[0].casefold()]
    if len(matches) != 1:
        session.send("No character with that exact name was found.")
        return
    player = matches[0]
    query = " ".join(query_parts).strip()
    known = list(dict.fromkeys(player.learned_skills))
    if query.casefold() == "all":
        selected = known
    else:
        name, ambiguous = _resolve_name(query, [(player, True)])
        selected = [skill for skill in known if name and skill.casefold() == name.casefold()]
        if not selected:
            session.send("Ambiguous skill: " + ", ".join(ambiguous[:12]) if ambiguous
                         else f"{player.name} has not learned that skill.")
            return
    if not selected:
        session.send(f"{player.name} has no learned skills.")
        return
    previous = dict(player.skill_proficiencies)
    practiced_before = list(player.practiced_skills)
    for skill in selected:
        player.skill_proficiencies[_actual_key(player, skill)] = percentage
        skill_training.mark_practiced(player, skill)
    try:
        storage.save_player(player)
    except (OSError, ValueError) as error:
        player.skill_proficiencies = previous
        player.practiced_skills = practiced_before
        session.send(f"Could not save {player.name}: {error}")
        return
    session.send(f"&YSet {len(selected)} learned skill(s) for {player.name} to {percentage}%.&x")


def named_all_command(session, args):
    if len(args) != 1:
        session.send("Usage: setallskills <player>")
        return
    named_command(session, [args[0], "all", "100"])
