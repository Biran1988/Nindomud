"""Sound Five Forest: a cardinal-direction level 121–150 mainland stronghold."""
from collections import deque
from copy import deepcopy
from dataclasses import asdict

BASE=26301
TITLE="Sound Five Forest"
MARKER="sound_five_forest_15_598"
# The central boss is isolated from adjacent wing rooms by a palisade;
# only its southern junction provides access. Four wings have nine
# regular rooms and a terminal mini-boss arena apiece.
COMMON=(
    ("Forest Entrance","A narrow trail disappears beneath the canopy. The road lies behind you.",0,-5,""),
    ("Central Crossroads","Four forest trails surround a fortified clearing. The southern trail leads back to the highway.",0,-1,""),
    ("Western Trail Junction","A winding trail leads toward the western forest and its hidden encampment.",-1,-1,""),
    ("Eastern Trail Junction","Silken strands drift from the trees along the eastern trail.",1,-1,""),
)
WINGS=(
    ("south",121,128,130,"Jirobo","taijutsu","earth",(-2,-3),(-1,-3),
     ("Earthen Trail","Rocky Clearing","Broken Training Yard","Stone Shelter","Earth Wall","Boulder Field","Chakra Drain Hollow","Rootbound Path","Southern Guard Post"),
     ("Packed earth and churned soil mark the trail.","Broken stone and heavy training weights litter the clearing.","Huge gouges scar the training ground.","Shelters built into the earth conceal Sound shinobi.","Tall earthen ramparts divide the trees.","Boulders have been scattered by immense physical force.","Fragments of a collapsed earthen prison lie beneath the roots.","Thick roots cross the narrow path.","Sound shinobi guard the approach to their southern commander."),
     "Jirobo's Earth Sash","armor","waist","",{"strength":5,"max_health":180}),
    ("east",129,135,137,"Kidomaru","bukijutsu","earth",(4,1),(3,1),
     ("Silken Trail","Webbed Grove","Spider Hollow","Overgrown Archery Range","Canopy Path","Silk Bridge","Hidden Firing Position","Webbed Watchpost","Eastern Guard Post"),
     ("Fine strands of silk stretch between the trees.","Thick webs catch the light beneath the canopy.","Dark hollows contain giant spider nests.","Arrows protrude from damaged wooden targets.","Low branches form a tangled canopy above the trail.","Silken ropes hang between sturdy trunks.","A concealed firing position overlooks the forest.","Layered webs cover a crude watchpost.","Archers and curse-marked shinobi watch the eastern clearing."),
     "Kidomaru's Spider Bow","weapon","wielded","exotic",{"hitroll":12,"damroll":12}),
    ("north",136,142,144,"Tayuya","genjutsu","wind",(0,6),(0,5),
     ("Echoing Trail","Silent Grove","Demon Summoning Ground","Flute Clearing","Misty Hollow","Illusion Trail","Fallen Shrine","Haunted Grove","Northern Guard Post"),
     ("Distant musical notes echo through the trees.","The forest is strangely quiet here.","Large footprints scar an abandoned summoning ground.","A faint melody drifts through the clearing.","Mist curls between the roots.","The shadows seem to shift as you move.","A ruined shrine stands among broken branches.","Unfamiliar shapes loom in the darkness.","Genjutsu specialists guard the northern clearing."),
     "Tayuya's Demonic Flute","armor","neck","",{"intelligence":5,"max_chakra":180}),
    ("west",143,149,149,"Sakon and Ukon","taijutsu","earth",(-4,1),(-3,1),
     ("Twisted Trail","Twin Tree Clearing","Hidden Barracks","Cracked Ravine","Close Combat Yard","Root Shelter","Cursed Thicket","Western Watchpost","Western Guard Post"),
     ("Interwoven roots twist across the trail.","Two huge trees grow together above the clearing.","Low shelters hide curse-marked shinobi.","A shallow ravine divides the forest floor.","Splintered practice dummies surround the yard.","A dark hollow opens beneath a massive root.","Cursed chakra hangs over the dense undergrowth.","A concealed lookout surveys the western paths.","Elite Sound shinobi guard their twin commanders."),
     "Sakon and Ukon's Twin Bracelet","armor","wrist","",{"dexterity":5,"max_stamina":180}),
)
# Coordinates are absolute compass positions, not rotated with the highway.
GRID={
    "south":tuple((x,y) for y in (-4,-3,-2) for x in (-1,0,1)),
    "east":tuple((x,y) for y in (0,1,2) for x in (1,2,3)),
    "north":tuple((x,y) for y in (3,4,5) for x in (-1,0,1)),
    "west":tuple((x,y) for y in (0,1,2) for x in (-3,-2,-1)),
}
BOSS_ROOM=BASE+44
BOSS_MOB=26505
RELIC_BASE=26551
CARDINAL=("north","east","south","west")
REGULARS=(
    ("a curse-marked Sound shinobi","ninjutsu","fire"),
    ("a Sound forest assassin","bukijutsu","wind"),
    ("a transformed Sound shinobi","taijutsu","earth"),
    ("an elite Sound illusionist","genjutsu","water"),
    ("a Sound stronghold guard","ninjutsu","lightning"),
    ("a wandering Sound hunter-nin","taijutsu","wind"),
)

