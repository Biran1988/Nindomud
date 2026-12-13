"""Grand Jounin examination. Only completed stages survive a normal break.

An active stage is persisted before entry so that reconnect/reboot cannot
be used as a checkpoint. Temporary rooms and enemies are never world data.
"""
import itertools
import math
import random
import time
import special_jounin_exam as common

MIN_LEVEL = 200
MIN_MISSIONS = 750
MASTERY_PERCENT = 100
QUESTION_COUNT = 30
QUESTION_SECONDS = 40
FAILURE_WAIT = 24 * 3600
STAGES = ("Shinobi Knowledge", "Trial of Intelligence", "Trial of Endurance",
          "Trial of Leadership", "Trial of Mastery")
LIMITS = (30*QUESTION_SECONDS, 30*60, 120*60, 90*60, 60*60)
ARENA_START = -9200000
_ids = itertools.count()
ENDURANCE = (
    ("Fist Master", 200, 15000, "taijutsu", "earth"),
    ("Weapons Master", 210, 18750, "bukijutsu", "wind"),
    ("Illusion Master", 220, 22500, "genjutsu", "water"),
    ("Elemental Master", 230, 26250, "ninjutsu", "fire"),
    ("Storm Veteran", 240, 30000, "ninjutsu", "lightning"),
    ("Grand Marshal", 250, 33750, "taijutsu", "earth"),
)
ESCORT = (
    ("Intelligence Guard", 220, 15000, "bukijutsu", "wind"),
    ("Extraction Hunter", 235, 22500, "genjutsu", "water"),
    ("Enemy Commander", 250, 30000, "ninjutsu", "fire"),
)
FINAL = ("Grand Jounin Examiner", 250, 45000, "ninjutsu", "fire")

