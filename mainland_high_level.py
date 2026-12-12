"""Persistent unique mainland high-level leveling areas."""
from collections import deque
from copy import deepcopy
from dataclasses import asdict

MARKER="mainland_high_level_15_594"
HIDEOUT,WAR=25001,25301
CARDINAL=("north","east","south","west")
# name, description, x, y, population band. Cardinal paths follow coordinates.
HIDEOUT_SCENES=(
 ("Concealed Entrance","Roots and a weathered stone slab conceal the passage back to the highway.",0,0,""),
 ("Snake Tunnel","Dry scales litter the descending stone passage.",0,1,"snake"),
 ("Serpent Nest","Coiled snakes hide among broken earthen jars.",-1,1,"snake"),
 ("Damp Passage","Water drips across the winding tunnel.",1,1,"snake"),
 ("Lower Cavern","Pale serpents coil around natural pillars.",0,2,"snake"),
 ("Venom Chamber","Shedding skins cover the stone floor.",-1,2,"snake"),
 ("Underground Pool","A dark pool ripples with the movement of serpents.",1,2,"snake"),
 ("Guarded Passage","Experiment survivors patrol the damp corridor.",0,3,"experiment"),
 ("Holding Cell","Heavy iron bars divide a row of damaged cells.",-1,3,"experiment"),
 ("Abandoned Cell","Scratched walls bear the marks of an escape.",-2,3,"experiment"),
 ("Containment Wing","Reinforced walls surround experimental holding pens.",1,3,"experiment"),
 ("Specimen Room","Glass vessels and empty restraints line the walls.",2,3,"experiment"),
 ("Research Corridor","Dim lamps illuminate faded research notes.",0,4,"experiment"),
 ("Observation Room","A narrow window overlooks the containment wing.",-1,4,"experiment"),
 ("Failed Experiment Ward","Mutated survivors stalk the ruined treatment ward.",-2,4,"experiment"),
 ("Research Laboratory","Discarded instruments cover cracked tables.",1,4,"experiment"),
 ("Chakra Testing Chamber","Sealing diagrams cover the walls and floor.",2,4,"experiment"),
 ("Kabuto's Medical Research Chamber","Kabuto Yakushi watches over his research notes and medical supplies.",-3,4,"mini"),
 ("Curse Mark Hall","Unstable cursed shinobi gather around ancient seals.",0,5,"curse"),
 ("Cursed Barracks","Marked shinobi train in a cramped barracks.",-1,5,"curse"),
 ("Transformation Ward","The air vibrates with unstable chakra.",1,5,"curse"),
 ("Training Hall","Blade scars cross a vast stone training floor.",2,5,"curse"),
 ("Sasuke's Training Passage","A lone path leads toward a private training chamber.",2,6,"curse"),
 ("Sasuke's Training Chamber","Sasuke Uchiha waits alone, his blade drawn.",2,7,"mini"),
 ("Inner Passage","A stone serpent motif marks the way deeper underground.",0,6,"curse"),
 ("Serpent Shrine","A huge carved snake coils above the altar.",-1,6,"curse"),
 ("Sealed Archive","Scroll racks hold fragments of forbidden research.",-1,7,"curse"),
 ("Inner Laboratory","The air carries the scent of chemicals and serpents.",0,7,"curse"),
 ("Sanctum Approach","A final passage leads to the master of the hideout.",0,8,"curse"),
 ("Orochimaru's Sanctum","Orochimaru stands amid forbidden scrolls and enormous serpent carvings.",0,9,"boss"),
)
WAR_SCENES=(
 ("Allied Approach","A battered Allied Shinobi Forces standard marks the road into the battlefield.",0,0,""),
 ("Shattered Checkpoint","Splintered barricades litter the abandoned checkpoint.",0,1,"front"),
 ("Trench Line","Dust hangs above abandoned earthworks.",-1,1,"front"),
 ("Broken Supply Road","Overturned supply wagons lie beside the track.",1,1,"front"),
 ("Outer Battlefield","Reincarnated warriors advance across the scarred plain.",0,2,"front"),
 ("Ruined Watchpost","A collapsed watchtower overlooks a field of craters.",-1,2,"front"),
 ("Crater Field","Deep impact scars pockmark the ground.",-2,2,"front"),
 ("Abandoned Aid Station","Discarded bandages lie beneath torn canvas.",1,2,"front"),
 ("Eastern Skirmish Line","Edo Tensei shinobi wander among broken standards.",2,2,"front"),
 ("Dusty Ridge","A ridge offers a view across the devastated valley.",0,3,"front"),
 ("Sword Division Battlefield","Broken blades lie among the scattered stones.",-1,3,"middle"),
 ("Mist Swordsmen's Clearing","Dust hangs over the clearing.",-2,3,"middle"),
 ("Frozen Streambed","A cold stream cuts through a scarred battlefield.",-3,3,"middle"),
 ("Reanimated Assault Line","A wave of reincarnated shinobi holds this ground.",1,3,"middle"),
 ("Earthworks","Ruined earthen defenses divide the battlefield.",2,3,"middle"),
 ("Broken Stone Rampart","Cracked stone walls conceal dangerous opponents.",3,3,"middle"),
 ("Central Battlefield","Smoke rises from the plain beneath a darkening sky.",0,4,"middle"),
 ("Fallen Commander Ridge","A ruined command post overlooks the battle.",-1,4,"middle"),
 ("Desolate Forest","Splintered trees rise from an ancient battle scar.",-2,4,"middle"),
 ("Collapsed Bridge","An old bridge lies broken across a ravine.",-3,4,"middle"),
 ("Sealing Division Ruins","Broken sealing tags flutter from shattered stakes.",1,4,"middle"),
 ("Reincarnated Kage Approach","An oppressive chakra presence hangs over the plain.",2,4,"kage"),
 ("Dust Release Ridge","Fine dust drifts over fractured stone.",3,4,"kage"),
 ("Lightning Scar","Scorched earth marks the path of a lightning attack.",-1,5,"kage"),
 ("Golden Sand Basin","Fine golden sand has collected in a broad crater.",-2,5,"kage"),
 ("Mirage Battlefield","Heat and dust blur the distant cliffs.",-3,5,"kage"),
 ("Kage Battlefield","The strongest reincarnated shinobi hold the plateau.",0,5,"kage"),
 ("Reanimated Vanguard","Ancient warriors gather around a ruined defensive line.",1,5,"kage"),
 ("Chakra Torn Plain","The earth is fractured by overwhelming chakra.",2,5,"kage"),
 ("Ancient Ruins","Stone fragments rise from a sea of dust.",3,5,"kage"),
 ("Final Offensive","The battlefield narrows toward a devastating crater.",0,6,"kage"),
 ("Meteor Debris","Enormous shattered stones litter the ground.",-1,6,"kage"),
 ("Shattered Plateau","The plateau has been split by tremendous force.",-2,6,"kage"),
 ("Burned Grove","Charred trunks stand beneath a veil of smoke.",1,6,"kage"),
 ("Last Defensive Line","The remnants of the last defenses lie scattered here.",2,6,"kage"),
 ("Uchiha Battlefield","An immense chakra presence can be felt beyond the broken ridge.",0,7,"kage"),
 ("Madara's Approach","A narrow passage opens onto a solitary ruined battlefield.",0,8,"kage"),
 ("Madara's Battlefield","The reincarnated Madara Uchiha stands alone amid the devastation.",0,9,"boss"),
)
ZONES=(("Orochimaru's Hideout",HIDEOUT,12,.82,True,HIDEOUT_SCENES),
       ("Fourth Shinobi War Battlefield",WAR,14,.78,False,WAR_SCENES))