def scenes():
    result=list(COMMON)
    for direction,lo,hi,level,name,cls,element,boss,approach,names,descs,*_ in WINGS:
        result.extend((n,d,x,y,direction) for (x,y),n,d in zip(GRID[direction],names,descs))
        result.append((name+"'s Clearing",f"{name} guards an isolated clearing in the {direction}ern forest.",*boss,"mini"))
    result.append(("Kimimaro's Stronghold","A secluded fortified clearing lies at the heart of the forest. Kimimaro Kaguya stands amid bone-white growths.",0,0,"boss"))
    return result

def plan(state,registry,custom,spawns):
    import world,combat,olc,mainland_road_names
    state,registry,custom,spawns=map(deepcopy,(state,registry,custom,spawns))
    meta=state.get("country_expansion_v1")
    if not meta or meta.get(MARKER):
        return (state,registry,custom,spawns),False
    area=next((a for a in registry.values() if (a.get("vnum_start"),a.get("vnum_end"))==(20501,30500)),None)
    if area is None:
        raise ValueError("Mainland reservation missing")
    area["prototype"]=False
    rooms=state["rooms"]
    _,_,_,specs,_=mainland_road_names._catalog()
    # Sound–Frost road, distinct from the earlier Sound-side hidden hideout.
    candidates=sorted(v for v in meta["retained"] if v in specs and specs[v][0]==13 and str(v) in rooms)
    ideal=round((len(candidates)-1)*.28)
    anchor=next((candidates[i] for i in sorted(range(len(candidates)),key=lambda i:(abs(i-ideal),i))
                 if "north" not in rooms[str(candidates[i])]["exits"]),None)
    if anchor is None:
        raise ValueError("No north-facing entrance available on Ravenridge Road")
    data=scenes()
    coords={}
    ids=set(range(BASE,BASE+len(data)))
    for i,(label,desc,x,y,section) in enumerate(data):
        v=BASE+i
        if str(v) in rooms or (x,y) in coords:
            raise ValueError(f"Occupied forest room or coordinate {v}")
        coords[x,y]=v
        flags=["no_wander"] if section in ("","mini","boss") else []
        r=world.Room(v,f"{TITLE} - {label}",desc,sector="field",biome="forest",flags=flags)
        rooms[str(v)]=asdict(r)
    # Bosses only connect to their designated approach, even where a
    # different room occupies an adjacent coordinate.
    terminal={coords[boss]:coords[approach] for *_,boss,approach,names,descs,relic,kind,slot,weapon,bonus in WINGS}
    terminal[BOSS_ROOM]=coords[0,-1]
    def link(a,d,b):
        rev=world.OPPOSITE_DIRECTION[d]
        if d in rooms[str(a)]["exits"] or rev in rooms[str(b)]["exits"]:
            raise ValueError(f"Forest exit collision {a}:{d}")
        rooms[str(a)]["exits"][d]=b
        rooms[str(b)]["exits"][rev]=a
    link(anchor,"north",BASE)
    for (x,y),v in coords.items():
        for dx,dy,d in ((1,0,"east"),(0,1,"north")):
            target=coords.get((x+dx,y+dy))
            if target is None:
                continue
            if (v in terminal and terminal[v]!=target) or (target in terminal and terminal[target]!=v):
                continue
            link(v,d,target)
    seen={BASE};q=deque([BASE])
    while q:
        v=q.popleft()
        for d,dest in rooms[str(v)]["exits"].items():
            if rooms[str(dest)]["exits"].get(world.OPPOSITE_DIRECTION[d])!=v:
                raise ValueError(f"Nonreciprocal forest exit {v}:{d}")
            if dest in ids and dest not in seen:
                seen.add(dest);q.append(dest)
    if seen!=ids or any(len(rooms[str(v)]["exits"])!=1 for v in terminal):
        raise ValueError("Disconnected forest or boss arena")
    group=meta["groups"]["mainland"]
    group["targets"][str(BASE)]=TITLE
    group["allowed"]=sorted(set(group["allowed"])|ids)
    meta["signs"][str(anchor)]="mainland"
    rooms[str(anchor)]["description"]+=" A trail sign points north toward the Sound Five Forest."
    def item(v,name,level,kind,slot,weapon,bonus):
        o=olc.default_object(v,name)
        o.update(item_type=kind,wear_loc=slot,weapon_type=weapon,level=level,
                 rarity="rare",extra_flags=["AutoBalance"],cost=level*200,stat_bonuses=bonus,
                 description="A rare relic of the Sound Five.")
        for table in (state.setdefault("items",{}),custom.setdefault("items",{})):
            if str(v) in table:
                raise ValueError(f"Occupied Sound Five relic {v}")
            table[str(v)]=deepcopy(o)
    def mob(v,place,name,level,cls,element,patrol=(),balance=None,loot=None,weapon=None):
        t=combat.default_template(v,name)
        t.update(level=level,auto_balance=True,respawns=True,ryo_reward=level*2,gold=level*2,
                 primary_class=cls,leveling_element=element,leveling_spawn_room=place,
                 roadside_patrol_vnums=list(patrol),act_flags=["Npc","Wander" if patrol else "Sentinel"])
        if balance:
            t["leveling_balance"]=balance
        if loot:
            t["mob_programs"]=[{"trigger":"death","action":"drop_chance","args":f"5 {loot}"}]
        if weapon:
            t["roadside_weapon"]=weapon
        for table in (state.setdefault("mobs",{}),custom.setdefault("mobs",{})):
            if str(v) in table:
                raise ValueError(f"Occupied Sound Five mobile {v}")
            table[str(v)]=deepcopy(t)
        p=f"mob:{v}:{place}"
        points=spawns.setdefault("points",{})
        if p in points:
            raise ValueError(f"Occupied Sound Five spawn {p}")
        points[p]={"kind":"mob","vnum":v,"room_vnum":place,"total_cap":1,"per_period_cap":1}
    for i,(direction,lo,hi,level,name,cls,element,boss,approach,names,descs,relic,kind,slot,weapon,bonus) in enumerate(WINGS):
        patrol=[BASE+j for j,scene in enumerate(data) if scene[-1]==direction]
        for j,place in enumerate(patrol):
            moblevel=lo+round((hi-lo)*j/max(1,len(patrol)-1))
            for k,(mobname,mobclass,mobnature) in enumerate(REGULARS):
                # Each sector has a distinct sixth combatant aligned to its leader.
                if k==5:
                    mobname=f"a {direction}ern Sound elite"
                    mobclass,mobnature=cls,element
                mob(26601+i*54+j*6+k,place,mobname,moblevel,mobclass,mobnature,patrol)
        item(RELIC_BASE+i,relic,level,kind,slot,weapon,bonus)
        mob(26501+i,coords[boss],name,level,cls,element,balance=(200,135,115),loot=RELIC_BASE+i,
            weapon=relic if kind=="weapon" else None)
    item(RELIC_BASE+4,"Kimimaro's Bone Blade",150,"weapon","wielded","sword",{"damroll":18,"hitroll":10,"max_health":200})
    mob(BOSS_MOB,BOSS_ROOM,"Kimimaro Kaguya",150,"taijutsu","earth",balance=(350,155,125),loot=RELIC_BASE+4)
    meta[MARKER]=True
    return (state,registry,custom,spawns),True

def install_once():
    import storage,shutil,tempfile
    from pathlib import Path
    output,changed=plan(storage.load_world_state(),storage.load_areas(),storage.load_custom_templates(),storage.load_spawn_points())
    if not changed:
        return False
    root=Path(storage.DATA_DIR)
    backup=Path(tempfile.mkdtemp(prefix="before-sound-five-forest-",dir=root))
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
    print("[Mainland] Sound Five Forest installed.")
    return True
