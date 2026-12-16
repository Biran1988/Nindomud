"""Regional temples: independent crystals, patrols, bosses and saved-world migration."""
from collections import deque
from copy import deepcopy
from dataclasses import asdict

# Country base, theme, outdoor biome, architecture, mini-boss, bosses, rare relics.
REGIONS = {
    32501: ("Grass","forest","bamboo screens and moss-covered stone","Hibari","Master Takeo","Abbess Midori","Takeo's Bamboo Sash","Midori's Jade Beads"),
    33001: ("Fire","forest","red torii, cedar beams and sacred braziers","Sora","Asuma Sarutobi","Chiriku","Asuma's Fire Kanji Sash","Chiriku's Sacred Prayer Beads"),
    33501: ("Wind","desert","sandstone arches and whistling prayer banners","Hayate of the Dunes","Master Kazan","Priestess Sunae","Kazan's Sandstorm Sash","Sunae's Wind Chimes"),
    34001: ("Lightning","mountain","bronze lightning rods and cloud-wrapped granite","Raiden","Master Arashi","Abbot Kaminari","Arashi's Thunder Sash","Kaminari's Storm Beads"),
    34501: ("Earth","mountain","basalt pillars and carved mountain reliefs","Iwao","Master Ganseki","Abbess Tsuchi","Ganseki's Stone Sash","Tsuchi's Obsidian Beads"),
    35001: ("Rain","swamp","rain chains, slate roofs and dripping lanterns","Shigure","Master Amekiri","Priestess Hisame","Amekiri's Rain Sash","Hisame's Silver Rain Beads"),
    35501: ("Waterfall","river","cascading water, misted bridges and polished slate","Takio","Master Shibuki","Abbess Mizue","Shibuki's Cascade Sash","Mizue's Waterfall Beads"),
    36001: ("Whirlpool","ocean","spiral carvings, sea-worn stone and sealing banners","Uzuha","Master Shion","Priestess Nagisa","Shion's Spiral Sash","Nagisa's Tidal Beads"),
    36501: ("Sound","forest","hollow wooden columns and resonant bronze bells","Otoha","Master Hibiki","Abbot Kanade","Hibiki's Resonance Sash","Kanade's Bell Beads"),
    37001: ("Frost","mountain","frosted pine, ice-rimmed eaves and snow lanterns","Fuyuki","Master Yukimori","Abbess Setsuna","Yukimori's Frost Sash","Setsuna's Ice Beads"),
    37501: ("Hot Water","plains","steaming mineral channels and warm volcanic stone","Yunagi","Master Onsenji","Priestess Yuzuki","Onsenji's Steam Sash","Yuzuki's Thermal Beads"),
    38001: ("Mist","swamp","fog-shrouded bridges and dark lacquered screens","Kirito of the Mist","Master Kasumi","Abbot Kiriha","Kasumi's Mist Sash","Kiriha's Pearl Beads"),
    38501: ("Moon","mountain","silver tiles, crescent gates and moonstone lanterns","Tsukio","Master Getsurin","Abbess Mikazuki","Getsurin's Moon Sash","Mikazuki's Lunar Beads"),
    14501: ("River","river","reed mats, river-polished pillars and water wheels","Kawato","Master Ryusui","Abbess Minase","Ryusui's River Sash","Minase's Agate Beads"),
    15501: ("Bird","plains","feathered standards and open-air bell towers","Tsubasa","Master Hayanagi","Priestess Kotori","Hayanagi's Feather Sash","Kotori's Sky Beads"),
}
ELEMENTS = ("fire","wind","earth","water","lightning")
CLASSES = ("ninjutsu","taijutsu","bukijutsu","genjutsu","ninjutsu")
# Each regional champion favors a nature and fighting style suited to the land.
CHAMPIONS = {
    "Grass": ("earth","wind","taijutsu","ninjutsu"),
    "Fire": ("wind","earth","bukijutsu","taijutsu"),
    "Wind": ("wind","earth","ninjutsu","bukijutsu"),
    "Lightning": ("lightning","lightning","ninjutsu","taijutsu"),
    "Earth": ("earth","earth","taijutsu","ninjutsu"),
    "Rain": ("water","lightning","genjutsu","ninjutsu"),
    "Waterfall": ("water","earth","ninjutsu","taijutsu"),
    "Whirlpool": ("water","wind","ninjutsu","genjutsu"),
    "Sound": ("wind","lightning","genjutsu","bukijutsu"),
    "Frost": ("water","wind","ninjutsu","genjutsu"),
    "Hot Water": ("fire","water","taijutsu","ninjutsu"),
    "Mist": ("water","water","bukijutsu","genjutsu"),
    "Moon": ("wind","lightning","genjutsu","taijutsu"),
    "River": ("water","earth","ninjutsu","bukijutsu"),
    "Bird": ("wind","lightning","taijutsu","ninjutsu"),
}
MARKER = "regional_temples_15_588"
OUTSIDE = (0,1,2,3,4,5,6,7,21,22)
INSIDE = (9,10,11,12,13,14,16,19,20)
GUARD, ENTRY, MINI, BOSS_A, BOSS_B = 8,9,15,17,18
INTERIOR = (*INSIDE,MINI,BOSS_A,BOSS_B)
ROOMS = (
    ("Approach","The country road lies east. A narrow path leads west."),
    ("Lantern Trail","Lanterns light the westward trail."),
    ("Pilgrim Trail","The path bends north toward the temple."),
    ("Northbound Pilgrim Path","Stone steps climb north to the training field."),
    ("Training Field","Shinobi drill in the wide open court."),
    ("Western Sparring Ground","Sparring partners practice their forms."),
    ("Eastern Practice Yard","Targets and practice weapons line the yard."),
    ("Outer Shrine Steps","The stairway rises north toward sealed temple doors."),
    ("Sealed Entrance","An immortal guardian watches the doors. The guard takes one of each local elemental crystal for every passage north."),
    ("Entrance Hall","The sealed doors lie south. Visitors may leave freely."),
    ("Hall of Offerings","Offerings surround the central altar."),
    ("Inner Courtyard","Veteran shinobi train around the courtyard."),
    ("Archive Hall","Old scrolls and records fill the shelves."),
    ("Meditation Hall","Silent monks practice chakra control."),
    ("Sacred Corridor","A sacred passage leads to the upper sanctuary."),
    ("Trial Chamber","A powerful young shinobi waits alone."),
    ("Upper Sanctuary","Two separate sanctums open east and west."),
    ("Western Sanctum","A legendary guardian waits at the western altar."),
    ("Eastern Sanctum","A revered guardian meditates at the eastern altar."),
    ("Monk Barracks","Elite shinobi rest between training sessions."),
    ("Scripture Hall","Senior shinobi study sacred techniques."),
    ("Training Grove","A small grove shelters outdoor training drills."),
    ("Outer Shrine","An outdoor altar overlooks the practice yard."),
)
EDGES = (
    (0,"west",1),(1,"west",2),(2,"north",3),(3,"north",4),
    (4,"west",5),(4,"east",6),(4,"north",7),(7,"north",8),
    (5,"north",21),(6,"north",22),(8,"north",9),(9,"north",10),
    (10,"north",11),(10,"west",19),(10,"east",20),
    (11,"west",12),(11,"east",13),(11,"north",14),
    (14,"west",15),(14,"north",16),(16,"west",17),(16,"east",18),
)

