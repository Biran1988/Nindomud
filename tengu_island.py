"""Mountain of the Tengu: an ocean-only, three-dimensional leveling island."""
from collections import deque
from copy import deepcopy
from dataclasses import asdict
import math

BASE=28401
HARBOR=BASE
COUNT=55
PORT_NAME="Tengu Island Harbor"
MARKER="tengu_island_15_602"
DELTA={"north":(0,1,0),"south":(0,-1,0),"east":(1,0,0),"west":(-1,0,0),"up":(0,0,1),"down":(0,0,-1)}
# Each terrace has a central northbound trail and separate side branches.
# An actual vertical stair connects each terrace to the next. All indices
# map to a unique (x,y,z); touching coordinates never imply an exit.
REGIONS=(
 ("Mountain Foothills",176,180,(
  ("Harbor","A sheltered stone quay lies beneath the mountain. Boats are the only way off the island."),
  ("Weathered Torii","An old torii gate marks the trail into the foothills."),
  ("Mossy Steps","Moss covers uneven steps rising from the coast."),
  ("Cedar Gate","A pair of towering cedars frames the next ascent."),
  ("Rocky Shore","Waves crash against dark rocks below the trail."),
  ("Abandoned Fishing Hut","A battered hut stands beneath a leaning pine."),
  ("Foothill Grove","Fallen branches shelter masked mountain warriors."),
  ("Stone Lantern Path","Weathered lanterns line the narrow track."),
  ("Boulder Clearing","Large boulders form a natural training ground."),
  ("Lower Shrine","A small shrine stands beneath a rock overhang."))),
 ("Forest of Masks",181,185,(
  ("Forest Gate","Red masks hang from the branches of ancient trees."),
  ("Cedar Passage","A narrow path winds between towering cedar trunks."),
  ("Mistbound Grove","Mist obscures the forest floor."),
  ("Feathered Ridge","Dark feathers scatter across a rocky ridge."),
  ("Forest Stair","Stone steps lead up into the cliffs."),
  ("Maskmaker's Shelter","Carved wooden masks cover the walls of a deserted shelter."),
  ("Crow Roost","Dark birds gather among twisted branches."),
  ("Fallen Shrine","A ruined shrine lies beneath moss-covered roots."),
  ("Silent Glade","The wind seems to fall silent in this secluded glade."),
  ("Cedar Training Yard","Wooden practice posts bear deep sword marks."),
  ("Raven Watch","A rocky outcrop overlooks the forest."),
  ("Karasu Tengu's Clearing","A crow-like warrior watches from a solitary clearing."))),
 ("Windswept Cliffs",186,190,(
  ("Cliff Landing","A steep stair emerges above the forest canopy."),
  ("Narrow Ledge","A narrow shelf skirts a steep drop."),
  ("Windcarved Path","Centuries of wind have shaped the stone beneath your feet."),
  ("Suspension Bridge","A weathered rope bridge crosses a narrow chasm."),
  ("High Stair","Ancient steps ascend toward the monastery."),
  ("Stone Overhang","A massive overhang shelters the cliff path."),
  ("Ravine Outlook","The forest and distant sea stretch below."),
  ("Windswept Shelf","Powerful gusts carry loose feathers across the ledge."),
  ("Broken Bridge","A damaged crossing ends at the edge of the ravine."),
  ("Cliff Shrine","Prayer strips flutter against a stone altar."),
  ("Priest's Approach","A trail leads to a secluded cliffside sanctuary."),
  ("High Priest's Sanctuary","The Tengu High Priest stands amidst swirling wind chakra."))),
 ("Tengu Monastery",191,195,(
  ("Monastery Gate","A carved gate marks the entrance to the mountain order."),
  ("Stone Courtyard","Austere stone walls enclose a martial courtyard."),
  ("Prayer Walk","Prayer tablets line a sheltered walkway."),
  ("Upper Courtyard","Elite swordsmen practice in an open courtyard."),
  ("Summit Stair","A steep stair continues toward the sacred summit."),
  ("Meditation Hall","Incense lingers in a quiet meditation hall."),
  ("Blade Hall","Rows of training swords line the walls."),
  ("Feather Archive","Scrolls and feathered ornaments fill an ancient archive."),
  ("Wind Chamber","Air currents spiral around carved stone pillars."),
  ("Monastery Garden","A sparse garden shelters a weathered stone basin."),
  ("Master's Dojo","The polished floor bears the marks of countless duels."),
  ("Sojobo's Hall","Sojobo, the legendary sword master, waits within his secluded hall."))),
 ("Sacred Summit",196,199,(
  ("Summit Landing","The upper stair emerges above the cloud layer."),
  ("Cloud Path","A rocky trail winds through drifting clouds."),
  ("Sacred Gate","An ancient gate opens onto the highest peak."),
  ("Summit Ridge","The mountain drops away on both sides of the ridge."),
  ("Feather Shrine","Black feathers circle a weathered shrine."),
  ("Sky Terrace","A broad terrace overlooks the sea far below."),
  ("Wind Altar","A stone altar vibrates with concentrated wind chakra."),
  ("King's Approach","A narrow trail leads to the highest sanctuary."),
  ("Throne of the Great Daitengu","The Great Daitengu rules from a sanctuary above the clouds."))),
)
# boss indices correspond to the last room in each upper region.
BOSSES={
 21:("Karasu Tengu",185,"taijutsu",(225,145,120),"Black Feather Mantle","armor","about","",{"dexterity":6,"max_stamina":200}),
 33:("Tengu High Priest",190,"ninjutsu",(250,150,120),"Tengu Priest's Fan","weapon","wielded","exotic",{"intelligence":6,"max_chakra":220}),
 45:("Sojobo",195,"bukijutsu",(300,155,125),"Sojobo's Katana","weapon","wielded","sword",{"hitroll":16,"damroll":22}),
 54:("Great Daitengu",200,"bukijutsu",(450,175,130),"Crown of the Daitengu","armor","head","",{"wisdom":8,"max_health":300}),
}
REGULARS=(
 ("a lesser Tengu","taijutsu"),("a Tengu swordsman","bukijutsu"),
 ("a Tengu wind priest","ninjutsu"),("a masked mountain shinobi","ninjutsu"),
 ("a Tengu illusionist","genjutsu"),("a winged Tengu warrior","taijutsu"),
 ("a Tengu blade master","bukijutsu"),("an elder Tengu","ninjutsu"),
)