def question_bank():
    # 40 lore questions plus 110 distinct tactical/chakra calculations.
    bank = [(row[0], tuple(row[1:])) for row in common.QUESTION_BANK]
    for i in range(22):
        a, b, c = 120+i*13, 15+i*2, 6+i%5
        bank.extend((
            (f"Your reserve is {a} chakra. A technique costs {b} chakra. How many full casts can you make without regeneration?", (str(a//b),)),
            (f"A scout reports {a} hostile shinobi; {b} retreat and {c} are captured. How many remain?", (str(a-b-c),)),
            (f"A barrier reduces exactly 25 percent of an incoming {4*a} damage strike. How much damage remains?", (str(3*a),)),
            (f"An extraction starts with {a} supply units. Each of {c} squads requires {b//2} units. How many units are left?", (str(a-(b//2)*c),)),
            (f"A seal requires {a} chakra from each of {c} specialists and another {b} to stabilize. What total chakra is required?", (str(a*c+b),)),
        ))
    return bank

# Avoid ambiguous/negative supply answers; the arithmetic remains fully defined.
def combat_names(player):
    import data_jutsu
    return {a["display_name"] for a in data_jutsu.JUTSU.values()
            if common.combat_art(a) and a["display_name"] in player.learned_skills}

def mastery(player):
    names = combat_names(player)
    return (sum(player.skill_proficiencies.get(n, 0) >= 100 for n in names), len(names))

def eligible(player):
    import signature_moves
    from mission_count import completed_count
    mastered, total = mastery(player)
    sig = signature_moves.selected_name(player)
    return (player.village_rank == "special jonin" and player.level >= MIN_LEVEL
            and completed_count(player) >= MIN_MISSIONS
            and sig in combat_names(player) and signature_moves.mastered(player, sig)
            and total > 0 and mastered == total)

def state_for(session):
    state = getattr(session, "grand_jounin_exam", None)
    return state if isinstance(state, dict) else None

def status(session):
    from mission_count import completed_count
    p = session.player
    done, total = mastery(p)
    remaining = max(0, math.ceil(getattr(p, "jounin_retry_at", 0) - time.time()))
    session.send(f"Grand Jounin Exam: level {p.level}/200; missions {completed_count(p)}/750; mastered combat arts {done}/{total}; signature {p.signature_move or 'none'} ({p.skill_proficiencies.get(p.signature_move,0)}/150%).")
    session.send(f"Stages completed: {p.jounin_stage}/5. Retry wait: {remaining//3600}h {(remaining%3600)//60}m.")
    if p.jounin_stage < 5:
        session.send(f"Next: {STAGES[p.jounin_stage]}. Visit your Kage and type EXAM to begin.")

def start(session):
    import combat, world, storage
    p = session.player
    if p.room_vnum != common.kage_room(p):
        session.send("Your own village Kage administers the Grand Jounin Examination.")
        return False
    if state_for(session):
        session.send("Finish your active stage first.")
        return False
    if not eligible(p):
        status(session)
        session.send("All learned combat arts must be mastered, including a 150% signature.")
        return False
    if p.jounin_retry_at > time.time():
        status(session)
        return False
    if any(getattr(session,k,None) for k in ("combat_target","pvp_target","pending_cast","queued_jutsu","controlled_clone","iruka_exam","special_jounin_exam","pending_action","chakra_charge")):
        session.send("Finish your current fight, cast or action before beginning.")
        return False
    stage = p.jounin_stage
    if not 0 <= stage < len(STAGES):
        stage = p.jounin_stage = 0
    if stage and p.jounin_exam_signature != p.signature_move:
        p.jounin_stage = 0
        p.jounin_retry_at = time.time() + FAILURE_WAIT
        p.jounin_exam_signature = ""
        storage.save_player(p)
        session.send("Your signature changed between stages. The examination is reset; retry in 24 hours.")
        return False
    origin = p.room_vnum
    arena = ARENA_START-next(_ids)
    while arena in world.WORLD.rooms or arena in combat.MOB_TEMPLATES:
        arena = ARENA_START-next(_ids)
    room = world.Room(arena, f"Grand Jounin Exam - {STAGES[stage]}",
                      "A sealed examination chamber. There are no exits during an active stage.", safe=True)
    room.special_exam = True
    room.special_exam_owner = p.name
    world.WORLD.add_room(room)
    state = dict(stage=stage, arena=arena, origin=origin, signature=p.signature_move,
                 deadline=time.time()+LIMITS[stage], templates=set(), index=0,
                 demonstrated=False, last_pressure=time.time())
    session.grand_jounin_exam = state
    p.jounin_exam_signature = p.signature_move
    p.jounin_active_origin = origin
    combat.dismiss_summon(p)
    combat.dismiss_shadow_clones(p)
    p.room_vnum = arena
    storage.save_player(p)
    session.send(f"&YGrand Jounin Exam - Stage {stage+1}/5: {STAGES[stage]}. Leaving, disconnecting, death or failure resets ALL stages; retry after 24 hours.&x")
    if stage == 0:
        state["paper"] = random.sample(question_bank(), QUESTION_COUNT)
        question(session)
    elif stage == 1:
        state["puzzles"] = puzzles()
        state["mistakes"] = 0
        puzzle(session)
    elif stage == 2:
        spawn_enemy(session, ENDURANCE[0])
        session.send("Six consecutive masters; no automatic recovery or breaks between fights.")
    elif stage == 3:
        state.update(rescued=False, intel=False, extraction=False)
        if not spawn_captive(session):
            return False
        spawn_enemy(session, ESCORT[0])
        session.send("Defeat the guard, RESCUE the captive, protect them, RECOVER INTEL after the hunter falls, defeat the commander, then EXTRACT.")
    else:
        state["signature_hits"] = 0
        spawn_enemy(session, FINAL)
        session.send("Defeat the Grand Jounin Examiner and land your signature technique at least three times.")
    return True

def question(session):
    s = state_for(session)
    s["question_due"] = time.time()+QUESTION_SECONDS
    session.send(f"&CQuestion {s['index']+1}/{QUESTION_COUNT}: {s['paper'][s['index']][0]}&x")

def puzzles():
    # Eight independently generated chambers, with sufficient clues in each.
    a,b,c,d = random.sample(range(2,10),4)
    seals = random.sample(["moon","sun","river","mountain","flame"],5)
    stones = random.sample(["jade","onyx","amber","pearl","ruby"],5)
    correct = random.choice(stones)
    n = random.randint(3,8)
    nature = random.choice([("fire","wind","lightning"),("wind","lightning","earth"),
                            ("lightning","earth","water"),("earth","water","fire"),
                            ("water","fire","wind")])
    cards = random.sample(range(11,30),5)
    target = random.choice(cards)
    first, second, third = random.sample(["north","south","east","west"],3)
    weights = random.sample(range(2,15),3)
    return [
        (f"Elemental Chamber: the five-element advantage cycle is Fire > Wind > Lightning > Earth > Water > Fire. {nature[0]} defeats {nature[1]}; what does {nature[1]} defeat?",nature[2]),
        (f"Seal Chamber: {seals[0]} is first; {seals[1]} follows it immediately; {seals[2]} precedes {seals[3]}, and {seals[4]} is last. Enter all five in order.", " ".join(seals)),
        (f"Illusion Chamber: stones are {', '.join(stones)}. Only the real stone casts a reflection; the mirror shows {correct}. Name the real stone.",correct),
        (f"Logic Chamber: a seal number equals ({a} + {b}) times {c} minus {d}. What number opens it?",str((a+b)*c-d)),
        (f"Wisdom Chamber: the inscription reads {n}, {n+3}, {n+9}, {n+18}. The increments increase by three each time. Enter the next number.",str(n+30)),
        (f"Cipher Chamber: tablets read {', '.join(map(str,cards))}. The inscription says the real tablet is {target-4} plus four. Enter its number.",str(target)),
        (f"Path Chamber: take {first} before {second}; {third} must be immediately after {second}. Enter the three directions in order.",f"{first} {second} {third}"),
        (f"Balance Chamber: three weights are {weights[0]}, {weights[1]}, {weights[2]}. The first two balance the third plus a signed counterweight. Enter first + second - third.",str(weights[0]+weights[1]-weights[2])),
    ]

def puzzle(session):
    s = state_for(session)
    session.send(f"&CChamber {s['index']+1}/8: {s['puzzles'][s['index']][0]}&x")
    session.send("Use SOLVE <answer>. Two wrong attempts across the stage fail the entire exam.")

def new_template(s):
    import combat
    vnum = ARENA_START-next(_ids)
    while vnum in combat.MOB_TEMPLATES:
        vnum = ARENA_START-next(_ids)
    s["templates"].add(vnum)
    return vnum

def spawn_enemy(session, spec):
    import combat
    s = state_for(session)
    name,level,hp,ninja_class,nature = spec
    vnum = new_template(s)
    combat.register_template(vnum, name, level, hp, level//2, level*3//4, 0, 0)
    combat.MOB_TEMPLATES[vnum].update(auto_balance=False, primary_class=ninja_class,
        respawns=False, no_wander=True, act_flags=["Npc","Sentinel"], special_exam=True, hit_roll=level//2)
    mob = combat.spawn_mob(vnum,s["arena"])
    if not mob:
        fail(session,"examiner unavailable")
        return None
    mob.jounin_exam_owner = session.player.name
    mob.special_exam_owner = session.player.name
    mob.special_exam_signature = None
    mob.chakra_nature = nature
    mob.chakra = mob.maximum_chakra = 37500 if s["stage"]==4 else hp
    mob.stamina = mob.maximum_stamina = 37500 if s["stage"]==4 else hp
    mob.health = mob.max_health = hp
    mob.attacks = 6 if s["stage"]==4 else 4
    s["enemy"] = mob
    session.send(f"&R{name} enters the trial (level {level}, {hp:,} HP).&x")
    # Start the fight immediately; no inter-opponent recovery pause.
    combat.start_attack(session,mob)
    return mob

def spawn_captive(session):
    import combat
    s=state_for(session)
    vnum=new_template(s)
    combat.register_template(vnum,"the captured shinobi",200,18000,0,0,0,0)
    combat.MOB_TEMPLATES[vnum].update(auto_balance=False,respawns=False,no_wander=True,
                                      act_flags=["Npc","Sentinel"],special_exam=True)
    mob=combat.spawn_mob(vnum,s["arena"])
    if mob:
        mob.jounin_captive=True
        mob.jounin_exam_owner=session.player.name
        s["captive"]=mob
    else:
        fail(session,"captive unavailable")
    return mob

def cleanup(session):
    import combat,world
    s=state_for(session)
    if not s:
        return
    session.grand_jounin_exam=None
    p=session.player
    for mob in list(combat.mobs_in_room(s["arena"])):
        mob.respawns=False
        combat.remove_mob(mob)
    for vnum in s["templates"]:
        combat.MOB_TEMPLATES.pop(vnum,None)
    combat.MOBS_BY_ROOM.pop(s["arena"],None)
    world.WORLD.rooms.pop(s["arena"],None)
    session.combat_target=None
    session.pending_cast=None
    session.queued_jutsu=None
    session.jutsu_inflight=None
    combat.reset_summon_round_state(p)
    p.room_vnum=s["origin"]
    p.jounin_active_origin=None

def fail(session, reason, *, notify=True):
    import storage
    if not state_for(session):
        return False
    cleanup(session)
    p=session.player
    p.jounin_stage=0
    p.jounin_exam_signature=""
    p.jounin_retry_at=time.time()+FAILURE_WAIT
    storage.save_player(p)
    if notify:
        session.send(f"&RGrand Jounin Exam failed: {reason}. All stages reset. Retry in 24 hours.&x")
    return True

def restore_player(p):
    # Active stages cannot survive a server restart; completed stages can.
    if getattr(p,"jounin_active_origin",None) is None:
        return False
    p.room_vnum=p.jounin_active_origin
    p.jounin_active_origin=None
    p.jounin_stage=0
    p.jounin_exam_signature=""
    p.jounin_retry_at=time.time()+FAILURE_WAIT
    return True

def pass_stage(session):
    import storage
    s=state_for(session)
    if not s:
        return False
    p=session.player
    stage=s["stage"]
    if not eligible(p) or p.signature_move!=s["signature"]:
        return fail(session,"eligibility changed")
    cleanup(session)
    p.jounin_stage=stage+1
    if p.jounin_stage==len(STAGES):
        import data_headbands,kage
        p.village_rank="jonin"
        p.jounin_retry_at=0
        p.jounin_exam_signature=""
        data_headbands.apply_rank_headband(p,"jonin")
        storage.save_player(p)
        kage.announce_rank_up(p.name,"jonin")
        session.send("&YThe Grand Jounin Examination is complete. You have earned JOUNIN and unlocked level 250!&x")
    else:
        storage.save_player(p)
        session.send(f"&GStage {stage+1}/5 passed! Your progress is saved. Take a break or return to your Kage and type EXAM for {STAGES[stage+1]}.&x")
    return True

def tick(session):
    s=state_for(session)
    if not s:
        return False
    p=session.player
    if p.room_vnum!=s["arena"] or p.signature_move!=s["signature"] or p.village_rank!="special jonin" or p.health<=0:
        return fail(session,"you left, were defeated, or your qualification changed")
    now=time.time()
    if now>=s["deadline"] or (s["stage"]==0 and now>=s["question_due"]):
        return fail(session,"time expired")
    if s["stage"]>=2:
        import combat
        if combat.active_shadow_clones(p):
            combat.dismiss_shadow_clones(p)
        combat.dismiss_summon(p)
    if s["stage"]==3 and s.get("rescued") and not s.get("extraction"):
        captive=s.get("captive")
        if not captive or captive.health<=0:
            return fail(session,"the rescued shinobi was lost")
        enemy=s.get("enemy")
        if enemy and enemy.health>0 and now-s["last_pressure"]>=10:
            rounds=int((now-s["last_pressure"])//10)
            s["last_pressure"]+=rounds*10
            captive.health=max(0,captive.health-150*rounds)
            session.send(f"&RThe enemy wounds your rescued shinobi! Rescue HP: {captive.health}/{captive.max_health}.&x")
            if captive.health<=0:
                return fail(session,"the rescued shinobi was lost")
    return False

def answer_value(line):
    words=line.strip().split(maxsplit=1)
    return words[1] if len(words)==2 and words[0].casefold() in ("answer","solve") else line.strip()

def handle_input(session,line):
    s=state_for(session)
    if not s:
        return False
    if tick(session):
        return True
    words=line.casefold().split()
    if not words:
        return True
    if words[0] in {"quit","flee","cancel","forfeit"} or words==["leave","confirm"]:
        fail(session,"you forfeited")
        return words[0]!="quit"
    stage=s["stage"]
    if stage==0:
        _,answers=s["paper"][s["index"]]
        value=answer_value(line)
        if (value.strip() not in answers if all(a.lstrip("-").isdigit() for a in answers) else common.normalize(value) not in {common.normalize(a) for a in answers}):
            return fail(session,"incorrect written answer")
        s["index"]+=1
        if s["index"]==QUESTION_COUNT:
            return pass_stage(session)
        question(session)
        return True
    if stage==1:
        if words[0] in ("look","l"):
            puzzle(session)
            return True
        if words[0]!="solve":
            session.send("Use SOLVE <answer> or LOOK.")
            return True
        _,answer=s["puzzles"][s["index"]]
        # Preserve signs on numeric puzzle answers.
        value=answer_value(line)
        if value.strip().casefold()!=answer.casefold() and not (not answer.lstrip("-").isdigit() and common.normalize(value)==common.normalize(answer)):
            s["mistakes"]+=1
            if s["mistakes"]>=2:
                return fail(session,"two puzzle mistakes")
            session.send("&RWrong. One mistake remains before failure.&x")
            return True
        s["index"]+=1
        if s["index"]==len(s["puzzles"]):
            return pass_stage(session)
        puzzle(session)
        return True
    if stage==3:
        if words==["rescue"]:
            if s["index"]!=1 or s.get("rescued"):
                session.send("Defeat the guard first; the captive can only be rescued once.")
            else:
                s["rescued"]=True
                s["last_pressure"]=time.time()
                spawn_enemy(session,ESCORT[1])
                session.send("Protect the captive from the extraction hunter!")
            return True
        if words==["recover","intel"]:
            if s["index"]!=2 or not s.get("rescued") or s.get("intel"):
                session.send("Rescue the captive and defeat the hunter first.")
            else:
                s["intel"]=True
                s["last_pressure"]=time.time()
                spawn_enemy(session,ESCORT[2])
                session.send("Intelligence secured. Defeat the commander.")
            return True
        if words==["extract"]:
            if s["index"]!=3 or not s.get("intel") or not s.get("rescued") or s["captive"].health<=0:
                session.send("All extraction objectives must be complete.")
            else:
                s["extraction"]=True
                pass_stage(session)
            return True
    if words[0] in {"attack","kill","look","l","score","skills","jutsu","help","inventory","inv","equipment","eq","consider","who","save","prompt","charge","kai"}:
        return False
    import data_jutsu
    args=words[1:] if words[0]=="perform" else words
    if args:
        key,_=data_jutsu.match_prefix(args)
        art=data_jutsu.JUTSU.get(key or data_jutsu.SHORTCUT_JUTSU.get(args[0]))
        if common.combat_art(art) or (art and art.get("display_name") in {"Barrier","Reinforced Barrier","Fortress Barrier","Kai","Chakra Charge"}):
            return False
    session.send("Only solo combat, examination objectives and basic status commands are permitted.")
    return True

def record_hit(session,mob,name):
    s=state_for(session)
    if s and s["stage"]==4 and s.get("enemy") is mob and name==s["signature"] and mob.room_vnum==s["arena"]:
        s["signature_hits"]+=1
        if s["signature_hits"]<=3:
            session.send(f"&GSignature demonstration {s['signature_hits']}/3.&x")

def finish(session,mob):
    import combat
    s=state_for(session)
    if not s or s.get("enemy") is not mob or mob.room_vnum!=s["arena"] or session.player.room_vnum!=s["arena"] or mob.jounin_exam_owner!=session.player.name:
        return False
    if tick(session):
        return True
    combat.remove_mob(mob)
    s["enemy"]=None
    session.pending_cast=None
    session.queued_jutsu=None
    session.jutsu_inflight=None
    s["index"]+=1
    if s["stage"]==2:
        if s["index"]==len(ENDURANCE):
            return pass_stage(session)
        spawn_enemy(session,ENDURANCE[s["index"]])
    elif s["stage"]==3:
        session.send(("Guard defeated. Type RESCUE.","Hunter defeated. Type RECOVER INTEL.","Commander defeated. Type EXTRACT.")[s["index"]-1])
    elif s["stage"]==4:
        if s.get("signature_hits",0)<3:
            return fail(session,"three signature demonstrations were required")
        return pass_stage(session)
    return True
