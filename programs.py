"""
Declarative, safe trigger/program system for mobs, items, and rooms.

Deliberately NOT arbitrary code execution. A "program" is a small dict
-- {"trigger": str, "action": str, "args": str} (plus "keyword" for
speech programs only) -- built entirely from fixed, validated sets
(see MOB_TRIGGERS/ITEM_TRIGGERS/ROOM_TRIGGERS and ACTIONS below).
Builders configure WHEN something fires and WHICH of a handful of safe
actions runs; the actual execution logic is written and controlled
here, in Python, not supplied by the builder as code.

This matters because STAFF_CAN_BUILD (olc.py) includes builder and area
leader, not just administrator/implementor -- handing that group raw
exec() would be a real privilege-escalation risk (reading other
players' data, crashing the server, etc.), even on a single-admin MUD.
A fixed action set has no such risk: every action is a few lines of
plain game logic, reviewed once here, that any valid `args` can only
parameterize, never redirect.

Trigger types differ by what they're attached to:
  - Mob:  greet (a player enters the mob's room), death (the mob is
          defeated), random (a per-pulse chance while a player shares
          its room), speech (a player 'say's a matching keyword while
          sharing its room -- see SPEECH_KEYWORD below; the only
          trigger that carries an extra "keyword" field, letting a
          single mob hold a small keyword-driven conversation for
          quest-style interactions)
  - Item: wear (worn/wielded), get (added to inventory via buy)
  - Room: enter (a player enters the room), random (per-pulse chance
          while a player is present)

Not yet covered (a reasonable follow-up, not built now): item drop
trigger, and firing 'get' from looting a corpse (currently only firing
from a shop purchase).

Actions (identical fixed set across all three trigger sources):
  - say <text>                  - speaks the text
  - emote <text>                - shows the text as an emote
  - give <vnum>                 - gives the player the object prototype at <vnum>
  - heal <n>                    - heals the player n HP (capped at their max)
  - teleport <vnum>              - moves the player to room <vnum>
  - drop_chance <pct> <vnum>     - pct% chance (checked once, at fire time)
                                   to give the player the object at <vnum>;
                                   most naturally used on a mob's 'death'
                                   trigger for random loot, but valid anywhere
  - give_mission_points <n>      - grants n mission points, counted toward
                                   both the spendable balance AND the
                                   lifetime-earned leaderboard total,
                                   same as a real mission reward would
  - give_ryo <n>                 - grants n ryo

A 'speech' program's reward for a quest turn-in is often more than one
thing (a line of dialogue, an item, some ryo/mission points) -- so
fire_speech_programs fires EVERY program sharing the matched keyword,
not just the first one found, letting a builder stack several programs
under the same keyword (e.g. three programs all keyword='turn in
quest': one 'say', one 'give', one 'give_ryo') to build a complete
reward. Only the first DIFFERENT keyword found in a given utterance is
used, though -- a sentence that happens to contain two configured
keywords only triggers the one found first, not both.
"""

import random

MOB_TRIGGERS = {"greet", "death", "random", "speech", "move", "fight", "give", "bribe", "entry"}
ITEM_TRIGGERS = {"wear", "get"}
ROOM_TRIGGERS = {"enter", "random"}

ACTIONS = {
    "say", "emote", "echo", "give", "heal", "teleport", "drop_chance", "exam_scroll_drop", "give_mission_points", "give_ryo", "set_rank",
    "take", "give_xp", "learn_skill", "require_item", "remember_keyword", "min_level", "max_level",
    "wear_message", "iruka_graduation_check", "min_rank", "min_reputation",
}

RANDOM_TRIGGER_CHANCE_PCT = 15  # per pulse, for any 'random' program


def _canonical_gate_rank(rank: str) -> str:
    """Map one-token builder-friendly rank names to saved internal IDs."""
    return {
        "chuunin": "chunin",
        "jounin": "jonin",
        "special_jounin": "special jonin",
        "special_jonin": "special jonin",
    }.get(rank.strip().lower(), rank.strip().lower())



def _parse_reputation_gate(args: str):
    """Return normalized direction, village key, threshold and optional speech."""
    import world
    import data_villages
    tokens = args.strip().split(None, 3)
    if len(tokens) < 3:
        return None
    direction = world.normalize_direction(tokens[0])
    village = tokens[1].lower()
    if not direction or (village != "home" and village not in data_villages.VILLAGES):
        return None
    if not tokens[2].isascii() or not tokens[2].isdigit():
        return None
    try:
        minimum = int(tokens[2])
    except ValueError:
        return None
    return direction, village, minimum, tokens[3].strip() if len(tokens) == 4 else ""


