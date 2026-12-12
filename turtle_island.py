"""Ocean-only Turtle Island: a coordinate-checked level 201–225 wilderness."""
from collections import deque
from copy import deepcopy
from dataclasses import asdict
import math
import time

BASE=27601
HARBOR=BASE
COUNT=65
PORT_NAME="Turtle Island Harbor"
MARKER="turtle_island_15_600"
AGGRESSION_MARKER="turtle_island_aggression_15_601"
# Each region occupies its own band of the map. A single north-south
# spine connects them, and each branch terminates at a distinct coordinate.
# No automatic links between adjacent branches: forest walls/cliffs can
# separate physically adjacent rooms. Every link has its real reverse.
REGIONS=(
 ("Shoreline",201,205,8,
  ("Harbor","Sandy Landing","Tidal Pools","Shell Beach","Saltwater Inlet","Rocky Shore","Coastal Path","Giant Squid Cove"),
  ("a giant coastal crab","a giant crocodile","a giant sea serpent","a giant shore bird","a giant monitor lizard","a giant scorpion")),
 ("Tropical Wilderness",206,210,15,
  ("Jungle Entrance","Bamboo Trail","Broadleaf Grove","Vine-Covered Path","Wildflower Clearing","Fern Hollow","Canopy Clearing","Muddy Track","Tropical Stream","Fallen Tree","Dense Thicket","Hanging Vines","Orchid Grove","Jungle Ridge","Giant Gorilla Clearing"),
  ("a giant jungle serpent","a giant jungle bird","a giant wild boar","a giant scorpion","a giant centipede","a giant gorilla")),
 ("Giant Animal Territory",211,215,15,
  ("Animal Trail","Crushed Trees","Gorilla Territory","Hippo Pool","Armadillo Burrow","Snake Den","Crocodile Bank","Giant Tracks","Trampled Clearing","Jungle Basin","Rough Meadow","Rocky Den","Wildlife Crossing","Animal Ridge","Thick Canopy"),
  ("a giant gorilla","a giant hippopotamus","a giant armadillo","a giant serpent","a giant crocodile","a giant centipede")),
 ("Mountain Jungle",216,220,12,
  ("Mountain Footpath","Rocky Ascent","Mossy Ledge","Steep Forest","Clouded Ridge","Mountain Stream","High Canopy","Rock Shelter","Jungle Pass","Windy Overlook","Stone Stair","Training Approach"),
  ("a giant mountain ape","a giant jungle bird","a giant armored lizard","a giant serpent","a giant scorpion","a giant mountain boar")),
 ("Falls of Truth",221,224,8,
  ("Waterfall Approach","Misty Trail","Still Pool","Rocky Bank","Cascade Ledge","Waterfall Clearing","Reflection Pool","Falls of Truth"),
  ("a Cloud training shinobi","a giant river serpent","a Cloud swordsman","a giant river crocodile","a Cloud taijutsu trainer","a giant water monitor")),
 ("Sacred Training Grounds",224,225,7,
  ("Training Entrance","Ancient Pillars","Chakra Practice Yard","Stone Training Ring","Elite Training Ground","Quiet Clearing","Killer Bee's Training Arena"),
  ("a Cloud sword instructor","a Cloud training shinobi","a Cloud elite swordsman","a Cloud taijutsu veteran","a Cloud lightning specialist","a Cloud training guard")),
)
# Every section's last special room is accessible from a real adjacent
# spine room; positions are chosen by the generator, not arbitrary exits.
SPECIAL={7:("Giant Squid",210,"taijutsu","water",(250,145,110),"Giant Squid Tentacle","armor","waist","",{"strength":5,"max_health":220},True),
         22:("Giant Gorilla",215,"taijutsu","earth",(275,150,115),"Giant Gorilla Fang","armor","neck","",{"strength":6,"max_health":250},True),
         57:("Dark Reflection",224,"genjutsu","water",(225,140,120),"Mirror of Truth","armor","neck","",{"wisdom":6,"max_chakra":250},False),
         64:("Killer Bee",225,"bukijutsu","lightning",(375,160,125),"Killer Bee's Training Blade","weapon","wielded","sword",{"hitroll":16,"damroll":24,"max_stamina":250},False)}
# The original proposed reflection is a shared NPC in this first rollout.
# A personalized instance and Jinchuriki-specific rewards can be added later.
RADIUS=240.0
PERIOD=7200.0

def position(port,now=None):
    """Return the current coordinates without mutating the stored center."""
    phase=(time.time() if now is None else now)*2*math.pi/PERIOD
    return (port["center_x"]+RADIUS*math.cos(phase),
            port["center_z"]+RADIUS*math.sin(phase))

