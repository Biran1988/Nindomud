"""Costly self-healing using the existing Chakra Charge channel slot."""
import time

KEYS = {"ninjutsu": "mystical palm technique", "genjutsu": "restorative meditation"}
RATE = 2
STEPS = 5
STEP_SECONDS = 4

def active(session):
    return (getattr(session,"chakra_charge",None) or {}).get("kind") == "healing"

def finish(session, interrupted=False):
    if not active(session):
        return
    state = session.chakra_charge
    session.chakra_charge = None
    if state["gained"]:
        import combat
        combat.grow_skill_from_usage(session.player,state["skill"])
    outcome = "interrupted" if interrupted else "complete"
    session.send(f"&GHealing {outcome}: {state['spent']} Chakra spent, {state['gained']} HP restored.&x")

def blocked(player, art):
    import combat, whirlpool_fuinjutsu, status_effects
    return (player.health <= 0 or getattr(player,"position","standing") == "sleeping"
            or combat._is_action_blocked(player) or getattr(player,"downed_by",None)
            or getattr(player,"reaper_seal_id",None) or getattr(player,"tsukuyomi_frozen",False)
            or status_effects.has_effect(player.active_status_effects,"silenced")
            or whirlpool_fuinjutsu.blocked_jutsu(player,art)
            or whirlpool_fuinjutsu.blocks_chakra_regen(player))

def fighting(session):
    return (getattr(session,"combat_target",None) is not None
            or getattr(session,"pvp_target",None) is not None)

def start(session,key,args):
    import combat,data_jutsu,skill_training
    player = session.player
    if len(args)==1 and args[0].lower()=="stop":
        if active(session):
            finish(session,True)
        else:
            session.send("You are not channeling healing.")
        return
    if "personal_sealed" in player.active_status_effects:
        session.send("Your custom jutsu drawback prevents healing jutsu.")
        return
    if fighting(session):
        session.send("You cannot channel healing during combat.")
        return
    if key != KEYS.get(player.primary_class) and not combat._staff_testing_mangekyo(player):
        session.send("Only your own Ninjutsu or Genjutsu healing art can be used.")
        return
    art = data_jutsu.JUTSU[key]
    if not combat._can_use_jutsu(player,art,key):
        session.send(f"Learn and practice {art['display_name']} at level 35 before using it.")
        return
    if args and (len(args)!=1 or not args[0].isascii() or not args[0].isdigit() or len(args[0])>12 or int(args[0])<1):
        session.send("Syntax: heal [Chakra amount] | heal stop")
        return
    if session.is_busy() or getattr(session,"pending_cast",None) is not None:
        session.send("You're already busy. Finish or stop your current channel first.")
        return
    if blocked(player,art):
        session.send("You cannot focus enough chakra to heal.")
        return
    missing = max(0,player.maximum_health-player.health)
    if not missing:
        session.send("Your Health is already full.")
        return
    budget = int(args[0]) if args else player.chakra
    if budget>player.chakra:
        session.send(f"You only have {player.chakra} Chakra.")
        return
    total = min(missing,budget//RATE)
    if total<=0:
        session.send(f"You need at least {RATE} Chakra to restore 1 HP.")
        return
    session.chakra_charge = {"kind":"healing","key":key,"skill":art["display_name"],
        "total":total,"steps":0,"scheduled":0,"spent":0,"gained":0,
        "room":player.room_vnum,"last_health":player.health,"next_at":time.time()+STEP_SECONDS}
    session.send(f"&CYou begin {art['display_name']}: up to {total} HP for {total*RATE} Chakra over 20 seconds.&x")

def tick(session,now=None):
    if not active(session):
        return
    import data_jutsu
    player=session.player
    state=session.chakra_charge
    if (fighting(session) or player.room_vnum!=state["room"] or player.health<state["last_health"]
            or blocked(player,data_jutsu.JUTSU[state["key"]])):
        finish(session,True)
        return
    if now is None:
        now=time.time()
    if player.health>=player.maximum_health or player.chakra<RATE:
        finish(session)
        return
    while state["steps"]<STEPS and now>=state["next_at"]:
        state["steps"]+=1
        state["next_at"]+=STEP_SECONDS
        due=state["total"]*state["steps"]//STEPS-state["scheduled"]
        state["scheduled"]+=due
        gain=min(due,player.chakra//RATE,max(0,player.maximum_health-player.health))
        player.chakra-=gain*RATE
        player.health+=gain
        state["spent"]+=gain*RATE
        state["gained"]+=gain
        state["last_health"]=player.health
        if gain:
            session.send(f"&GHealing pulse: +{gain} HP, -{gain*RATE} Chakra.&x")
        if state["steps"]==STEPS or player.chakra<RATE or player.health>=player.maximum_health:
            finish(session)
            return

def command(session,args):
    if args and len(args)==1 and args[0].lower()=="stop":
        if active(session):
            finish(session,True)
        else:
            session.send("You are not channeling healing.")
        return
    key=KEYS.get(session.player.primary_class)
    if not key:
        import combat
        if combat._staff_testing_mangekyo(session.player):
            key = KEYS["ninjutsu"]
    if not key:
        session.send("Healing jutsu are exclusive to Ninjutsu and Genjutsu.")
        return
    import commands
    commands.cmd_use_jutsu(session,key,args)
