"""Kage-administered Special Jounin examination; runtime-only private trial."""
import itertools
import random
import unicodedata
import re

EXAMINER_MULTIPLIER = 4
EXAMINER_HP = 5000 * EXAMINER_MULTIPLIER
MIN_LEVEL = 65
MIN_MISSIONS = 75
QUESTIONS = 10
PASS_SCORE = 9
ARENA_START = -8100000
_ids = itertools.count()
QUESTION_BANK = [
  [
    "Which three chakra natures form Dust Release?",
    "earth wind fire",
    "fire wind earth",
    "wind fire earth",
    "earth fire wind",
    "fire earth wind",
    "wind earth fire"
  ],
  [
    "What technique traps its victim in a repeating sensory loop?",
    "Izanami"
  ],
  [
    "Which basic chakra nature counters Lightning Release?",
    "wind",
    "wind release"
  ],
  [
    "What is the name of the Second Tsuchikage?",
    "Mu",
    "Mū"
  ],
  [
    "Which clan uses the Mind Body Switch Technique?",
    "Yamanaka",
    "Yamanaka clan"
  ],
  [
    "Which two basic natures form Boil Release?",
    "fire water",
    "water fire"
  ],
  [
    "What forbidden sealing technique sacrifices the caster's soul to the Shinigami?",
    "Reaper Death Seal",
    "Dead Demon Consuming Seal",
    "Shiki Fujin"
  ],
  [
    "What is the name of the First Kazekage?",
    "Reto"
  ],
  [
    "Which hidden village did Kimimaro's Kaguya clan attack?",
    "Kirigakure",
    "Hidden Mist",
    "Mist"
  ],
  [
    "Who created the Flying Thunder God Technique?",
    "Tobirama Senju",
    "Tobirama",
    "Second Hokage"
  ],
  [
    "What was the Third Raikage's one-finger thrust called?",
    "Hell Stab",
    "One Finger Nukite",
    "Jigokuzuki"
  ],
  [
    "Which two basic natures form Ice Release?",
    "water wind",
    "wind water"
  ],
  [
    "What is the name of the Three-Tails?",
    "Isobu"
  ],
  [
    "What is the name of the Five-Tails?",
    "Kokuo",
    "Kokuō"
  ],
  [
    "Which former wielder of Samehada was killed by Kisame?",
    "Fuguki Suikazan",
    "Fuguki"
  ],
  [
    "What is the name of the sword wielded by Zabuza?",
    "Kubikiribocho",
    "Kubikiribōchō",
    "Executioner's Blade",
    "Executioner Blade"
  ],
  [
    "Which Mangekyo Sharingan technique used by Shisui manipulates a target without their awareness?",
    "Kotoamatsukami"
  ],
  [
    "What is the name of the First Mizukage?",
    "Byakuren"
  ],
  [
    "Which Akatsuki member uses Earth Grudge Fear?",
    "Kakuzu"
  ],
  [
    "Which clan is associated with Shikotsumyaku?",
    "Kaguya",
    "Kaguya clan"
  ],
  [
    "Who created the Impure World Reincarnation technique?",
    "Tobirama",
    "Tobirama Senju",
    "Second Hokage"
  ],
  [
    "What is the name of the Six-Tails?",
    "Saiken"
  ],
  [
    "What is the name of the Four-Tails?",
    "Son Goku",
    "Son Gokū"
  ],
  [
    "What is the name of the Seven-Tails?",
    "Chomei",
    "Chōmei"
  ],
  [
    "Which Path of Pain absorbs ninjutsu?",
    "Preta Path",
    "Preta",
    "Gakido",
    "Gakidō"
  ],
  [
    "Which Path of Pain summons creatures?",
    "Animal Path",
    "Animal",
    "Chikushodo",
    "Chikushōdō"
  ],
  [
    "Which Path of Pain extracts souls and reads minds?",
    "Human Path",
    "Human",
    "Ningendo",
    "Ningendō"
  ],
  [
    "Who was Kurama's jinchuriki immediately before Kushina?",
    "Mito Uzumaki",
    "Mito"
  ],
  [
    "Which clan's hidden technique manipulates shadows?",
    "Nara",
    "Nara clan"
  ],
  [
    "What is the name of the Second Mizukage?",
    "Gengetsu Hozuki",
    "Gengetsu Hōzuki",
    "Gengetsu"
  ],
  [
    "Which Akatsuki member formerly belonged to the Hidden Hot Water Village?",
    "Hidan"
  ],
  [
    "Which clan possesses the Byakugan in the Hidden Leaf?",
    "Hyuga",
    "Hyūga",
    "Hyuga clan"
  ],
  [
    "What technique alters reality at the cost of a Sharingan eye?",
    "Izanagi"
  ],
  [
    "Which two basic natures form Lava Release?",
    "fire earth",
    "earth fire"
  ],
  [
    "What is the name of the Second Kazekage?",
    "Shamon"
  ],
  [
    "What is the name of the Two-Tails?",
    "Matatabi"
  ],
  [
    "Which elder toad taught Naruto senjutsu at Mount Myoboku?",
    "Fukasaku",
    "Lord Fukasaku"
  ],
  [
    "Which Sannin taught Sakura the Strength of a Hundred Seal?",
    "Tsunade"
  ],
  [
    "Which clan is known for insect-based secret techniques?",
    "Aburame",
    "Aburame clan"
  ],
  [
    "What is the name of the Eight-Tails?",
    "Gyuki",
    "Gyūki"
  ]
]

