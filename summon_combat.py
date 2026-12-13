"""Attackable living summons: PvP authorization, NPC damage and reward-free death."""
import random
import time

SUMMON_COOLDOWN_SECONDS = 60.0

def remaining(player, now=None):
    return max(0.0, float(getattr(player,"summon_ready_at",0.0)) - (time.time() if now is None else now))

def delay_replacement(player, now=None):
    ready = (time.time() if now is None else now) + SUMMON_COOLDOWN_SECONDS
    player.summon_ready_at = max(float(getattr(player,"summon_ready_at",0.0)),ready)

def owner_session(mob):
    from session import ACTIVE_SESSIONS
    name = str(getattr(mob,"summon_owner","") or "").casefold()
    if not name:
        return None
    return next((s for s in ACTIVE_SESSIONS if getattr(s,"player",None)
                 and s.player.name.casefold()==name),None)

def can_attack(session,mob,*,notify=False):
    if getattr(mob, "jounin_captive", False):
        if notify:
            session.send("The rescued shinobi is under your protection.")
        return False
    owner = getattr(mob, "special_exam_owner", None)
    if owner and owner != session.player.name:
        if notify:
            session.send("That examiner belongs to another candidate.")
        return False
    escort_owner = getattr(mob, "escort_owner", None)
    if escort_owner and session.player.name.casefold() != escort_owner:
        if notify:
            session.send("That NPC belongs to another ninja\'s escort mission.")
        return False
    if not getattr(mob,"summon_owner",None):
        return True
    import world, pvp_organizations
    player = session.player
    owner = owner_session(mob)
    room = world.WORLD.get(mob.room_vnum)
    group = getattr(session,"group",None)
    allowed = (owner is not None and owner is not session
               and getattr(getattr(owner,"state",None),"name","PLAYING")=="PLAYING"
               and owner.player.health>0
               and player.name.casefold()!=mob.summon_owner.casefold()
               and not (group is not None and owner in group.members)
               and (room is None or not room.safe)
               and pvp_organizations.allowed_sessions(session,owner))
    if not allowed and notify:
        session.send("That summon is friendly or protected by PvP rules.")
    return bool(allowed)

def defeat(mob, attacker_session=None):
    """No NPC kill credit, XP, bounty, corpse, loot, or respawn."""
    import combat, data_summons
    from session import ACTIVE_SESSIONS
    if mob not in combat.mobs_in_room(mob.room_vnum):
        return False
    owner=owner_session(mob)
    tier=data_summons.tier_by_key(mob.summon_tier_key) or {}
    if owner:
        owner.send(f"&RYour summon {mob.name} is defeated and returns to its summoning realm!&x")
        delay_replacement(owner.player)
        combat.reset_summon_round_state(owner.player)
        if tier.get("mechanic")=="flee_lock":
            rival=getattr(owner,"pvp_target",None)
            if rival and getattr(rival,"player",None):
                rival.player.summon_flee_locked=False
    if attacker_session is not None and attacker_session is not owner:
        attacker_session.send(f"&YYou defeat {mob.name}; the summon returns to its realm.&x")
    for s in ACTIVE_SESSIONS:
        combat.disengage_mob(s,mob)
        if getattr(getattr(s,"pending_cast",None),"target",None) is mob:
            s.pending_cast=None
    if attacker_session is not None:
        combat.disengage_mob(attacker_session,mob)
    mob.health=0
    mob.respawns=False
    combat.remove_mob(mob)
    return True

def npc_attack(mob,summon,owner):
    import combat, derived_stats, status_effects, commands, weather
    if (mob is summon or mob.health<=0 or summon.health<=0
            or mob.room_vnum!=summon.room_vnum or combat.is_training_dummy(mob)
            or combat._is_action_blocked(mob)):
        return False
    chance=derived_stats.to_hit_chance(
        derived_stats.hit_roll(mob)+commands.equipped_weapon_hitroll_bonus(mob),
        derived_stats.armor_class(summon)-commands.equipped_armor_class_bonus(summon))
    chance=max(derived_stats.TO_HIT_MIN_PCT,min(derived_stats.TO_HIT_MAX_PCT,
        chance+weather.combat_accuracy_modifier()-combat._accuracy_penalty_from_effects(mob)))
    for _ in range(max(1,int(mob.attacks))):
        if summon.health<=0:
            break
        if random.randint(1,100)>chance:
            owner.send(f"{mob.name} attacks your summon {summon.name} but misses.")
            continue
        damage=max(0,status_effects.reduce_incoming_damage(
            summon.active_status_effects,combat._mob_attack_damage(mob)))
        summon.health-=damage
        owner.send(f"&R{mob.name} strikes your summon {summon.name} for {damage} damage "
                   f"({max(0,summon.health)}/{summon.max_health} HP)!&x")
        if summon.health<=0:
            defeat(summon)
            break
    return True

def redirect_retaliation(session,mob):
    """A 30% chance to spend the existing NPC turn on a nearby summon."""
    import combat, world
    if getattr(mob,"summon_owner",None):
        return False
    summon=combat.active_summon(session.player)
    room=world.WORLD.get(mob.room_vnum)
    if (not summon or getattr(summon,"is_toad_stomach_barrier",False)
            or summon.health<=0 or summon.room_vnum!=mob.room_vnum
            or (room and room.safe)):
        return False
    return random.randint(1,100)<=30 and npc_attack(mob,summon,session)

def area_target(session,mob):
    """Eligibility shared by auto-target and splash; never strike allies."""
    import combat
    player=session.player
    if (mob.health<=0 or mob.room_vnum!=player.room_vnum
            or combat.is_shadow_clone(mob)
            or combat.is_shopkeeper(mob) or combat.is_gambler(mob)
            or combat.is_teacher(mob) or combat.is_immortal_mob(mob)):
        return False
    exam_owner=getattr(mob,"chunin_exam_owner","")
    if exam_owner and (not getattr(player,"in_chunin_exam",False) or exam_owner!=player.name):
        return False
    return can_attack(session,mob)
