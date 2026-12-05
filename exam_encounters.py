"""Runtime population of every installed Chuunin trial grid; no player saves replaced."""
import random
import chunin_exam

# Shared names deliberately have no village affiliation. Wildlife is themed.
WILDLIFE = {
    "leaf": ("a giant centipede", "a venomous forest snake", "a giant spider", "a feral tiger", "a territorial wild boar"),
    "stone": ("a cavern centipede", "a rock viper", "a giant cave spider", "a mountain bear", "a feral mountain cat"),
    "water": ("a marsh centipede", "a venomous water snake", "a giant leech", "a territorial crocodile", "a giant swamp spider"),
    "cloud": ("a mountain centipede", "a cliff serpent", "a giant eagle", "a mountain wolf", "a territorial bear"),
    "sand": ("a desert centipede", "a giant scorpion", "a sand viper", "a feral desert jackal", "a giant trapdoor spider"),
    "whirlpool": ("a coastal centipede", "a giant sea snake", "a giant shore crab", "a feral island boar", "a giant coastal spider"),
    "grass": ("a giant grassland centipede", "a grass viper", "a giant spider", "a feral wolf", "a wild boar"),
    "rain": ("a rain-soaked centipede", "a marsh serpent", "a giant leech", "a giant spider", "a feral swamp cat"),
    "waterfall": ("a giant river centipede", "a water snake", "a giant river crab", "a wild bear", "a giant spider"),
    "sound": ("a cavern centipede", "a giant cave spider", "a cave serpent", "a giant bat", "a feral wolf"),
    "frost": ("a frost centipede", "a snow wolf", "a white bear", "a giant ice spider", "a snow leopard"),
    "hotwater": ("a thermal centipede", "a steam vent serpent", "a giant spider", "a wild boar", "a feral mountain cat"),
    "rock": ("a cave centipede", "a rock viper", "a giant scorpion", "a mountain wolf", "a cave spider"),
    "moon": ("a nocturnal centipede", "a night serpent", "a giant spider", "a feral island wolf", "a giant bat"),
}
RIVALS = ("a rival ninjutsu shinobi", "a rival taijutsu shinobi",
          "a rival genjutsu shinobi", "a rival bukijutsu shinobi",
          "a rival ninja ambusher")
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
        names = WILDLIFE.get(village, WILDLIFE["leaf"]) + RIVALS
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