EXAMINERS = {
    "leaf": ("Ren", "ninjutsu", "fire"), "stone": ("Daichi", "taijutsu", "earth"),
    "water": ("Shigure", "genjutsu", "water"), "cloud": ("Rai", "taijutsu", "lightning"),
    "sand": ("Sajin", "bukijutsu", "wind"), "whirlpool": ("Akane", "ninjutsu", "water"),
    "grass": ("Kaede", "genjutsu", "earth"), "rain": ("Shizuku", "ninjutsu", "water"),
    "waterfall": ("Takumi", "taijutsu", "water"), "sound": ("Hibiki", "genjutsu", "wind"),
    "frost": ("Yuki", "ninjutsu", "wind"), "hotwater": ("Haru", "taijutsu", "fire"),
    "rock": ("Iwao", "bukijutsu", "earth"), "moon": ("Tsukiko", "genjutsu", "lightning"),
}

def normalize(value):
    value = unicodedata.normalize("NFKD", value.casefold())
    value = "".join(c for c in value if not unicodedata.combining(c))
    value = re.sub(r"[^a-z0-9 ]", " ", value)
    return " ".join(w for w in value.split() if w not in {"and", "the", "release"})

def combat_art(art):
    # Grand Jounin mastery still covers only the four class disciplines.
    return direct_attack(art) and art.get("class_requirement") in {
        "ninjutsu", "taijutsu", "genjutsu", "bukijutsu"}

def arena_attack(art):
    return direct_attack(art) or bool(art and art.get("display_name") == "Samurai Sabre")

def direct_attack(art):
    return bool(art and (art.get("damage") is not None or art.get("jutsu_type") == "trap")
                and art.get("jutsu_type") not in {"instant_kill", "summon", "clone", "teleport"})

def requires_hit(name):
    import data_jutsu
    return any(a.get("display_name") == name and arena_attack(a)
               for a in data_jutsu.JUTSU.values())

def requirements(player):
    import commands, kage, signature_moves
    from mission_count import completed_count
    name = signature_moves.selected_name(player)
    rank = kage.rank_label(player.village_rank)
    count = completed_count(player)
    pct = player.skill_proficiencies.get(name, 0)
    category = (player.primary_class or "").capitalize()
    class_skill = category.lower() in commands.JUTSU_CATALOG_CLASSES and any(
        skill == name for skill, _ in commands._skill_catalog_for_category(category))
    return [
        (rank == "Chuunin", f"Rank {rank} (requires Chuunin)"),
        (player.level >= MIN_LEVEL, f"Level {player.level}/{MIN_LEVEL}"),
        (count >= MIN_MISSIONS, f"Completed missions {count}/{MIN_MISSIONS}"),
        (signature_moves.mastered(player, name),
         f"Learned signature {name or '(none)'} {pct}%/{signature_moves.SIGNATURE_CAP}%"),
        (class_skill or requires_hit(name), f"Signature from {category or 'your class'} or a qualifying combat technique"),
    ]

def eligible(player):
    return all(ok for ok, _ in requirements(player))

def status(session):
    p = session.player
    checks = requirements(p)
    if not state_for(session):
        checks.append((p.room_vnum == kage_room(p), "At your village Kage"))
    session.send("Special Jounin Exam\n" + "\n".join(
        ("[OK] " if ok else "[Missing] ") + label for ok, label in checks))

def kage_room(player):
    import content
    from data_villages import VILLAGES
    return content._VILLAGE_ROOMS.get(player.village, {}).get("kage",
           VILLAGES[player.village]["starting_room_vnum"])

def state_for(session):
    state = getattr(session, "special_jounin_exam", None)
    return state if isinstance(state, dict) else None