def validate_program(trigger: str, action: str, args: str, valid_triggers: set, keyword: str = None):
    """Returns a list of human-readable error strings; empty if valid.
    `keyword` is required (and only meaningful) for the 'speech' trigger."""
    errors = []
    if trigger not in valid_triggers:
        errors.append(f"'{trigger}' isn't a valid trigger here. Valid: {', '.join(sorted(valid_triggers))}")
    if trigger == "speech" and not (keyword or "").strip():
        errors.append("A 'speech' program needs a keyword to listen for.")
    if action not in ACTIONS:
        errors.append(f"'{action}' isn't a valid action. Valid: {', '.join(sorted(ACTIONS))}")
        return errors  # can't validate args against an unknown action
    if action == "give" and not args.strip().isdigit():
        errors.append("'give' needs an object vnum (a number) as its argument.")
    if action == "teleport" and not args.strip().isdigit():
        errors.append("'teleport' needs a room vnum (a number) as its argument.")
    if action == "heal" and not args.strip().lstrip("-").isdigit():
        errors.append("'heal' needs a number as its argument.")
    if action in ("say", "emote", "echo") and not args.strip():
        errors.append(f"'{action}' needs some text as its argument.")
    if action == "exam_scroll_drop" and (trigger != "death" or args.strip() not in ("5", "10")):
        errors.append("Exam scroll drops require a death trigger and a 5 or 10 percent chance.")
    if action == "drop_chance":
        parts = args.split(None, 1)
        if len(parts) != 2 or not parts[0].isdigit() or not (1 <= int(parts[0]) <= 100) or not parts[1].isdigit():
            errors.append("'drop_chance' needs '<percent 1-100> <object vnum>' as its argument.")
    if action == "give_mission_points" and not args.strip().isdigit():
        errors.append("'give_mission_points' needs a positive number as its argument.")
    if action == "give_ryo" and not args.strip().isdigit():
        errors.append("'give_ryo' needs a positive number as its argument.")
    if action == "min_rank":
        # Format: move min_rank <exit> <required-rank> [guard speech].
        # The persisted canonical ranks keep old Jonin/Chunin spellings;
        # player-facing Jounin/Chuunin aliases are accepted here.
        import world
        import kage
        tokens = args.strip().split(None, 2)
        if (len(tokens) < 2 or not world.normalize_direction(tokens[0])
                or _canonical_gate_rank(tokens[1]) not in kage.RANK_ORDER):
            errors.append("'min_rank' needs '<direction> <rank> [message]', "
                          "e.g. 'south genin Pass the Genin Exam first.'")
        if trigger != "move":
            errors.append("'min_rank' must use a mob 'move' trigger.")
    if action == "min_reputation":
        if _parse_reputation_gate(args) is None:
            errors.append("'min_reputation' needs '<direction> <village key or home> <nonnegative reputation> [message]', "
                          "e.g. 'north leaf 250 Earn our trust first.'")
        if trigger != "move" or valid_triggers != MOB_TRIGGERS:
            errors.append("'min_reputation' must use a mob 'move' trigger.")
    if action == "set_rank":
        import kage
        rank_arg = args.strip().lower()
        if rank_arg == "kage":
            errors.append("'set_rank' can't grant the Kage rank -- appointing a Kage stays exclusive to the real staff command, which enforces one Kage per village.")
        elif rank_arg not in kage.RANK_ORDER:
            errors.append(f"'set_rank' needs a real rank as its argument. Valid: {', '.join(kage.RANK_ORDER)}")
    return errors