def layout():
    coords,edges,groups={},[],[]
    offset=0
    previous=None
    # The next terrace begins immediately above the last central cell
    # of the previous terrace. No north/up coordinate ambiguity.
    y=0
    for z,(_,lo,hi,scenes) in enumerate(REGIONS):
        count=len(scenes)
        spine=4 if count in (9,10) else 5
        ids=list(range(offset,offset+count))
        for j in range(spine):
            v=offset+j
            coords[v]=(0,y+j,z)
            if j:
                edges.append((v-1,"north",v))
            elif previous is not None:
                edges.append((previous,"up",v))
        previous=offset+spine-1
        remaining=count-spine
        # Place the last named room at the far end of a side branch,
        # while all ordinary rooms remain traversable without boss gates.
        branches=[(j,d,x) for j in range(spine) for d,x in (("west",-1),("east",1))]
        for j,(row,d,x) in enumerate(branches[:remaining]):
            v=offset+spine+j
            coords[v]=(x,y+row,z)
            edges.append((offset+row,d,v))
        if len(branches)<remaining:
            raise ValueError("Tengu terrace exceeds branch capacity")
        groups.append(ids)
        offset+=count
        y+=spine-1
    if offset!=COUNT or len(set(coords.values()))!=COUNT:
        raise ValueError("Overlapping Tengu Island rooms")
    for a,d,b in edges:
        if tuple(x+dx for x,dx in zip(coords[a],DELTA[d]))!=coords[b]:
            raise ValueError("Impossible Tengu Island compass step")
    return coords,edges,groups

def add_port(entries):
    entries=deepcopy(entries)
    found=next((p for p in entries if p["name"].casefold()==PORT_NAME.casefold()),None)
    if found:
        if found["room_vnum"]!=HARBOR or found.get("moving_turtle"):
            raise ValueError("Tengu Island port name already occupied")
        return entries,False
    if any(p["room_vnum"]==HARBOR for p in entries):
        raise ValueError("Tengu harbor room already registered")
    # Fixed western ocean location, separated from other harbors and
    # the entire orbit of the moving Turtle Island.
    options=((x,z) for x in range(4000,10000,500) for z in range(14500,7500,-500))
    def clear(x,z):
        return all(math.hypot(x-p.get("center_x",p["x"]),z-p.get("center_z",p["z"]))>
                   (1000 if p.get("moving_turtle") else 750) for p in entries)
    choice=next(((x,z) for x,z in options if clear(x,z)),None)
    if not choice:
        raise ValueError("No free ocean coordinates for Tengu Island")
    x,z=choice
    entries.append({"name":PORT_NAME,"room_vnum":HARBOR,"x":x,"z":z})
    return entries,True

