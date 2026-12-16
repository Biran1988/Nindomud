"""Non-damaging Genjutsu: disguises, apparent items, Chisei, and room sleep.

Illusory items are presentation state. They never enter real inventories or
ground items, so they cannot be equipped, sold, looted, or duplicated.
"""

import jutsu_colors
import random
import time
import math

import combat
import data_jutsu
import jutsu_balance
import derived_stats
import status_effects

UTILITY_TYPES = {"disguise", "item_illusion", "item_decoy", "chisei", "room_sleep"}
CHISEI_UPKEEP_CHAKRA = 1
CHISEI_UPKEEP_SECONDS = 5.0


JUBAKU_UPKEEP = 2


def effect_duration(art, seconds, shared_delay=0):
    """Use the actual recast interval after applying ordinary combat duration caps."""
    if art.get("class_requirement") != "genjutsu":
        return seconds
    import jutsu_global_cooldown
    delay = max(art.get("cooldown", 0), shared_delay or jutsu_global_cooldown.DURATION_SECONDS)
    if art.get("effect") == "jubaku_bind":
        return math.ceil(10 * delay)
    return max(seconds, math.ceil(3 * delay))


def apply_attack(caster, victim, art, source, duration, shared_delay=0):
    effect = art["effect"]
    status_effects.apply_effect(victim.active_status_effects, effect, source=source,
        duration_override=effect_duration(art, duration, shared_delay),
        genjutsu=art.get("class_requirement") == "genjutsu")
    if effect == "jubaku_bind":
        # A runtime token prevents a reconnect or a same-name respawn inheriting upkeep.
        import uuid
        if not getattr(caster, "_jubaku_token", None):
            caster._jubaku_token = uuid.uuid4().hex
        victim.active_status_effects[effect].update(
            caster_token=caster._jubaku_token, room=victim.room_vnum,
            npc=hasattr(caster, "instance_id"))


def tick_bind(victim, sessions=None, recipient=None):
    state = victim.active_status_effects.get("jubaku_bind")
    if not state:
        return
    room = state.get("room")
    if state.get("npc"):
        candidates = combat.mobs_in_room(room)
    else:
        if sessions is None:
            from session import ACTIVE_SESSIONS
            sessions = ACTIVE_SESSIONS
        candidates = (s.player for s in sessions if s.player and
                      getattr(getattr(s, "state", None), "name", "PLAYING") == "PLAYING")
    caster = next((c for c in candidates if state.get("caster_token")
                   and getattr(c, "_jubaku_token", None) == state["caster_token"]), None)
    if (caster and caster.health > 0 and victim.health > 0
            and caster.room_vnum == victim.room_vnum == room and caster.chakra >= JUBAKU_UPKEEP):
        caster.chakra -= JUBAKU_UPKEEP
        return
    victim.active_status_effects.pop("jubaku_bind", None)
    if recipient:
        recipient.send("Jubaku Satsu fades and releases you.")


def clear_chisei(player):
    """Withdraw the tracked bonus exactly once, preserving other capacity bonuses."""
    import upkeep_reports
    upkeep_reports.stop_maintaining(player, "Chisei")
    player.active_status_effects.pop("chisei", None)
    bonus = player.chisei_chakra_bonus
    if bonus:
        player.maximum_chakra = max(1, player.maximum_chakra - bonus)
        player.chakra = max(0, min(player.maximum_chakra, player.chakra - bonus))
    player.chisei_chakra_bonus = 0
    player.chisei_next_upkeep_at = 0.0


def stop_chisei(session):
    pending = getattr(session, "pending_cast", None)
    if pending and pending.jutsu_key == "chisei":
        session.pending_cast = None
    clear_chisei(session.player)
    session.send("Chisei is OFF; your temporary Chakra and focus fade.")


def tick_chisei(session):
    player = session.player
    if "chisei" not in player.active_status_effects:
        if player.chisei_chakra_bonus:
            clear_chisei(player)
        return
    now = time.time()
    if not player.chisei_next_upkeep_at:
        player.chisei_next_upkeep_at = now + CHISEI_UPKEEP_SECONDS
    if now < player.chisei_next_upkeep_at:
        return
    if player.health <= 0 or player.chakra < CHISEI_UPKEEP_CHAKRA:
        stop_chisei(session)
        return
    player.chakra -= CHISEI_UPKEEP_CHAKRA
    player.chisei_next_upkeep_at = now + CHISEI_UPKEEP_SECONDS