def run_action(session, action: str, args: str, speaker_name: str = "Something", mob_template: dict = None, keyword: str = None, mob=None) -> bool:
    """Executes exactly one program action against the triggering
    player's session. speaker_name flavors say/emote/give/teleport
    messages (e.g. the mob's name, an item's name, or a room's name).
    Returns True if the CALLER should keep processing any further
    real actions in this same program, False to genuinely halt there
    -- only require_item (per direct confirmation, a genuinely new
    conditional gate) can ever return False; every other real action
    always returns True."""
    import random

    import inventory
    import olc
    import world

    player = session.player
    args = args.strip()
    # Per direct confirmation (Section 151): a real, literal "*" in
    # any program's own args text is replaced with the triggering
    # player's own real name -- e.g. "say Hello * welcome in" says
    # "Hello Naruto welcome in" the moment Naruto walks in. Applied
    # universally here (not just in say/emote/wear_message) since a
    # literal "*" would never appear in a normal numeric/vnum
    # argument, so this is safe for every action.
    args = args.replace("*", player.name)

    if action == "say":
        session.send(f'{speaker_name} says, "{args}"')
    elif action == "emote":
        session.send(f"{speaker_name} {args}")
    elif action == "echo":
        # Backwards compatibility for saved single-action echo programs.
        session.send(args)
    elif action == "give":
        obj = olc.OBJECT_TEMPLATES.get(int(args))
        if obj:
            ok, reason = inventory.add_item(player.inventory, obj["short_desc"])
            if ok:
                session.send(f"{speaker_name} gives you {obj['short_desc']}.")
            else:
                session.send(inventory.full_message(reason, obj["short_desc"]))
    elif action == "heal":
        amount = int(args)
        player.health = min(player.maximum_health, player.health + amount)
        session.send(f"&G{speaker_name} restores you. (+{amount} HP)&x")
    elif action == "teleport":
        vnum = int(args)
        if vnum in world.WORLD.rooms:
            denial = __import__("village_diplomacy").entry_denial(session,vnum)
            if denial:
                session.send(denial)
                return False
            player.room_vnum = vnum
            session.send(f"{speaker_name} sends you elsewhere in a flash of light.")
    elif action == "exam_scroll_drop":
        import chunin_exam
        if (mob is not None and getattr(player, "in_chunin_exam", False)
                and mob.room_vnum in chunin_exam.rooms_for(player)
                and args.strip() in ("5", "10") and random.randint(1, 100) <= int(args)):
            item = random.choice(chunin_exam.SCROLLS)
            ok, reason = inventory.add_item(player.inventory, item)
            if ok:
                session.send(f"&Y{speaker_name} dropped {item}!&x")
            else:
                session.send(inventory.full_message(reason, item))
    elif action == "drop_chance":
        pct_text, vnum_text = args.split(None, 1)
        if random.randint(1, 100) <= int(pct_text):
            obj = olc.OBJECT_TEMPLATES.get(int(vnum_text))
            if obj:
                ok, reason = inventory.add_item(player.inventory, obj["short_desc"])
                if ok:
                    session.send(f"&Y{speaker_name} dropped {obj['short_desc']}!&x")
                else:
                    session.send(inventory.full_message(reason, obj["short_desc"]))
    elif action == "give_mission_points":
        amount = int(args)
        player.mission_points += amount
        player.mission_points_earned_total += amount
        session.send(f"&GYou receive {amount} mission point(s).&x")
    elif action == "give_ryo":
        amount = int(args)
        player.ryo += amount
        session.send(f"&Y{speaker_name} hands you {amount:,} ryo.&x")
    elif action == "set_rank":
        import data_headbands
        import kage
        new_rank = args.lower()
        if new_rank not in kage.RANK_ORDER:
            session.send("That rank cannot be assigned by a mob program.")
            return False
        if new_rank == "genin" and player.village_rank == "student":
            session.send("The Genin rank must be earned through your academy instructor's exam.")
            return False
        if new_rank == "jonin" and player.village_rank != "jonin":
            session.send("Jounin rank must be earned through the Grand Jounin Examination.")
            return False
        if player.village_rank == "chunin" and new_rank in ("special jonin", "jonin"):
            session.send("Special Jounin rank must be earned through the Kage examination.")
            return False
        player.village_rank = new_rank
        data_headbands.apply_rank_headband(player, "kage" if player.is_kage else new_rank)
        session.send(f"&Y{speaker_name} promotes you to {kage.rank_label(new_rank)}!&x")
        kage.announce_rank_up(player.name, new_rank)
        kage.award_genin_mission_points_if_applicable(session, player, new_rank)
    elif action == "take":
        # The reverse of 'give' -- a genuine cost, not just rewards.
        # args is a real vnum, resolved to its own real short_desc,
        # matched against the player's own real inventory the same
        # way 'give'/'drop_chance' already resolve items.
        obj = olc.OBJECT_TEMPLATES.get(int(args))
        if obj:
            for item in list(player.inventory):
                if item.lower() == obj["short_desc"].lower():
                    player.inventory.remove(item)
                    session.send(f"{speaker_name} takes {obj['short_desc']} from you.")
                    break
    elif action == "give_xp":
        # Mirrors give_mission_points/give_ryo, but for experience --
        # reuses the real, established leveling.grant_experience
        # function so a quest-reward XP grant genuinely handles a
        # level-up (stat gains, real messages) exactly like combat XP
        # already does, rather than a raw field write.
        import leveling
        amount = int(args)
        for line in leveling.grant_experience(player, amount):
            session.send(line)
    elif action == "learn_skill":
        # Grants a specific real skill directly (bypassing the normal
        # level/teacher requirement), matching the exact real,
        # established pattern already used for every other automatic
        # skill grant in leveling.py (learned_skills + a fresh 0%
        # skill_proficiencies entry).
        skill_name = args
        import leveling
        if skill_name not in player.learned_skills:
            player.learned_skills.append(skill_name)
            player.skill_proficiencies[skill_name] = leveling.initial_proficiency(player)
            import skill_training
            skill_training.grant_without_practice(player, skill_name)
            session.send(f"&Y{speaker_name} teaches you {skill_name}!&x")
    elif action == "require_item":
        # A genuinely NEW, conditional gate (per direct confirmation)
        # -- the first real action that can halt the REST of a
        # program's own actions rather than just doing something
        # itself. args is a real vnum; the check passes only if the
        # player's own real inventory contains a matching item.
        # Fail-SAFE (denies access) if the vnum itself is invalid --
        # caught by direct live testing, an earlier version silently
        # passed the gate for a nonexistent vnum instead of failing.
        obj = olc.OBJECT_TEMPLATES.get(int(args))
        if obj is None:
            return False
        has_item = any(item.lower() == obj["short_desc"].lower() for item in player.inventory)
        if not has_item:
            return False
    elif action == "remember_keyword":
        # Per direct confirmation: once this fires for a player, that
        # same player triggering the same keyword again on this same
        # mob is silently ignored forever (checked in
        # fire_speech_programs, BEFORE any of that keyword's own
        # programs run at all). Memory lives on the mob's own real
        # TEMPLATE (confirmed directly, shared by every spawned copy
        # of this same mob), so it persists through 'save world'
        # automatically -- mob templates are already real, plain,
        # persisted dicts.
        if mob_template is not None and keyword:
            remembered = mob_template.setdefault("remembered_keywords", {})
            names = remembered.setdefault(keyword, [])
            if player.name not in names:
                names.append(player.name)
    elif action in ("min_level", "max_level", "min_rank", "min_reputation"):
        # Genuinely a real no-op here (per direct confirmation,
        # Section 142) -- these are checked directly by cmd_move via
        # programs.check_level_gate, on the "move" trigger only,
        # never dispatched through this normal run_action path at
        # all. Explicit rather than silently falling through, so a
        # builder who mistakenly attaches one to a greet/random/
        # speech trigger sees nothing happen rather than a confusing
        # crash or silent wrong behavior.
        pass
    elif action == "wear_message":
        # Per direct request (Section 148): "an item program fro when
        # an item is worn/held/wielded it will display a string to
        # the player/room." Reuses the already-established, real
        # "wear" trigger (_fire_item_trigger in commands.py), which
        # already correctly fires for wear/wield/hold alike via the
        # shared _equip_item function -- no new trigger type needed
        # at all. Messages the wearer directly, then broadcasts the
        # same real line to everyone ELSE physically in the room.
        session.send(args)
        for other in session.active_sessions():
            if other is not session and other.player and other.player.room_vnum == player.room_vnum:
                other.send(args)
    elif action == "iruka_graduation_check":
        # Legacy saved mob programs remain parseable, but the ONLY
        # initiation trigger is the literal "say Start Genin exam".
        # This no-op also blocks scripts from granting Genin for free.
        import genin_exam
        if mob is not None and genin_exam.iruka_here(session) is mob:
            session.send(f'{mob.name} says, "Say Start Genin exam when you are ready."')
        return False
    return True