HIDEOUT_MOBS=(
 ("a giant cave snake","","",True),("a venomous serpent","","",True),
 ("a constricting serpent","","",True),
 ("an experimental Sound shinobi","ninjutsu","earth",False),
 ("an escaped test subject","taijutsu","water",False),
 ("a mutated experimental shinobi","taijutsu","earth",False),
 ("a curse-marked Sound shinobi","ninjutsu","wind",False),
 ("a transformed curse-mark subject","taijutsu","earth",False),
 ("a forbidden-jutsu experiment","genjutsu","lightning",False),
)
WAR_MOBS=(
 ("a reincarnated Fire shinobi","ninjutsu","fire",False),
 ("a reincarnated Lightning shinobi","taijutsu","lightning",False),
 ("a reincarnated Mist swordsman","bukijutsu","water",False),
 ("a reincarnated Earth shinobi","ninjutsu","earth",False),
 ("a reincarnated Wind shinobi","genjutsu","wind",False),
)
ELITES=(
 (11,"Reincarnated Zabuza Momochi",236,"bukijutsu","water"),
 (12,"Reincarnated Haku",236,"ninjutsu","water"),
 (14,"Reincarnated Kimimaro",237,"taijutsu","earth"),
 (15,"Reincarnated Chiyo",237,"bukijutsu","earth"),
 (17,"Reincarnated Sasori",238,"bukijutsu","earth"),
 (18,"Reincarnated Deidara",239,"ninjutsu","earth"),
 (19,"Reincarnated Kakuzu",240,"ninjutsu","lightning"),
 (20,"Reincarnated Asuma Sarutobi",241,"bukijutsu","wind"),
 (22,"Reincarnated Mu",245,"ninjutsu","earth"),
 (23,"Reincarnated Third Raikage",246,"taijutsu","lightning"),
 (24,"Reincarnated Rasa",246,"ninjutsu","wind"),
 (25,"Reincarnated Gengetsu Hozuki",245,"genjutsu","water"),
 (27,"Reincarnated Nagato",248,"ninjutsu","wind"),
 (29,"Reincarnated Itachi Uchiha",249,"genjutsu","fire"),
)
BOSSES=(
 (25201,HIDEOUT+17,"Kabuto Yakushi",110,"ninjutsu","earth",(160,120,105),25250),
 (25202,HIDEOUT+23,"Sasuke Uchiha",115,"ninjutsu","lightning",(175,125,110),25251),
 (25203,HIDEOUT+29,"Orochimaru",120,"ninjutsu","wind",(300,150,120),25252),
 (25521,WAR+37,"Reincarnated Madara Uchiha",250,"ninjutsu","fire",(500,175,130),25551),
)

