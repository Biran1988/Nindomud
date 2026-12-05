"""Runtime population of every installed Chuunin trial grid; no player saves replaced."""
import random
import chunin_exam

# Shared names deliberately have no village affiliation. Wildlife is themed.
WILDLIFE = {
    "leaf": ("a giant forest centipede", "a venomous forest viper", "a giant orb-weaver spider", "a giant constrictor snake", "a hooded forest cobra"),
    "stone": ("a rock viper", "a giant cave centipede", "a territorial mountain bear", "a giant cave bat", "a mountain lynx"),
    "water": ("a giant swamp leech", "a venomous marsh snake", "a giant snapping turtle", "a territorial marsh crocodile", "a giant fishing spider"),
    "cloud": ("a giant cliff eagle", "a mountain wolf", "a giant cliff scorpion", "a venomous alpine viper", "a territorial mountain goat"),
    "sand": ("a giant desert centipede", "a giant sand scorpion", "a horned desert viper", "a giant monitor lizard", "a giant camel spider"),
    "whirlpool": ("a giant shore crab", "a venomous sea krait", "a giant coastal centipede", "a territorial saltwater crocodile", "a giant coastal monitor lizard"),
    "grass": ("a giant grassland locust", "a grass viper", "a giant burrowing spider", "a feral grassland wolf", "a territorial wild buffalo"),
    "rain": ("a giant rainwater leech", "a giant marsh toad", "a venomous rain forest snake", "a giant freshwater crab", "a territorial swamp cat"),
    "waterfall": ("a giant river centipede", "a giant freshwater eel", "a venomous river snake", "a giant river otter", "a giant river snapping turtle"),
    "sound": ("a giant echolocating bat", "a blind cave serpent", "a giant cave cricket", "a giant cave scorpion", "a giant cave spider"),
    "frost": ("a snow wolf", "a giant ice spider", "a territorial polar bear", "a giant snowy owl", "a snow leopard"),
    "hotwater": ("a giant thermal-spring centipede", "a hot-spring pit viper", "a giant volcanic scorpion", "a territorial macaque", "a giant geothermal salamander"),
    "rock": ("a giant rock scorpion", "a crevice-dwelling viper", "a giant rock lizard", "a territorial mountain ram", "a giant stone centipede"),
    "moon": ("a giant nocturnal bat", "a venomous island krait", "a giant coconut crab", "a giant nocturnal spider", "a feral island monitor lizard"),
}
RIVALS = ("a rival ninjutsu shinobi", "a rival taijutsu shinobi",
          "a rival genjutsu shinobi", "a rival bukijutsu shinobi",
          "a rival ninja squad leader")
CLASSES = ("ninjutsu", "taijutsu", "genjutsu", "bukijutsu", "ninjutsu")
# Negative reserved runtime IDs avoid builder-owned positive VNUMs.
BASE = -8_200_000

def routes():
    yield "leaf", dict(entrance=45, tower=357, arena=670, exam_rooms=list(range(45, 671)))
    yield from ((v, r) for v, r in chunin_exam.local_routes().items() if v != "leaf")

def install():
    import combat
    import world
    from data_villages import VILLAGES
    import room_flags

    # Disable the old guaranteed-scroll guardian templates and live instances.
    for v in (chunin_exam.HEAVEN_GUARDIAN_VNUM, chunin_exam.EARTH_GUARDIAN_VNUM):
        if v in combat.MOB_TEMPLATES:
            combat.MOB_TEMPLATES[v].update(enabled=False, respawns=False, loot_items=[], mob_programs=[])
    for mobs in list(combat.MOBS_BY_ROOM.values()):
        for mob in list(mobs):
            if mob.template_vnum in (chunin_exam.HEAVEN_GUARDIAN_VNUM, chunin_exam.EARTH_GUARDIAN_VNUM):
                mob.respawns = False
                combat.remove_mob(mob)

    for village, route in routes():
        if village not in VILLAGES:
            continue
        rooms = sorted({v for v in route["exam_rooms"] if v != route["arena"]
                        and world.WORLD.get(v) and world.WORLD.get(v).enabled})
        if not rooms:
            continue
        for v in rooms:
            room = world.WORLD.get(v)
            room.flags = [flag for flag in room.flags if room_flags.canonical(flag) != "safe"
                          and flag.casefold() != "no_wander"]
            room.safe = False
        # Never populate another village with Leaf wildlife.
        names = WILDLIFE[village] + RIVALS
        ids = [BASE - VILLAGES[village]["village_id"] * 100 - i for i in range(len(names))]
        for i, name in enumerate(names):
            rival = i >= 5
            level = (43 + (i - 5) * 2) if rival else (38 + i)
            vnum = ids[i]
            combat.register_template(vnum, name, level=level, max_health=1000,
                                     min_damage=20, max_damage=40, experience_reward=100,
                                     ryo_reward=25)
            t = combat.MOB_TEMPLATES[vnum]
            t.update(act_flags=["Npc", "Wander", "aggressive_everyone"],
                     enabled=True, respawns=True, auto_balance=True,
                     exam_encounter=True, country_animal=not rival,
                     roadside_patrol_vnums=rooms,
                     mob_programs=[dict(trigger="death", action="exam_scroll_drop",
                                        args="10" if rival else "5")])
            if rival:
                t["primary_class"] = CLASSES[i - 5]
        # Checkerboard on the 25x25 grid: approximately half the rooms,
        # plus entrance and tower. No village exits or final arena patrols.
        anchors = [v for v in rooms if ((v-route["entrance"]) % 25 +
                                        (v-route["entrance"]) // 25) % 2 == 0]
        anchors = sorted(set(anchors) | ({route["entrance"], route["tower"]} & set(rooms)))
        # A fixed seed distributes the five wildlife and five rival types
        # reproducibly while retaining separate individual wandering clocks.
        rng = random.Random(route["entrance"])
        live = {getattr(m, "exam_spawn_room", m.room_vnum) for mobs in combat.MOBS_BY_ROOM.values()
                for m in mobs if m.template_vnum in ids}
        pending = {place for _, vnum, place in combat._respawn_queue if vnum in ids}
        for index, place in enumerate(anchors):
            vnum = rng.choice(ids[:5] if index % 3 != 0 else ids[5:])
            if place not in live and place not in pending:
                combat.spawn_mob(vnum, place)