def fire_programs(session, programs: list, trigger: str, speaker_name: str = "Something", mob=None) -> None:
    """Runs every program in `programs` matching `trigger`, in order.
    Not used for 'speech' -- see fire_speech_programs, which also needs
    to match the spoken text against each program's keyword. A real
    require_item action returning False (per direct confirmation, a
    genuinely new conditional gate) halts the REST of this program's
    own actions entirely, not just that one action."""
    import smaug_progs
    for prog in list(programs):
        if prog.get("trigger") != trigger:
            continue
        if "script" in prog:
            if random.randint(1, 100) <= prog.get("chance", 100):
                smaug_progs.execute(prog["script"], session, speaker_name, mob)
        elif not run_action(session, prog.get("action", ""), prog.get("args", ""), speaker_name, mob=mob):
            break


def check_level_gate(session, mob_programs: list, direction: str, speaker_name: str = "Something") -> bool:
    """Checked directly by cmd_move (not the normal run_action/
    fire_programs dispatch) -- per direct confirmation (Section 142):
    "a mob standing at/near an exit checks the player's level...like
    a guard physically stopping them." A mob's own real min_level/
    max_level programs targeting the SAME direction the player is
    trying to leave in can block that specific move. min_level blocks
    if the player's level is BELOW the given number; max_level blocks
    if it's AT OR ABOVE it (both confirmed directly, e.g. "min_level
    north 20 blocks going north below level 20"). A real, optional
    custom message can follow the level number (Section 144, per
    direct request: "how would i even have th elevelgate have the mob
    say you arnt ready for this area yet") -- e.g. "min_level north
    20 You're not ready for this yet, kid." -- falling back to a
    generic default line when none is given. Returns True if the move
    is genuinely blocked (caller should refuse the move and stop
    there), False if it's clear to proceed. Staff are deliberately
    NEVER checked here at all -- cmd_move's own real is_staff
    exemption is checked before this function is ever called,
    matching the same real exemption pattern doors/locked exits/
    apartment ownership already use."""
    player = session.player
    for prog in mob_programs:
        if prog.get("trigger") != "move":
            continue
        action = prog.get("action")
        args = (prog.get("args") or "").strip()
        if action not in ("min_level", "max_level", "min_rank", "min_reputation"):
            continue
        if action == "min_reputation":
            gate = _parse_reputation_gate(args)
            if gate is None:
                continue
            gate_direction, village, minimum, custom_message = gate
            if gate_direction != direction:
                continue
            village = player.village if village == "home" else village
            actual = getattr(player, "village_reputation", {}).get(village, 0)
            if actual < minimum:
                import data_villages
                name = data_villages.VILLAGES.get(village, {}).get("village_name", village)
                message = custom_message or f"You need {minimum} reputation with {name} to enter. You have {actual}."
                session.send(f'{speaker_name} blocks your way. "{message}"')
                return True
            continue
        try:
            prog_direction, rest = args.split(None, 1)
        except ValueError:
            continue
        if prog_direction.lower() != direction:
            continue
        # Rank gates compare the earned rank, not player level: a
        # level-10 Academy Student still cannot leave until promotion.
        if action == "min_rank":
            import kage
            rank_parts = rest.split(None, 1)
            required = _canonical_gate_rank(rank_parts[0])
            actual = _canonical_gate_rank(getattr(player, "village_rank", "student"))
            if required not in kage.RANK_ORDER:
                continue
            actual_order = (kage.RANK_ORDER.index(actual) if actual in kage.RANK_ORDER
                            else -1)
            if actual_order < kage.RANK_ORDER.index(required):
                message = (rank_parts[1].strip() if len(rank_parts) > 1 else
                           "Earn your next ninja rank before leaving this way.")
                session.send(f'{speaker_name} blocks your way. "{message}"')
                return True
            continue
        # Level gates retain their existing behavior and custom messages.
        level_parts = rest.split(None, 1)
        try:
            required_level = int(level_parts[0])
        except ValueError:
            continue
        custom_message = level_parts[1].strip() if len(level_parts) > 1 else None
        if action == "min_level" and player.level < required_level:
            message = custom_message or "You're not ready for this yet."
            session.send(f'{speaker_name} blocks your way. "{message}"')
            return True
        if action == "max_level" and player.level >= required_level:
            message = custom_message or "This isn't for someone of your level."
            session.send(f'{speaker_name} blocks your way. "{message}"')
            return True
    return False