def apparent_name(player):
    return getattr(player, "genjutsu_disguise", "") if getattr(player, "genjutsu_disguise_pulses", 0) > 0 else player.name


def displayed_items(player):
    """Only item names change; callers keep the underlying real item."""
    illusions = getattr(player, "genjutsu_item_illusions", {})
    return [illusions.get(item, {}).get("alias", item) for item in player.inventory]


def decoys_in_room(room_vnum):
    from session import ACTIVE_SESSIONS
    for s in ACTIVE_SESSIONS:
        if s.player:
            for decoy in s.player.genjutsu_decoys:
                if decoy.get("room_vnum") == room_vnum and decoy.get("pulses", 0) > 0:
                    yield decoy


def _target_in_room(session, query):
    from session import ACTIVE_SESSIONS
    import commands
    player = session.player
    for other in ACTIVE_SESSIONS:
        if (other is not session and other.player and
                getattr(getattr(other, "state", None), "name", "PLAYING") == "PLAYING" and
                other.player.room_vnum == player.room_vnum and
                query in other.player.name.lower() and
                not commands._player_hidden_from(player, other.player)):
            return other.player
    mob = combat.find_mob(player.room_vnum, query)
    if mob and not commands._is_invisible_mob(mob):
        return mob
    return None


def _item_argument(player, words):
    import commands
    query = " ".join(words)
    return commands.find_indexed_item(query, player.inventory) if query else None


def begin_cast(session, key, words):
    player = session.player
    jutsu = data_jutsu.JUTSU[key]
    kind = jutsu["jutsu_type"]
    if kind == "chisei":
        if words and (len(words) != 1 or words[0].lower() not in {"on", "off"}):
            session.send("Usage: perform chisei [on|off]")
            return
        mode = words[0].lower() if words else "toggle"
        active = "chisei" in player.active_status_effects
        if mode == "off" or (mode == "toggle" and active):
            stop_chisei(session)
            return
        if active:
            session.send("Chisei is already ON.")
            return
    if kind == "disguise" and not words and player.genjutsu_disguise:
        player.genjutsu_disguise = ""
        player.genjutsu_disguise_pulses = 0
        jutsu_colors.send(session, "You release your Henge and return to your own appearance.")
        return
    if not combat._can_use_jutsu(player, jutsu, key):
        jutsu_colors.send(session, "You haven't learned that Genjutsu.")
        return
    if combat._is_action_blocked(player) or status_effects.has_effect(player.active_status_effects, "silenced"):
        jutsu_colors.send(session, "You cannot form that Genjutsu right now.")
        return
    if session.pending_cast is not None:
        jutsu_colors.send(session, "You're already forming hand signs for another jutsu!")
        return
    if time.time() < player.cooldowns.get(key, 0):
        return
    cost = jutsu_balance.cast_cost(player, jutsu, "chakra")
    if player.chakra < cost:
        jutsu_colors.send(session, "You don't have enough chakra.")
        return

    payload = {"kind": kind, "room_vnum": player.room_vnum}
    if kind == "disguise":
        target = _target_in_room(session, " ".join(words).lower()) if words else None
        if target is None:
            jutsu_colors.send(session, f"Use: perform {key} <person in room>. Use it without a target to end your disguise.")
            return
        payload["target"] = target
    elif kind == "item_illusion":
        if "as" not in [word.lower() for word in words]:
            jutsu_colors.send(session, "Use: perform kokohi arazu <carried item> as <apparent name>.")
            return
        split = [word.lower() for word in words].index("as")
        item = _item_argument(player, words[:split])
        alias = " ".join(words[split + 1:]).strip()
        if not item or not alias or len(alias) > 40 or not alias.replace(" ", "").isalnum():
            jutsu_colors.send(session, "Choose a carried item and a name of up to 40 letters or numbers.")
            return
        payload.update(item=item, alias=alias)
    elif kind == "item_decoy":
        item = _item_argument(player, words)
        if not item:
            jutsu_colors.send(session, "Use: perform niju kokohi arazu <carried item>.")
            return
        payload["item"] = item
    elif kind == "chisei":
        if status_effects.has_effect(player.active_status_effects, "chisei"):
            jutsu_colors.send(session, "Chisei is already active.")
            return
    elif kind == "room_sleep":
        import world
        room = world.WORLD.get(player.room_vnum)
        hostile_mobs = [m for m in combat.mobs_in_room(player.room_vnum)
                        if m.health > 0 and not (combat.is_shadow_clone(m) or combat.is_shopkeeper(m)
                        or combat.is_teacher(m) or combat.is_gambler(m) or combat.is_immortal_mob(m))]
        from session import ACTIVE_SESSIONS
        hostile_players = [s for s in ACTIVE_SESSIONS if s is not session and s.player
                           and getattr(getattr(s, "state", None), "name", "PLAYING") == "PLAYING"
                           and s.player.room_vnum == player.room_vnum and s.player.health > 0]
        if not hostile_mobs and (not hostile_players or (room and room.safe)):
            jutsu_colors.send(session, "There are no eligible targets here.")
            return

    import commands
    if commands.has_silent_genjutsu(player):
        resolve_cast(session, key, payload)
    else:
        combat.begin_pending_cast(session, key, payload, is_pvp=False, start_combat_on_resolve=False)