def plan(state,registry,custom,spawns):
    import world,combat,olc
    import mainland_road_names as road_names
    state,registry,custom,spawns=map(deepcopy,(state,registry,custom,spawns))
    meta=state.get("country_expansion_v1")
    if not meta:
        return (state,registry,custom,spawns),False
    if meta.get(MARKER):
        return expand_war(state,registry,custom,spawns)
    area=next((a for a in registry.values() if (a.get("vnum_start"),a.get("vnum_end"))==(20501,30500)),None)
    if not area:
        raise ValueError("Mainland road reservation missing")
    area["prototype"]=False
    area["prototype_owner"]=""
    rooms=state["rooms"]
    _,_,_,specs,_=road_names._catalog()
    group=meta["groups"]["mainland"]
    def link(a,d,b):
        rev=world.OPPOSITE_DIRECTION[d]
        if d in rooms[str(a)]["exits"] or rev in rooms[str(b)]["exits"]:
            raise ValueError(f"High-level area exit collision {a}:{d}")
        rooms[str(a)]["exits"][d]=b
        rooms[str(b)]["exits"][rev]=a
    for title,base,route,fraction,hidden,scenes in ZONES:
        candidates=sorted(v for v in meta["retained"] if v in specs and specs[v][0]==route and str(v) in rooms)
        if not candidates:
            raise ValueError(f"No live route for {title}")
        ideal=round((len(candidates)-1)*fraction)
        choice=next(((candidates[i],d) for i in sorted(range(len(candidates)),key=lambda i:(abs(i-ideal),i))
                            for d in CARDINAL if d not in rooms[str(candidates[i])]["exits"]),None)
        if not choice:
            raise ValueError(f"No available road entrance for {title}")
        anchor,heading=choice
        coords={}
        for i,(label,desc,x,y,section) in enumerate(scenes):
            v=base+i
            if str(v) in rooms or (x,y) in coords:
                raise ValueError(f"Occupied room or duplicate coordinate {v}")
            coords[x,y]=v
            flags=["no_wander"] if section in ("","mini","boss") else []
            r=world.Room(v,f"{title} - {label}",desc,sector="inside" if hidden else "field",flags=flags)
            rooms[str(v)]=asdict(r)
        link(anchor,heading,base)
        shift=CARDINAL.index(heading)
        for (x,y),v in coords.items():
            for dx,dy,d in ((1,0,"east"),(0,1,"north")):
                other=coords.get((x+dx,y+dy))
                if other is not None:
                    link(v,CARDINAL[(CARDINAL.index(d)+shift)%4],other)
        if hidden:
            rooms[str(anchor)].setdefault("exit_flags",{})[heading]=["hidden"]
            rooms[str(anchor)]["description"]+=" A discarded snakeskin lies beside a patch of unusually disturbed roots; a faint draft carries the smell of medicine from beneath the undergrowth."
        else:
            rooms[str(anchor)]["description"]+=" A battered Allied Shinobi Forces sign points "+heading+" toward the Fourth Shinobi War Battlefield."
            group["targets"][str(base)]=title
            group["allowed"]=sorted(set(group["allowed"])|set(range(base,base+len(scenes))))
            meta["signs"][str(anchor)]="mainland"
        ids=set(range(base,base+len(scenes)))
        seen={base};q=deque([base])
        while q:
            v=q.popleft()
            for d,dest in rooms[str(v)]["exits"].items():
                if rooms[str(dest)]["exits"].get(world.OPPOSITE_DIRECTION[d])!=v:
                    raise ValueError(f"Nonreciprocal high-level exit {v}:{d}")
                if dest in ids and dest not in seen:
                    seen.add(dest);q.append(dest)
        if seen!=ids:
            raise ValueError(f"Disconnected high-level area {title}")
    def relic(v,name,level,kind,slot,bonus,weapon=""):
        t=olc.default_object(v,name)
        t.update(item_type=kind,weapon_type=weapon,wear_loc=slot,level=level,
                 rarity="rare",extra_flags=["AutoBalance"],stat_bonuses=bonus,
                 cost=level*200,description="A rare relic associated with a renowned shinobi.")
        for target in (state.setdefault("items",{}),custom.setdefault("items",{})):
            if str(v) in target:
                raise ValueError(f"Occupied high-level item {v}")
            target[str(v)]=deepcopy(t)
    relic(25250,"Kabuto's Round Spectacles",110,"armor","head",{"wisdom":5,"max_chakra":100})
    relic(25251,"Sasuke's Sword of Kusanagi",115,"weapon","wielded",{"damroll":12,"hitroll":8},"sword")
    relic(25252,"Orochimaru's Sword of Kusanagi",120,"weapon","wielded",{"damroll":16,"max_chakra":150},"sword")
    relic(25551,"Madara's Gunbai",250,"weapon","wielded",{"damroll":25,"hitroll":15,"max_chakra":300},"exotic")
    def mob(v,room,name,level,cls,element,animal=False,patrol=(),balance=None,loot=None):
        t=combat.default_template(v,name)
        t.update(level=level,auto_balance=True,respawns=True,ryo_reward=level*2,gold=level*2,
                 primary_class=cls,leveling_element=element,leveling_animal=animal,
                 leveling_spawn_room=room,roadside_patrol_vnums=list(patrol),
                 act_flags=["Npc","Wander" if patrol else "Sentinel"])
        if balance:
            t["leveling_balance"]=balance
        if loot:
            t["mob_programs"]=[{"trigger":"death","action":"drop_chance","args":f"5 {loot}"}]
        for target in (state.setdefault("mobs",{}),custom.setdefault("mobs",{})):
            if str(v) in target:
                raise ValueError(f"Occupied high-level mob {v}")
            target[str(v)]=deepcopy(t)
        p=f"mob:{v}:{room}"
        points=spawns.setdefault("points",{})
        if p in points:
            raise ValueError(f"Occupied high-level spawn {p}")
        points[p]={"kind":"mob","vnum":v,"room_vnum":room,"total_cap":1,"per_period_cap":1}
    for base,scenes in ((HIDEOUT,HIDEOUT_SCENES),(WAR,WAR_SCENES)):
        groups={}
        for i,(_,_,_,_,section) in enumerate(scenes):
            if section not in ("","mini","boss"):
                groups.setdefault(section,[]).append(base+i)
        bands=({"snake":(91,100),"experiment":(101,110),"curse":(111,119)} if base==HIDEOUT
               else {"front":(226,233),"middle":(234,241),"kage":(242,249)})
        for section,ids in groups.items():
            lo,hi=bands[section]
            for j,room in enumerate(ids):
                level=lo+round((hi-lo)*j/max(1,len(ids)-1))
                for k in range(5):
                    if base==HIDEOUT:
                        pool=((0,1,2,0,3) if section=="snake" else (3,4,5,1,2) if section=="experiment"
                              else (6,7,8,0,5))
                        spec=HIDEOUT_MOBS[pool[k]]
                    else:
                        spec=WAR_MOBS[k]
                    name,cls,element,animal=spec
                    mob(base+(room-base)*5+k,room,name,level,cls,element,animal,ids)
    for v,room,name,level,cls,element,balance,loot in BOSSES:
        mob(v,room,name,level,cls,element,balance=balance,loot=loot)
    for i,(room,name,level,cls,element) in enumerate(ELITES):
        mob(25501+i,WAR+room,name,level,cls,element,balance=(165,115,105))
    meta[MARKER]=True
    return expand_war(state,registry,custom,spawns)