def start(first):
    return first + (850 if first in (14501,15501) else 375)

def crystal_names(first):
    return tuple(f"A {REGIONS[first][0]} Temple {e.capitalize()} Crystal" for e in ELEMENTS)

def region_at(vnum):
    import world
    if vnum is None:
        return None
    room=world.WORLD.get(vnum)
    if not room or not any(f in room.flags for f in ("temple_interior","temple_exterior","temple_gate")):
        return None
    return next((f for f in REGIONS if start(f)<=vnum<start(f)+len(ROOMS)),None)

def crossing(origin,dest):
    first=region_at(origin)
    if first is not None and {origin,dest}=={start(first)+GUARD,start(first)+ENTRY}:
        return first
    return None

def entering(origin,dest):
    first=crossing(origin,dest)
    return first is not None and dest==start(first)+ENTRY

def denial(session,destination):
    first=region_at(destination)
    if first is None:
        return ""
    base=start(first)
    if destination-base not in INTERIOR:
        return ""
    player=session.player
    origin=player.room_vnum
    if region_at(origin)==first and origin-base in INTERIOR:
        return ""
    if origin!=base+GUARD or destination!=base+ENTRY:
        return "The sacred temple can only be entered through its guarded entrance."
    carried={str(i).casefold() for i in player.inventory}
    missing=[n for n in crystal_names(first) if n.casefold() not in carried]
    if missing:
        return f"The {REGIONS[first][0]} Temple Guard bars your way. Missing: "+", ".join(missing)+"."
    return ""