def resolve_cast(session, key, payload, *, quiet=False):
    player = session.player
    jutsu = data_jutsu.JUTSU[key]
    kind = payload["kind"]
    if player.room_vnum != payload["room_vnum"]:
        jutsu_colors.send(session, "Your illusion fades before it takes hold; you left the room.")
        return
    if kind == "disguise":
        target = payload["target"]
        import general_skills
        if (target is player or target.room_vnum != player.room_vnum
                or getattr(target, "health", 1) <= 0 or general_skills.concealed_from(player, target)):
            jutsu_colors.send(session, "That person is no longer here.")
            return
    if kind in ("item_illusion", "item_decoy") and payload["item"] not in player.inventory:
        jutsu_colors.send(session, "You are no longer carrying that item.")
        return
    if kind == "chisei" and status_effects.has_effect(player.active_status_effects, "chisei"):
        jutsu_colors.send(session, "Chisei is already active.")
        return
    cost = jutsu_balance.cast_cost(player, jutsu, "chakra")
    if player.chakra < cost or not combat._can_use_jutsu(player, jutsu, key):
        jutsu_colors.send(session, "You can no longer complete that Genjutsu.")
        return
    import signature_moves
    # A mastered Silent Genjutsu signature improves the efficiency of
    # the instant-cast passive without altering its hand-sign or cast gate.
    if signature_moves.mastered(player, "Silent Genjutsu"):
        cost = max(1, math.ceil(cost / signature_moves.SIGNATURE_BONUS))
    player.chakra -= cost
    player.cooldowns[key] = time.time() + jutsu["cooldown"]

    if kind == "disguise":
        player.genjutsu_disguise = payload["target"].name
        duration = signature_moves.duration(player, jutsu, jutsu_balance.boosted_duration(player, jutsu, jutsu["duration"]))
        player.genjutsu_disguise_pulses = duration
        jutsu_colors.send(session, f"You assume the appearance of {player.genjutsu_disguise} for {duration} pulses.")
    elif kind == "item_illusion":
        player.genjutsu_item_illusions[payload["item"]] = {"alias": payload["alias"], "pulses": signature_moves.duration(player, jutsu, jutsu_balance.boosted_duration(player, jutsu, jutsu["duration"]))}
        jutsu_colors.send(session, f"{payload['item']} now appears as {payload['alias']}; its real properties are unchanged.")
    elif kind == "item_decoy":
        player.genjutsu_decoys.append({"name": payload["item"], "room_vnum": player.room_vnum,
                                       "pulses": signature_moves.duration(player, jutsu, jutsu_balance.boosted_duration(player, jutsu, jutsu["duration"]))})
        jutsu_colors.send(session, f"A false {payload['item']} appears on the ground. It cannot be taken or used.")
    elif kind == "chisei":
        bonus = signature_moves.amount(player, jutsu, max(20, 10 + player.intelligence // 2))
        player.chisei_chakra_bonus = bonus
        player.maximum_chakra += bonus
        player.chakra += bonus
        status_effects.apply_effect(player.active_status_effects, "chisei", source=key)
        player.chisei_next_upkeep_at = time.time() + CHISEI_UPKEEP_SECONDS
        import upkeep_reports
        upkeep_reports.stop_maintaining(player, "Chisei")
        upkeep_reports.maintain_skill(player, "Chisei", session=session)
        if not quiet:
            jutsu_colors.send(session, f"Chisei is ON: sharpened Genjutsu and {bonus} temporary maximum Chakra. Upkeep: 1 Chakra every 5 seconds; toggle off to release it.")
    elif kind == "room_sleep":
        import world
        from session import ACTIVE_SESSIONS
        room = world.WORLD.get(player.room_vnum)
        affected = 0
        for mob in list(combat.mobs_in_room(player.room_vnum)):
            if mob.health <= 0 or any((combat.is_shadow_clone(mob), combat.is_shopkeeper(mob),
                combat.is_teacher(mob), combat.is_gambler(mob), combat.is_immortal_mob(mob))):
                continue
            chance = max(25, min(85, 70 + (player.level - mob.level) * 2))
            if random.randint(1, 100) <= jutsu_balance.effect_chance(player, jutsu, chance):
                status_effects.apply_effect(mob.active_status_effects, "asleep", source=key,
                                            duration_override=effect_duration(jutsu, signature_moves.duration(player, jutsu, jutsu_balance.boosted_duration(player, jutsu, status_effects.genjutsu_duration("asleep"), effect="asleep"))), genjutsu=True)
                affected += 1
        if not (room and room.safe):
            import data_kekkei_genkai
            for other in ACTIVE_SESSIONS:
                if (other is session or not other.player
                        or getattr(getattr(other, "state", None), "name", "PLAYING") != "PLAYING"
                        or other.player.room_vnum != player.room_vnum
                        or other.player.health <= 0):
                    continue
                import pvp_organizations
                if not pvp_organizations.allowed_sessions(session, other):
                    continue
                chance = max(25, min(85, 70 + (player.level - other.player.level) * 2))
                if random.randint(1, 100) <= jutsu_balance.effect_chance(player, jutsu, chance):
                    if status_effects.willpower_resists(other.player):
                        other.send("&CYour Willpower repels Nehan Shōja before sleep takes hold!&x")
                        continue
                    duration = status_effects.genjutsu_duration("asleep")
                    if data_kekkei_genkai.sharingan_genjutsu_resistant(other.player):
                        duration = data_kekkei_genkai.reduced_genjutsu_duration(duration)
                    import general_skills
                    duration = general_skills.focused_duration(other.player, duration)
                    duration = signature_moves.duration(player, jutsu, jutsu_balance.boosted_duration(player, jutsu, duration, is_pvp=True, effect="asleep"))
                    status_effects.apply_effect(other.player.active_status_effects, "asleep",
                                                source=key, duration_override=effect_duration(jutsu, duration), genjutsu=True)
                    other.send("Illusory feathers drift down; you fall asleep and cannot act!")
                    affected += 1
        jutsu_colors.send(session, f"Nehan Shōja sends {affected} target(s) to sleep; others resist the illusion.")
    combat.grow_skill_from_usage(player, jutsu["display_name"])


def tick_player(session):
    player = session.player
    tick_chisei(session)
    if player.genjutsu_disguise_pulses > 0:
        player.genjutsu_disguise_pulses -= 1
        if player.genjutsu_disguise_pulses == 0:
            player.genjutsu_disguise = ""
            session.send("Your Henge wears off.")
    for item, state in list(player.genjutsu_item_illusions.items()):
        state["pulses"] -= 1
        if state["pulses"] <= 0 or item not in player.inventory:
            del player.genjutsu_item_illusions[item]
    for decoy in list(player.genjutsu_decoys):
        decoy["pulses"] -= 1
        if decoy["pulses"] <= 0:
            player.genjutsu_decoys.remove(decoy)