def plan(state,registry,custom,spawns):
    import world,combat,olc
    state,registry,custom,spawns=map(deepcopy,(state,registry,custom,spawns))
    meta=state.get("country_expansion_v1")
    if not meta:
        return (state,registry,custom,spawns),False
    area=next((a for a in registry.values() if (a.get("vnum_start"),a.get("vnum_end"))==(20501,30500)),None)
    if area is None:
        raise ValueError("Mainland reservation missing")
    changed=area.get("prototype") is not False or bool(area.get("prototype_owner"))
    area.update(prototype=False,prototype_owner="")
    if meta.get(MARKER):
        return (state,registry,custom,spawns),changed
    coords,edges,groups=layout()
    rooms=state["rooms"]
    for i,((title,lo,hi,scenes),ids) in enumerate(zip(REGIONS,groups)):
        for idx,(name,desc) in zip(ids,scenes):
            v=BASE+idx
            if str(v) in rooms:
                raise ValueError(f"Tengu room occupied {v}")
            flags=["no_wander"] if idx==0 or idx in BOSSES else []
            sector="inside" if i==3 and any(x in name for x in ("Hall","Archive","Chamber","Dojo")) else "field"
            r=world.Room(v,f"Tengu Island - {name}",desc,sector=sector,biome="forest" if i<2 else "mountain",safe=idx==0,flags=flags)
            rooms[str(v)]=asdict(r)
    for a,d,b in edges:
        aa,bb=rooms[str(BASE+a)],rooms[str(BASE+b)]
        rev=world.OPPOSITE_DIRECTION[d]
        if d in aa["exits"] or rev in bb["exits"]:
            raise ValueError("Tengu room exit collision")
        aa["exits"][d]=BASE+b
        bb["exits"][rev]=BASE+a
    seen={HARBOR};q=deque(seen)
    while q:
        v=q.popleft()
        for d,dest in rooms[str(v)]["exits"].items():
            if not BASE<=dest<BASE+COUNT or rooms[str(dest)]["exits"].get(world.OPPOSITE_DIRECTION[d])!=v:
                raise ValueError("Invalid Tengu Island connection")
            if dest not in seen:
                seen.add(dest);q.append(dest)
    if len(seen)!=COUNT or any(len(rooms[str(BASE+i)]["exits"])!=1 for i in BOSSES):
        raise ValueError("Disconnected island or boss arena")
    def insert(kind,v,t):
        for table in (state.setdefault(kind,{}),custom.setdefault(kind,{})):
            if str(v) in table:
                raise ValueError(f"Tengu {kind} occupied {v}")
            table[str(v)]=deepcopy(t)
    def mob(v,idx,name,level,cls,patrol=(),balance=None,loot=None):
        t=combat.default_template(v,name)
        t.update(level=level,auto_balance=True,respawns=True,ryo_reward=level*2,gold=level*2,
                 primary_class=cls,leveling_element="wind",leveling_spawn_room=BASE+idx,
                 roadside_patrol_vnums=[BASE+i for i in patrol],
                 act_flags=["Npc","Wander" if patrol else "Sentinel","aggressive_everyone"])
        if balance:
            t["leveling_balance"]=balance
        if loot:
            t["mob_programs"]=[{"trigger":"death","action":"drop_chance","args":f"5 {loot}"}]
        insert("mobs",v,t)
        key=f"mob:{v}:{BASE+idx}"
        points=spawns.setdefault("points",{})
        if key in points:
            raise ValueError(f"Tengu spawn occupied {key}")
        points[key]={"kind":"mob","vnum":v,"room_vnum":BASE+idx,"total_cap":1,"per_period_cap":1}
    for (_,lo,hi,scenes),ids in zip(REGIONS,groups):
        patrol=[i for i in ids if i!=0 and i not in BOSSES]
        for j,idx in enumerate(patrol):
            level=lo+round((hi-lo)*j/max(1,len(patrol)-1))
            for k,(name,cls) in enumerate(REGULARS):
                mob(28601+idx*8+k,idx,name,level,cls,patrol)
    for j,(idx,(name,level,cls,balance,relic,kind,slot,weapon,bonus)) in enumerate(BOSSES.items()):
        item=olc.default_object(29251+j,relic)
        item.update(item_type=kind,wear_loc=slot,weapon_type=weapon,level=level,
                    rarity="rare",extra_flags=["AutoBalance"],cost=level*200,stat_bonuses=bonus,
                    description="A rare relic of the ancient Tengu mountain order.")
        insert("items",29251+j,item)
        mob(29201+j,idx,name,level,cls,balance=balance,loot=29251+j)
    meta[MARKER]=True
    meta["tengu_island_coordinates"]={str(BASE+i):list(xyz) for i,xyz in coords.items()}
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
    backup=Path(tempfile.mkdtemp(prefix="before-tengu-island-",dir=root))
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
    print("[Ocean] Tengu Island installed; mainland leveling reservation live.")
    return True