def pass_gate(session, origin, dest):
    """Collect payment only after all other walking checks have passed."""
    first = crossing(origin, dest)
    if first is None:
        return True
    if dest == start(first) + ENTRY:
        import inventory, village_diplomacy
        if village_diplomacy.staff(session):
            return True
        player = session.player
        positions = {str(item).casefold(): i for i, item in enumerate(player.inventory)}
        needed = [name.casefold() for name in crystal_names(first)]
        if any(key not in positions for key in needed):
            session.send(denial(session, dest))
            return False
        for index in sorted((positions[key] for key in needed), reverse=True):
            inventory.remove_carried_at(player, index)
        session.send(f"&YThe {REGIONS[first][0]} Temple Guard takes your five crystals and ushers you inside. The doors close behind you.&x")
    else:
        session.send("&YThe sacred doors open just long enough for you to leave, then close behind you.&x")

    return True

def plan(state,registry,custom,spawns):
    """Stage a fully checked merge; never overwrite occupied VNUMs."""
    import combat, olc, kage
    from world import Room, OPPOSITE_DIRECTION
    state,registry,custom,spawns=map(deepcopy,(state,registry,custom,spawns))
    meta=state.get("country_expansion_v1")
    if not meta or meta.get(MARKER):
        return (state,registry,custom,spawns),False
    rooms=state["rooms"]
    mobs=state.setdefault("mobs",{})
    items=state.setdefault("items",{})
    cm=custom.setdefault("mobs",{})
    ci=custom.setdefault("items",{})
    points=spawns.setdefault("points",{})
    cap=kage.RANK_LEVEL_CAPS["chunin"]
    mid=(35+cap)//2
    def link(a,d,b):
        rev=OPPOSITE_DIRECTION[d]
        if d in rooms[str(a)]["exits"] or rev in rooms[str(b)]["exits"]:
            raise ValueError(f"Occupied temple exit: {a}:{d}")
        rooms[str(a)]["exits"][d]=b
        rooms[str(b)]["exits"][rev]=a
    for first,(title,biome,motif,mini,boss_a,boss_b,relic_a,relic_b) in REGIONS.items():
        base=start(first)
        anchor=first if first in (14501,15501) else first+5
        if str(anchor) not in rooms:
            raise ValueError(f"Missing {title} country road at {anchor}")
        area=next((a for a in registry.values() if a["vnum_start"]<=base and base+124<=a["vnum_end"]),None)
        if area is None:
            raise ValueError(f"No reservation for {title} temple")
        area["prototype"]=False
        area["prototype_owner"]=""
        for i,(label,detail) in enumerate(ROOMS):
            v=base+i
            if str(v) in rooms:
                raise ValueError(f"Occupied temple room {v}")
            indoor=i in INTERIOR
            flag="temple_gate" if i==GUARD else "temple_interior" if indoor else "temple_exterior"
            flags=[flag]+(["biome_"+biome] if not indoor else [])
            if i in (GUARD,MINI,BOSS_A,BOSS_B):
                flags.append("no_wander")
            name=f"{title} Temple - {label}"
            if i in (MINI,BOSS_A,BOSS_B):
                name+=" of "+{MINI:mini,BOSS_A:boss_a,BOSS_B:boss_b}[i]
            rooms[str(v)]=asdict(Room(v,name,f"{motif.capitalize()} surround you. {detail}",
                                      sector="inside" if indoor else "field",flags=flags))
        link(anchor,"west",base)
        for a,d,b in EDGES:
            link(base+a,d,base+b)
        rooms[str(anchor)]["description"]+=f" A trail leads west to the {title} Temple."
        key=str(first)
        group=meta.get("groups",{}).get(key)
        if group is not None:
            group["allowed"]=sorted(set(group["allowed"])|set(range(base,base+len(ROOMS))))
            group["targets"][str(base)]=f"{title} Temple"
            meta["signs"][str(anchor)]=key
        def item(offset,name,**fields):
            v=base+offset
            if str(v) in items or str(v) in ci:
                raise ValueError(f"Occupied temple object {v}")
            t=olc.default_object(v,name)
            t.update(fields)
            items[str(v)]=t
            ci[str(v)]=deepcopy(t)
            return v
        crystals=[item(i,name,item_type="material",cost=0,
                       description=f"A consecrated {e} crystal bearing the {title} Temple seal.")
                  for i,(name,e) in enumerate(zip(crystal_names(first),ELEMENTS))]
        ra=item(5,relic_a,item_type="armor",wear_loc="waist",rarity="rare",level=cap,
                cost=3000,stat_bonuses={"damroll":8,"max_chakra":60},
                description=("The Fire Country kanji sash worn by Asuma." if title=="Fire" else f"A sacred sash worn by {boss_a}."))
        rb=item(6,relic_b,item_type="armor",wear_loc="neck",rarity="rare",level=cap,
                cost=3000,stat_bonuses={"wisdom":3,"max_chakra":100},
                description=f"The sacred prayer relic carried by {boss_b}.")
        next_mob=0
        def mob(place,name,level,**fields):
            nonlocal next_mob
            v=base+next_mob
            next_mob+=1
            if str(v) in mobs or str(v) in cm or v>=base+125:
                raise ValueError(f"Occupied temple mob {v}")
            t=combat.default_template(v,name)
            t.update(level=level,ryo_reward=max(1,level*2),gold=max(1,level*2),
                     temple_spawn_room=base+place,description=f"{name.capitalize()} guards the traditions of the {title} Temple.")
            t.update(fields)
            mobs[str(v)]=t
            cm[str(v)]=deepcopy(t)
            p=f"mob:{v}:{base+place}"
            if p in points:
                raise ValueError(f"Occupied temple spawn {p}")
            points[p]={"kind":"mob","vnum":v,"room_vnum":base+place,"total_cap":1,"per_period_cap":1}
        out_patrol=[base+i for i in OUTSIDE]
        in_patrol=[base+i for i in INSIDE]
        for j,place in enumerate(OUTSIDE):
            level=min(mid-1,35+round(j*(mid-1-35)/max(1,len(OUTSIDE)-1)))
            for i,e in enumerate(ELEMENTS):
                mob(place,f"a {title} Temple {e} shinobi",level,
                    primary_class=CLASSES[i],temple_element=e,
                    act_flags=["Npc","Wander"],roadside_patrol_vnums=out_patrol,
                    mob_programs=[{"trigger":"death","action":"drop_chance","args":f"10 {crystals[i]}"}])
        named=("Kitane","Nauma","Tou","Seito") if title=="Fire" else (
            f"{title} Scrollkeeper",f"{title} Meditation Master",f"{title} Sword Instructor",f"{title} Scripture Keeper")
        named_at=dict(zip((12,13,19,20),named))
        for j,place in enumerate(INSIDE):
            level=min(cap-2,mid+round(j*(cap-2-mid)/max(1,len(INSIDE)-1)))
            for i,e in enumerate(ELEMENTS):
                name=named_at[place] if i==0 and place in named_at else f"a {title} Temple elite {e} shinobi"
                mob(place,name,level,primary_class=CLASSES[i],temple_element=e,
                    act_flags=["Npc","Wander"],roadside_patrol_vnums=in_patrol)
        mob(GUARD,f"the {title} Temple Guard",cap,act_flags=["Npc","Sentinel","Immortal"],
            auto_balance=False,hit_dice="1d1+999999",damage_dice="0d1+0",ryo_reward=0,gold=0)
        element_a,element_b,class_a,class_b=CHAMPIONS[title]
        mob(MINI,mini,min(cap-5,mid+5),primary_class="ninjutsu",temple_element=element_a,
            temple_balance=(120,110,105),act_flags=["Npc","Sentinel"])
        for place,name,cls,element,relic in ((BOSS_A,boss_a,class_a,element_a,ra),(BOSS_B,boss_b,class_b,element_b,rb)):
            mob(place,name,cap,primary_class=cls,temple_element=element,
                temple_balance=(250,145,115),act_flags=["Npc","Sentinel"],
                mob_programs=[{"trigger":"death","action":"drop_chance","args":f"5 {relic}"}])
        seen={base}
        q=deque([base])
        while q:
            v=q.popleft()
            for d,dest in rooms[str(v)]["exits"].items():
                if rooms[str(dest)]["exits"].get(OPPOSITE_DIRECTION[d])!=v:
                    raise ValueError(f"Broken {title} temple exit {v}:{d}")
                if base<=dest<base+len(ROOMS) and dest not in seen:
                    seen.add(dest)
                    q.append(dest)
        if len(seen)!=len(ROOMS):
            raise ValueError(f"Disconnected {title} temple")
    meta[MARKER]=True
    return (state,registry,custom,spawns),True

def install_once():
    import storage
    from pathlib import Path
    import shutil,tempfile
    output,changed=plan(storage.load_world_state(),storage.load_areas(),
                        storage.load_custom_templates(),storage.load_spawn_points())
    if not changed:
        return False
    root=Path(storage.DATA_DIR)
    backup=Path(tempfile.mkdtemp(prefix="before-regional-temples-",dir=root))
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
    print("[Temples] Installed regional temple areas with live spawns and crystal gates.")
    return True