def fire_speech_programs(session, programs: list, spoken_text: str, speaker_name: str = "Something", mob_template: dict = None, mob=None) -> bool:
    """Checks every 'speech' program's keyword against `spoken_text`
    (case-insensitive substring match). Finds the FIRST DIFFERENT
    keyword that matches, then fires EVERY program sharing that exact
    keyword -- a quest reward is often more than one thing (a line of
    dialogue, an item, some ryo/mission points), so a builder stacks
    several programs under the same keyword rather than being limited
    to one action per keyword. Only one keyword's worth of programs
    fires per utterance, even if a sentence happens to contain more
    than one DIFFERENT configured keyword. Returns True if anything
    fired, so callers can tell whether the 'say' was actually heard.

    mob_template (per direct confirmation, the new remember_keyword
    action) is the mob's own real, live template dict -- passed
    through so a matched keyword can be checked against
    remembered_keywords (a real dict of keyword -> set of player
    names who've already triggered it) BEFORE running any of that
    keyword's own real programs at all. A remembered player gets
    genuinely nothing for that keyword, forever, matching the
    confirmed design exactly. Memory lives on the TEMPLATE itself
    (confirmed directly), so every spawned copy of this same mob
    shares the same real memory, and it persists through 'save
    world' automatically (mob templates are already real, plain,
    persisted dicts)."""
    spoken_lower = spoken_text.lower()
    matched_keyword = None
    for prog in programs:
        if prog.get("trigger") != "speech":
            continue
        keyword = (prog.get("keyword") or "").lower()
        if keyword and keyword in spoken_lower:
            matched_keyword = keyword
            break

    if not matched_keyword:
        return False

    if mob_template is not None:
        remembered = mob_template.get("remembered_keywords", {})
        if session.player.name in remembered.get(matched_keyword, []):
            return False

    import smaug_progs
    for prog in list(programs):
        if prog.get("trigger") == "speech" and (prog.get("keyword") or "").lower() == matched_keyword:
            if "script" in prog:
                if random.randint(1, 100) <= prog.get("chance", 100):
                    smaug_progs.execute(prog["script"], session, speaker_name, mob)
            elif not run_action(session, prog.get("action", ""), prog.get("args", ""), speaker_name, mob_template=mob_template, keyword=matched_keyword, mob=mob):
                break
    return True