def add_port(entries):
    entries=deepcopy(entries)
    found=next((p for p in entries if p["name"].casefold()==PORT_NAME.casefold()),None)
    if found:
        if found["room_vnum"]!=HARBOR or not found.get("moving_turtle"):
            raise ValueError("Turtle Island port name already occupied")
        return entries,False
    if any(p["room_vnum"]==HARBOR for p in entries):
        raise ValueError("Turtle Island harbor already registered under another name")
    # Prefer northeast open ocean; keep the entire orbit clear of other ports.
    options=((x,z) for x in range(16000,7999,-500) for z in range(15500,7999,-500))
    choice=next(((x,z) for x,z in options if all(math.hypot(x-p["x"],z-p["z"])>RADIUS+500 for p in entries)),None)
    if not choice:
        raise ValueError("No clear ocean coordinates for Turtle Island")
    x,z=choice
    entries.append({"name":PORT_NAME,"room_vnum":HARBOR,"x":x,"z":z,
                    "center_x":x,"center_z":z,"moving_turtle":True})
    return entries,True

def layout():
    """Build a geographically consistent branching island map.

    Returns index->(x,y), explicit edges, and region indices. All regions
    are independent rows on a long north-south trail. Side trails are
    dead ends or branches with two rooms, not overlapping parallel maps.
    """
    coords={}
    edges=[]
    groups=[]
    next_id=0
    prev=None
    y=0
    for region,lo,hi,count,names,mobs in REGIONS:
        # Keep last room as a distinct terminal on the final spine cell.
        spine=(count+2)//3
        ids=[]
        first=next_id
        spine_ids=[]
        for row in range(spine):
            idx=next_id
            next_id+=1
            coords[idx]=(0,y+row)
            spine_ids.append(idx)
            ids.append(idx)
            if prev is not None:
                edges.append((prev,"north",idx))
            prev=idx
        remaining=count-spine
        for row,sp in enumerate(spine_ids):
            for direction,x in (("west",-1),("east",1)):
                if remaining<=0:
                    break
                # Reserve the final non-spine index for the terminal.
                idx=next_id
                next_id+=1
                coords[idx]=(x,y+row)
                edges.append((sp,direction,idx))
                ids.append(idx)
                remaining-=1
        if remaining:
            raise ValueError("Island region capacity exceeded")
        groups.append(ids)
        y+=spine
    if next_id!=COUNT or len(set(coords.values()))!=COUNT:
        raise ValueError("Overlapping island geometry")
    # Explicitly check that all edges represent one real compass step.
    delta={"north":(0,1),"south":(0,-1),"east":(1,0),"west":(-1,0)}
    for a,d,b in edges:
        dx,dy=delta[d]
        if (coords[a][0]+dx,coords[a][1]+dy)!=coords[b]:
            raise ValueError("Impossible island path")
    return coords,edges,groups