WAR_EXPANDED="war_allied_expansion_15_595"
OBITO_ROOM=WAR+38
OBITO_MOB=25522
OBITO_RELIC=25552
ALLIED=(
 ("an Allied Shinobi Forces swordsman","bukijutsu","water"),
 ("an Allied Shinobi Forces assault shinobi","ninjutsu","fire"),
 ("an Allied Shinobi Forces close-combat shinobi","taijutsu","lightning"),
 ("an Allied Shinobi Forces sealing shinobi","ninjutsu","earth"),
 ("an Allied Shinobi Forces reconnaissance shinobi","genjutsu","wind"),
)
ADDITIONAL_NAMED=(
 (10,"Reincarnated Mangetsu Hozuki",234,"bukijutsu","water"),
 (11,"Reincarnated Fuguki Suikazan",235,"bukijutsu","water"),
 (12,"Reincarnated Kushimaru Kuriarare",235,"bukijutsu","water"),
 (13,"Reincarnated Jinpachi Munashi",236,"bukijutsu","fire"),
 (14,"Reincarnated Jinin Akebino",237,"bukijutsu","earth"),
 (15,"Reincarnated Ameyuri Ringo",237,"bukijutsu","lightning"),
 (16,"Reincarnated Pakura",238,"ninjutsu","fire"),
 (17,"Reincarnated Gari",238,"taijutsu","earth"),
 (18,"Reincarnated Hanzo",239,"bukijutsu","water"),
 (19,"Reincarnated Dan Kato",239,"ninjutsu","wind"),
 (20,"Reincarnated Kinkaku",241,"taijutsu","lightning"),
 (21,"Reincarnated Ginkaku",242,"taijutsu","lightning"),
 (1,"Kiba Inuzuka",226,"taijutsu","earth"),
 (2,"Shino Aburame",227,"ninjutsu","earth"),
 (3,"Hinata Hyuga",228,"taijutsu","fire"),
 (4,"Ino Yamanaka",229,"genjutsu","earth"),
 (5,"Choji Akimichi",230,"taijutsu","earth"),
 (6,"Shikamaru Nara",231,"genjutsu","earth"),
 (7,"Sakura Haruno",232,"taijutsu","earth"),
 (8,"Tenten",233,"bukijutsu","fire"),
 (9,"Rock Lee",233,"taijutsu","wind"),
 (10,"Neji Hyuga",234,"taijutsu","fire"),
 (13,"Sai",235,"ninjutsu","earth"),
 (14,"Kankuro",236,"bukijutsu","wind"),
 (15,"Temari",237,"ninjutsu","wind"),
 (16,"Darui",238,"ninjutsu","lightning"),
 (17,"Mifune",239,"bukijutsu","wind"),
 (18,"Kitsuchi",240,"ninjutsu","earth"),
 (20,"Kakashi Hatake",241,"ninjutsu","lightning"),
 (22,"Gaara",244,"ninjutsu","wind"),
 (23,"A, the Fourth Raikage",245,"taijutsu","lightning"),
 (24,"Mei Terumi",245,"ninjutsu","water"),
 (25,"Onoki",246,"ninjutsu","earth"),
 (26,"Tsunade",247,"taijutsu","earth"),
 (30,"Killer Bee",248,"bukijutsu","lightning"),
 (33,"Might Guy",249,"taijutsu","fire"),
 (35,"Naruto Uzumaki",249,"ninjutsu","wind"),
)
def expand_war(state,registry,custom,spawns):
    """Expand the earlier layout or a fresh install without replacing rooms."""
    import combat,olc,world
    meta=state["country_expansion_v1"]
    if meta.get(WAR_EXPANDED):
        return (state,registry,custom,spawns),False
    rooms=state["rooms"]
    approach=rooms[str(WAR+36)]
    if str(OBITO_ROOM) in rooms:
        raise ValueError("Obito room occupied")
    d=next((d for d in CARDINAL if d not in approach["exits"]),None)
    if not d:
        raise ValueError("No free exit for Obito arena")
    room=world.Room(OBITO_ROOM,"Fourth Shinobi War Battlefield - Obito's Battlefield",
                    "Masked Obito Uchiha stands among the ruins, apart from the main battle.",
                    sector="field",flags=["no_wander"])
    room.exits[world.OPPOSITE_DIRECTION[d]]=WAR+36
    rooms[str(OBITO_ROOM)]=asdict(room)
    approach["exits"][d]=OBITO_ROOM
    group=meta["groups"]["mainland"]
    group["allowed"]=sorted(set(group["allowed"])|{OBITO_ROOM})
    def add(v,place,name,level,cls,element,patrol=(),balance=None,loot=None):
        t=combat.default_template(v,name)
        t.update(level=level,auto_balance=True,respawns=True,ryo_reward=level*2,gold=level*2,
                 primary_class=cls,leveling_element=element,leveling_spawn_room=place,
                 roadside_patrol_vnums=list(patrol),act_flags=["Npc","Wander" if patrol else "Sentinel"])
        if balance:
            t["leveling_balance"]=balance
        if loot:
            t["mob_programs"]=[{"trigger":"death","action":"drop_chance","args":f"5 {loot}"}]
        for table in (state.setdefault("mobs",{}),custom.setdefault("mobs",{})):
            if str(v) in table:
                raise ValueError(f"War mob occupied {v}")
            table[str(v)]=deepcopy(t)
        p=f"mob:{v}:{place}"
        if p in spawns.setdefault("points",{}):
            raise ValueError(f"War spawn occupied {p}")
        spawns["points"][p]={"kind":"mob","vnum":v,"room_vnum":place,"total_cap":1,"per_period_cap":1}
    # Five allied combatants on top of the existing five Edo Tensei
    # opponents in each of the 36 ordinary battlefield rooms.
    for i,(_,_,_,_,section) in enumerate(WAR_SCENES):
        if section not in ("front","middle","kage"):
            continue
        place=WAR+i
        original=state["mobs"][str(WAR+i*5)]
        patrol=original["roadside_patrol_vnums"]
        for k,(name,cls,element) in enumerate(ALLIED):
            add(25601+i*5+k,place,name,original["level"],cls,element,patrol)
    for i,(place,name,level,cls,element) in enumerate(ADDITIONAL_NAMED):
        add(25801+i,WAR+place,name,level,cls,element,balance=(165,115,105))
    obj=olc.default_object(OBITO_RELIC,"Obito's War Mask")
    obj.update(item_type="armor",wear_loc="head",level=248,rarity="rare",
               extra_flags=["AutoBalance"],cost=49600,stat_bonuses={"dexterity":5,"max_chakra":200},
               description="A rare mask worn by Obito during the war.")
    for table in (state.setdefault("items",{}),custom.setdefault("items",{})):
        if str(OBITO_RELIC) in table:
            raise ValueError("Obito relic occupied")
        table[str(OBITO_RELIC)]=deepcopy(obj)
    add(OBITO_MOB,OBITO_ROOM,"Obito Uchiha",248,"ninjutsu","fire",
        balance=(250,145,115),loot=OBITO_RELIC)
    meta[WAR_EXPANDED]=True
    return (state,registry,custom,spawns),True

def install_once():
    import storage,shutil,tempfile
    from pathlib import Path
    output,changed=plan(storage.load_world_state(),storage.load_areas(),storage.load_custom_templates(),storage.load_spawn_points())
    if not changed:
        return False
    root=Path(storage.DATA_DIR)
    backup=Path(tempfile.mkdtemp(prefix="before-mainland-high-level-",dir=root))
    names=("world_state.json","areas.json","templates.json","spawn_points.json")
    for name in names:
        if (root/name).exists():
            shutil.copy2(root/name,backup/name)
    try:
        storage.save_areas(output[1])
        storage.save_custom_templates(output[2])
        storage.save_spawn_points(output[3])
        storage.save_world_state(output[0])
    except BaseException:
        for name in names:
            if (backup/name).exists():
                shutil.copy2(backup/name,root/name)
            else:
                (root/name).unlink(missing_ok=True)
        raise
    print("[Mainland] Two high-level leveling areas installed.")
    return True