def start(session):
    p = session.player
    if p.room_vnum != kage_room(p):
        session.send("Return to your own village Kage to start the Special Jounin Exam.")
        return False
    if not eligible(p):
        status(session)
        return False
    if any(getattr(session, x, None) for x in ("combat_target", "pvp_target", "pending_cast", "controlled_clone", "iruka_exam", "special_jounin_exam")):
        session.send("Finish your current fight, technique or exam first.")
        return False
    session.special_jounin_exam = dict(stage="written", paper=random.sample(QUESTION_BANK, QUESTIONS),
                    index=0, correct=0, origin=p.room_vnum, signature=p.signature_move)
    session.send("&YSpecial Jounin Written Exam: 10 questions without choices; nine correct answers required. Type CANCEL to forfeit.&x")
    show_question(session)
    return True

def show_question(session):
    state = state_for(session)
    session.send(f"&CQuestion {state['index']+1}/{QUESTIONS}: {state['paper'][state['index']][0]}&x")

def restore_player(player):
    origin = getattr(player, "special_exam_return_vnum", None)
    if origin is not None:
        player.room_vnum = origin
        player.special_exam_return_vnum = None
        return True
    return False

def clear(session):
    import combat, world, storage
    state = state_for(session)
    if not state:
        return
    session.special_jounin_exam = None
    p = session.player
    arena = state.get("arena")
    if arena is not None:
        for mob in list(combat.mobs_in_room(arena)):
            mob.respawns = False
            combat.remove_mob(mob)
        combat.MOB_TEMPLATES.pop(arena, None)
        world.WORLD.rooms.pop(arena, None)
        combat.MOBS_BY_ROOM.pop(arena, None)
        session.combat_target = None
        session.pending_cast = None
        session.queued_jutsu = None
        session.jutsu_inflight = None
        combat.reset_summon_round_state(p)
        p.room_vnum = state["origin"]
    p.special_exam_return_vnum = None
    storage.save_player(p)

def fail(session, reason, *, notify=True):
    if not state_for(session):
        return False
    clear(session)
    if notify:
        session.send(f"&RSpecial Jounin Exam failed: {reason}. Both stages must be repeated.&x")
    return True

def check_location(session):
    state = state_for(session)
    if not state:
        return False
    p = session.player
    if p.room_vnum != state.get("arena", state["origin"]) or not eligible(p) or p.signature_move != state["signature"]:
        return fail(session, "you left the examination or no longer qualify")
    if state["stage"] == "written" and (getattr(session,"combat_target",None) or getattr(session,"pvp_target",None)):
        return fail(session, "combat interrupted the written test")
    if state["stage"] == "combat":
        import combat
        if combat.active_shadow_clones(p):
            combat.dismiss_shadow_clones(p)
    return False

def begin_combat(session):
    import combat, world, storage
    p = session.player
    state = state_for(session)
    arena = ARENA_START - next(_ids)
    while arena in world.WORLD.rooms or arena in combat.MOB_TEMPLATES:
        arena = ARENA_START - next(_ids)
    name, ninja_class, nature = EXAMINERS.get(p.village, ("Veteran", "ninjutsu", "fire"))
    room = world.Room(arena, "Special Jounin Examination Arena",
        "A sealed private arena. Only the candidate and their appointed Jounin examiner may fight here.", safe=True)
    room.special_exam = True
    room.special_exam_owner = p.name
    world.WORLD.add_room(room)
    combat.register_template(arena, f"{name}, the Jounin examiner", 100, EXAMINER_HP, 45, 75, 0, 0)
    combat.MOB_TEMPLATES[arena].update(auto_balance=False, primary_class=ninja_class,
        respawns=False, no_wander=True, act_flags=["Npc", "Sentinel"], special_exam=True, hit_roll=55)
    mob = combat.spawn_mob(arena, arena)
    if mob is None:
        world.WORLD.rooms.pop(arena, None)
        combat.MOB_TEMPLATES.pop(arena, None)
        return fail(session, "the examiner could not be created")
    mob.special_exam_owner = p.name
    mob.chakra_nature = nature
    mob.health = mob.max_health = EXAMINER_HP
    mob.exam_damage_multiplier = EXAMINER_MULTIPLIER
    mob.chakra = mob.maximum_chakra = 5000
    mob.stamina = mob.maximum_stamina = 5000
    mob.attacks = 3
    mob.special_exam_signature = None
    combat.dismiss_summon(p)
    combat.dismiss_shadow_clones(p)
    state.update(stage="combat", arena=arena, demonstrated=False)
    p.special_exam_return_vnum = state["origin"]
    p.room_vnum = arena
    storage.save_player(p)
    session.send(f"&GWritten exam passed ({state['correct']}/10). {mob.name} awaits you in the sealed arena.&x")
    if not requires_hit(state["signature"]):
        session.send(f"Your 150% mastery of {state['signature']} is verified. No signature hit is required. "
                     "Defeat the level 100 examiner. ATTACK EXAMINER begins the fight. "
                     "FLEE or LEAVE CONFIRM forfeits the entire exam.")
        return
    if state["signature"] == "Samurai Sabre":
        session.send("Land a sword hit with Samurai Sabre active. Use SAMURAI SABRE to toggle it.")
    session.send(f"Defeat the level 100 examiner and land your signature technique ({state['signature']}). ATTACK EXAMINER begins the fight. FLEE or LEAVE CONFIRM forfeits the entire exam.")