def plan(state,registry,custom,spawns):
    import world,combat,olc
    state,registry,custom,spawns=map(deepcopy,(state,registry,custom,spawns))
    meta=state.get("country_expansion_v1")
    if not meta:
        return (state,registry,custom,spawns),False
    if meta.get(MARKER):
        if meta.get(AGGRESSION_MARKER):
            return (state,registry,custom,spawns),False
        for table in (state.get("mobs",{}),custom.get("mobs",{})):
            for key,template in table.items():
                v=int(key)
                if (27801<=v<27801+COUNT*6 or 28301<=v<28301+len(SPECIAL)) and BASE<=template.get("leveling_spawn_room",0)<BASE+COUNT:
                    flags=template.setdefault("act_flags",[])
                    if "aggressive_everyone" not in flags:
                        flags.append("aggressive_everyone")
        meta[AGGRESSION_MARKER]=True
        return (state,registry,custom,spawns),True
    area=next((a for a in registry.values() if (a.get("vnum_start"),a.get("vnum_end"))==(20501,30500)),None)
    if area is None:
        raise ValueError("Mainland reservation missing")
    area["prototype"]=False
    coords,edges,groups=layout()
    rooms=state["rooms"]
    for i,((title,lo,hi,count,names,mobnames),ids) in enumerate(zip(REGIONS,groups)):
        for j,idx in enumerate(ids):
            v=BASE+idx
            if str(v) in rooms:
                raise ValueError(f"Turtle Island room occupied {v}")
            safe=idx==0 or idx==56
            flags=["no_wander"] if safe or idx in SPECIAL else []
            if safe:
                flags.append("safe")
            desc=f"{names[j]} lies on the living shell of Genbu. "
            desc+=("A sheltered berth offers boat access; BOAT LOCATE reports Turtle Island's current position." if idx==0
                   else "The waterfall's surface reflects a quiet, unfamiliar face." if idx==57
                   else "Massive roots, tropical foliage and the distant ocean surround the trail." if i<4
                   else "Water rushes past smooth stones and ancient training grounds.")
            if idx in SPECIAL:
                desc+=f" {SPECIAL[idx][0]} waits here."
            room=world.Room(v,f"Turtle Island - {names[j]}",desc,sector="field",
                            biome="forest" if 0<i<4 else "none",safe=safe,flags=flags)
            rooms[str(v)]=asdict(room)
    for a,d,b in edges:
        aa,bb=rooms[str(BASE+a)],rooms[str(BASE+b)]
        rev=world.OPPOSITE_DIRECTION[d]
        if d in aa["exits"] or rev in bb["exits"]:
            raise ValueError("Island exit collision")
        aa["exits"][d]=BASE+b
        bb["exits"][rev]=BASE+a
    seen={HARBOR};q=deque(seen)
    while q:
        v=q.popleft()
        for d,dest in rooms[str(v)]["exits"].items():
            if not BASE<=dest<BASE+COUNT or rooms[str(dest)]["exits"].get(world.OPPOSITE_DIRECTION[d])!=v:
                raise ValueError("Invalid island connection")
            if dest not in seen:
                seen.add(dest);q.append(dest)
    if len(seen)!=COUNT:
        raise ValueError("Disconnected island")
    def insert(kind,v,t):
        for table in (state.setdefault(kind,{}),custom.setdefault(kind,{})):
            if str(v) in table:
                raise ValueError(f"Turtle Island {kind} occupied {v}")
            table[str(v)]=deepcopy(t)
    def mob(v,idx,name,level,cls,element,animal=False,patrol=(),balance=None,loot=None):
        t=combat.default_template(v,name)
        t.update(level=level,auto_balance=True,respawns=True,ryo_reward=level*2,gold=level*2,
                 primary_class=cls,leveling_element=element,leveling_animal=animal,
                 leveling_spawn_room=BASE+idx,roadside_patrol_vnums=[BASE+i for i in patrol],
                 act_flags=["Npc","Wander" if patrol else "Sentinel","aggressive_everyone"])
        if balance:
            t["leveling_balance"]=balance
        if loot:
            t["mob_programs"]=[{"trigger":"death","action":"drop_chance","args":f"5 {loot}"}]
        insert("mobs",v,t)
        key=f"mob:{v}:{BASE+idx}"
        points=spawns.setdefault("points",{})
        if key in points:
            raise ValueError(f"Turtle Island spawn occupied {key}")
        points[key]={"kind":"mob","vnum":v,"room_vnum":BASE+idx,"total_cap":1,"per_period_cap":1}
    for i,((title,lo,hi,count,names,mobnames),ids) in enumerate(zip(REGIONS,groups)):
        patrol=[idx for idx in ids if idx not in SPECIAL and idx not in (0,56)]
        for j,idx in enumerate(patrol):
            level=lo+round((hi-lo)*j/max(1,len(patrol)-1))
            for k,name in enumerate(mobnames):
                animal="giant" in name
                cls=("taijutsu","ninjutsu","bukijutsu","taijutsu","ninjutsu","bukijutsu")[k]
                mob(27801+idx*6+k,idx,name,level,cls,"lightning",animal,patrol,
                    (130,120,100) if animal else None)
    for j,(idx,(name,level,cls,element,balance,relic,kind,slot,weapon,bonus,animal)) in enumerate(SPECIAL.items()):
        item=olc.default_object(28351+j,relic)
        item.update(item_type=kind,wear_loc=slot,weapon_type=weapon,level=level,
                    rarity="rare",extra_flags=["AutoBalance"],cost=level*200,stat_bonuses=bonus,
                    description="A rare trophy from Turtle Island.")
        insert("items",28351+j,item)
        mob(28301+j,idx,name,level,cls,element,animal,balance=balance,loot=28351+j)
    meta[MARKER]=True
    meta[AGGRESSION_MARKER]=True
    meta["turtle_island_coordinates"]={str(BASE+i):list(xy) for i,xy in coords.items()}
    return (state,registry,custom,spawns),True

def install_once():
    import storage,water_travel,shutil,tempfile
    from pathlib import Path
    output,changed=plan(storage.load_world_state(),storage.load_areas(),storage.load_custom_templates(),storage.load_spawn_points())
    if not output[0].get("country_expansion_v1",{}).get(MARKER):
        return False
    ports,port_changed=add_port(water_travel.ports())
    if not changed and not port_changed:
        return False
    root=Path(storage.DATA_DIR)
    backup=Path(tempfile.mkdtemp(prefix="before-turtle-island-",dir=root))
    names=("world_state.json","areas.json","templates.json","spawn_points.json","ocean_ports.json")
    for name in names:
        if (root/name).exists():
            shutil.copy2(root/name,backup/name)
    try:
        if changed:
            storage.save_areas(output[1])
            storage.save_custom_templates(output[2])
            storage.save_spawn_points(output[3])
            storage.save_world_state(output[0])
        if port_changed:
            water_travel.save_ports(ports)
    except BaseException:
        for name in names:
            if (backup/name).exists():
                shutil.copy2(backup/name,root/name)
            else:
                (root/name).unlink(missing_ok=True)
        raise
    print("[Ocean] Turtle Island installed.")
    return True