def fire_mob_entry(mob) -> None:
    """Trigger entry programs when an NPC walks into a player's room.

    The mob's own movement timer and destination flags were checked by
    the caller; entry only runs approved scripts for nearby players.
    """
    import combat
    import session as session_module
    template = combat.MOB_TEMPLATES.get(mob.template_vnum)
    if not template or not any(p.get("trigger") == "entry"
                               for p in template.get("mob_programs", ())):
        return
    for s in list(session_module.ACTIVE_SESSIONS):
        if s.player and s.player.room_vnum == mob.room_vnum:
            fire_programs(s, template["mob_programs"], "entry",
                          speaker_name=mob.name[:1].upper() + mob.name[1:], mob=mob)


def process_random_triggers() -> None:
    """Called once per pulse (server.py's pulse loop). Rolls
    RANDOM_TRIGGER_CHANCE_PCT independently for every mob and room with
    a 'random' program, for every player session currently sharing that
    mob's/room's location -- so a busy room can fire its random program
    for more than one player on the same pulse, but each player rolls
    their own independent chance. (Area/room reset messages used to be
    rolled here too, but per direct follow-up request they're now a
    genuine fixed 15-minute timer instead -- see areas.
    perform_all_area_resets, called from server.py's own loop.)"""
    import random

    import combat
    import session as session_module
    import world

    for s in session_module.ACTIVE_SESSIONS:
        if not s.player:
            continue
        room = world.WORLD.get(s.player.room_vnum)
        if room and room.programs and random.randint(1, 100) <= RANDOM_TRIGGER_CHANCE_PCT:
            fire_programs(s, room.programs, "random", speaker_name=room.name)
        for mob in combat.mobs_in_room(s.player.room_vnum):
            t = combat.MOB_TEMPLATES.get(mob.template_vnum)
            if t and t.get("mob_programs") and random.randint(1, 100) <= RANDOM_TRIGGER_CHANCE_PCT:
                fire_programs(s, t["mob_programs"], "random", speaker_name=mob.name[:1].upper() + mob.name[1:], mob=mob)