def handle_input(session, line):
    state = state_for(session)
    if not state:
        return False
    if check_location(session):
        return True
    words = line.casefold().split()
    if not words:
        return True
    if words == ["exam", "status"]:
        status(session)
        return True
    if words[0] in {"cancel", "forfeit", "flee", "quit"} or words == ["leave", "confirm"]:
        fail(session, "you forfeited")
        return words[0] != "quit"
    if state["stage"] == "written":
        response = line.strip()
        if response.casefold().startswith("answer "):
            response = response[7:]
        _, *answers = state["paper"][state["index"]]
        state["correct"] += normalize(response) in {normalize(a) for a in answers}
        state["index"] += 1
        if state["index"] < QUESTIONS:
            show_question(session)
        elif state["correct"] >= PASS_SCORE:
            begin_combat(session)
        else:
            fail(session, f"written score {state['correct']}/10 (9 required)")
        return True
    if words[0] == "leave":
        session.send("Type LEAVE CONFIRM to forfeit the exam.")
        return True
    if words[0] in {"attack", "kill", "look", "l", "score", "skills", "jutsu", "help",
                    "inventory", "inv", "equipment", "eq", "consider", "who", "save", "prompt", "charge", "kai"}:
        return False
    import data_jutsu
    args = words[1:] if words[0] == "perform" else words
    if args:
        key, _ = data_jutsu.match_prefix(args)
        art = data_jutsu.JUTSU.get(key or data_jutsu.SHORTCUT_JUTSU.get(args[0]))
        if arena_attack(art) or (art and art.get("display_name") in
                              {"Barrier", "Reinforced Barrier", "Fortress Barrier", "Kai", "Chakra Charge"}):
            return False
    session.send("Only solo combat techniques and basic status commands are permitted in the sealed arena.")
    return True

def record_hit(session, mob, name):
    state = state_for(session)
    if (state and state["stage"] == "combat" and not state["demonstrated"]
            and state["signature"] == name and getattr(mob, "special_exam_owner", None) == session.player.name
            and mob.room_vnum == state["arena"] and session.player.room_vnum == state["arena"]):
        state["demonstrated"] = True
        session.send("&GSignature Jutsu demonstrated successfully!&x")

def finish(session, mob):
    state = state_for(session)
    p = session.player
    if not (state and state["stage"] == "combat" and mob.room_vnum == state["arena"]
            and p.room_vnum == state["arena"] and getattr(mob, "special_exam_owner", None) == p.name):
        return False
    if (not eligible(p) or p.signature_move != state["signature"]
            or (requires_hit(state["signature"]) and not state["demonstrated"])):
        fail(session, "you did not demonstrate your mastered Signature Jutsu or no longer qualify")
        return True
    import kage, data_headbands, storage
    clear(session)
    p.village_rank = "special jonin"
    data_headbands.apply_rank_headband(p, "special jonin")
    storage.save_player(p)
    kage.announce_rank_up(p.name, "special jonin")
    session.send("&GYou have passed the Special Jounin Exam! Your new level cap is 200.&x")
    return True

def absorb_decoy(session, mob):
    if not getattr(mob, "special_exam_decoy", False):
        return False
    mob.special_exam_decoy = False
    session.send(f"&YYour attack strikes {mob.name}'s shadow clone, which disperses!&x")
    return True


def prevent_visitor(session, previous_room=None):
    """Reject ordinary players transferred into somebody else's private arena."""
    import world
    p = getattr(session, "player", None)
    if p is None:
        return False
    room = world.WORLD.get(p.room_vnum)
    owner = getattr(room, "special_exam_owner", None)
    if not owner or owner == p.name:
        return False
    p.room_vnum = previous_room if previous_room is not None and world.WORLD.get(previous_room) and previous_room != room.vnum else kage_room(p)
    session.send("That examination arena is private.")
    return True
