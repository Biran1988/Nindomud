"""Add unique mainland points of interest without overwriting existing rooms."""
from copy import deepcopy
from dataclasses import asdict
from collections import deque
import mainland_roads
import mainland_road_names
import camp_layout

MARKER="mainland_landmarks_15_591"
# name, route index, fraction along original route, room VNUM block, biome, hidden,
# location-specific room titles and descriptions. Towns are deliberately deferred.
SITES=(
    ("Kannabi Bridge",3,.52,24001,"mountain",False,(
        ("Approach","Old stone markers commemorate the Third Shinobi World War."),
        ("Western Bank","A ravine opens beneath a reconstructed crossing."),
        ("Bridge Span","Timber and stone span the steep gorge."),
        ("Eastern Bank","The opposite bank looks over the valley."),
        ("Memorial","Weathered names mark the lives lost during the war."),
        ("Ruined Outpost","Broken walls and an old supply shelter recall the conflict."))),
    ("Tenchi Bridge",19,.40,24021,"forest",False,(
        ("Woodland Approach","A narrow trail descends toward a wooded ravine."),
        ("Southern Bank","The bridge stands above a rushing river."),
        ("Bridge Span","Wind passes through the wooden rails of the famous crossing."),
        ("Northern Bank","A clearing looks back across the bridge."),
        ("Riverside Clearing","The river winds below the steep banks."),
        ("Forest Overlook","The surrounding forest conceals distant trails."))),
    ("Valley of the End",20,.42,24041,"river",False,(
        ("Valley Approach","The sound of falling water echoes through a deep ravine."),
        ("Riverbank","A wide river winds between towering cliffs."),
        ("Waterfall Basin","A vast waterfall crashes into the pool below."),
        ("Ancient Battlefield","Flat stones overlook the legendary battlefield."),
        ("Hashirama Statue","The immense statue of the First Hokage watches the valley."),
        ("Madara Statue","Across the torrent stands Madara's enormous stone likeness."),
        ("Cliffside Overlook","Both statues are visible across the mist."),
        ("Lower Riverbank","Smooth stones line the downstream shore."),
        ("Quiet Grove","A sheltered grove offers a view of the valley."))),
    ("Underground Bounty Station",6,.70,24061,"inside",True,(
        ("Weathered Restroom","A neglected roadside building conceals a passage."),
        ("Service Passage","A narrow concealed hallway leads underground."),
        ("Bounty Counter","A ledger of wanted shinobi rests behind a guarded counter."),
        ("Records Room","Shelves hold old contracts and identity records."),
        ("Waiting Room","A few benches serve visitors awaiting business."))),
    ("Curry of Life Shop",7,.30,24081,"plains",False,(
        ("Shop Approach","The scent of spices drifts toward the highway."),
        ("Front Porch","A small wooden sign advertises the Curry of Life."),
        ("Dining Room","Warm bowls and simple tables welcome hungry travelers."),
        ("Kitchen","A large pot of spicy curry simmers over the hearth."),
        ("Store Room","Sacks of rice and fragrant spices fill the shelves."))),
    ("Akatsuki Sealing Cave",8,.80,24101,"mountain",True,(
        ("Remote Trail","A secluded ravine leads into rocky wilderness."),
        ("Boulder Entrance","A massive stone rests beside the mouth of a cavern."),
        ("Outer Cavern","A dim passage extends into the mountain."),
        ("Stone Passage","Old markings trace the rough cavern walls."),
        ("Sealing Chamber","A broad hollow chamber bears traces of an ancient ritual."),
        ("Ritual Platform","Weathered markings surround a vacant stone platform."),
        ("Eastern Alcove","Shadows gather around the rough stone."),
        ("Western Alcove","An empty chamber branches off the passage."),
        ("Deep Cavern","The air grows cold in the silent depths."))),
    ("Mountains' Graveyard",14,.55,24121,"mountain",False,(
        ("Mountain Approach","Bleached bones protrude from the distant cliffs."),
        ("Skeleton Ridge","An immense rib cage arches over the rocky trail."),
        ("Bone Field","Ancient skeletal remains scatter across the barren ground."),
        ("Ravine","Steep cliffs enclose a narrow valley."),
        ("Giant Skull","A colossal skull rests in the shadows of the mountain."),
        ("Upper Ridge","Jagged peaks stretch toward the horizon."),
        ("Sheltered Hollow","A quiet hollow lies between enormous bones."),
        ("Rocky Overlook","The graveyard spreads out far below."),
        ("Cavern Mouth","A natural opening leads into the mountainside."),
        ("Silent Cavern","Cold stone walls surround a deserted chamber."))),
)
# Distinct cardinal, physically interpretable landmark geometry.
LAYOUTS=(
    ((0,"north",1),(1,"north",2),(2,"north",3),(1,"west",4),(3,"east",5)),
    ((0,"north",1),(1,"north",2),(2,"north",3),(1,"east",4),(3,"west",5)),
    ((0,"north",1),(1,"north",2),(2,"north",3),(3,"west",4),(3,"east",5),
     (4,"north",6),(1,"east",7),(7,"south",8)),
    ((0,"north",1),(1,"north",2),(2,"west",3),(2,"east",4)),
    ((0,"north",1),(1,"north",2),(2,"north",3),(3,"east",4)),
    ((0,"north",1),(1,"north",2),(2,"north",3),(3,"north",4),(4,"north",5),
     (4,"east",6),(4,"west",7),(5,"north",8)),
    ((0,"north",1),(1,"north",2),(2,"north",3),(3,"north",4),(4,"north",5),
     (2,"west",6),(5,"east",7),(3,"east",8),(8,"north",9)),
)

def plan(state,registry,custom,spawn):
    import world,combat,olc
    state,registry,custom,spawn=map(deepcopy,(state,registry,custom,spawn))
    meta=state.get("country_expansion_v1")
    if not meta:
        return (state,registry,custom,spawn),False
    state,camps_changed=camp_layout.migrate(state)
    meta=state["country_expansion_v1"]
    if meta.get(MARKER):
        return (state,registry,custom,spawn),camps_changed
    area=next((a for a in registry.values() if a.get("vnum_start")==20501 and a.get("vnum_end")==30500),None)
    if not area:
        raise ValueError("Mainland road area reservation missing")
    area["prototype"]=False
    area["prototype_owner"]=""
    rooms=state["rooms"]
    canonical,_,_,specs,_=mainland_road_names._catalog()
    retained=set(meta["retained"])
    group=meta["groups"]["mainland"]
    directions=camp_layout.CARDINAL
    def link(a,d,b):
        rev=world.OPPOSITE_DIRECTION[d]
        if d in rooms[str(a)]["exits"] or rev in rooms[str(b)]["exits"]:
            raise ValueError(f"Landmark exit conflict {a}:{d}")
        rooms[str(a)]["exits"][d]=b
        rooms[str(b)]["exits"][rev]=a
    for idx,(title,route,fraction,base,biome,hidden,scenes) in enumerate(SITES):
        candidates=sorted(v for v in retained if v in specs and specs[v][0]==route and str(v) in rooms)
        if not candidates:
            raise ValueError(f"No live mainland route for {title}")
        ideal=round((len(candidates)-1)*fraction)
        # Choose nearest live road room with a free cardinal exit.
        order=sorted(range(len(candidates)),key=lambda n:(abs(n-ideal),n))
        choice=next(((candidates[n],d) for n in order for d in ("north","south","west","east")
                     if d not in rooms[str(candidates[n])]["exits"]),None)
        if not choice:
            raise ValueError(f"No free road spur for {title}")
        anchor,heading=choice
        ids=range(base,base+len(scenes))
        for v,(label,desc) in zip(ids,scenes):
            if str(v) in rooms:
                raise ValueError(f"Occupied landmark room {v}")
            indoor=biome=="inside" or any(x in label for x in ("Cavern","Chamber","Kitchen","Dining Room","Store Room"))
            r=world.Room(v,f"{title} - {label}",desc,
                         sector="inside" if indoor else "field",
                         biome=biome if biome!="inside" else "none",
                         safe=title in ("Curry of Life Shop","Underground Bounty Station"))
            rooms[str(v)]={k:x for k,x in asdict(r).items() if k!="ground_ryo"}
        link(anchor,heading,base)
        shift=directions.index(heading)
        for a,d,b in LAYOUTS[idx]:
            link(base+a,directions[(directions.index(d)+shift)%4],base+b)
        if hidden:
            rooms[str(anchor)].setdefault("exit_flags",{})[heading]=["hidden"]
        else:
            rooms[str(anchor)]["description"]+=f" A sign points {heading} toward {title}."
            group["targets"][str(base)]=title
            group["allowed"]=sorted(set(group["allowed"])|set(ids))
            meta["signs"][str(anchor)]="mainland"
        seen={base}; q=deque([base])
        while q:
            v=q.popleft()
            for d,t in rooms[str(v)]["exits"].items():
                if rooms[str(t)]["exits"].get(world.OPPOSITE_DIRECTION[d])!=v:
                    raise ValueError(f"Nonreciprocal landmark exit {v}:{d}")
                if t in ids and t not in seen:
                    seen.add(t);q.append(t)
        if seen!=set(ids):
            raise ValueError(f"Disconnected landmark {title}")
    # One functional roadside food shop and named civilians; no new leveling
    # or bounty/raid mechanics until separately approved.
    item_id=24401
    item=olc.default_object(item_id,"A Bowl of Curry of Life")
    item.update(item_type="food",cost=35,description="A bowl of fiery curry served at the Curry of Life Shop.")
    for target in (state.setdefault("items",{}),custom.setdefault("items",{})):
        if str(item_id) in target:
            raise ValueError("Curry item VNUM occupied")
        target[str(item_id)]=deepcopy(item)
    for v,name,room,shop in ((24401,"Sansho",24083,True),(24402,"Karashi",24084,False),(24403,"Zangei",24063,False)):
        t=combat.default_template(v,name)
        t.update(level=1,auto_balance=False,hit_dice="1d1+99",damage_dice="0d1+0",
                 act_flags=["Npc","Sentinel","Immortal"]+(["Shopkeeper","ShopFood"] if shop else []),
                 experience_reward=0,ryo_reward=0,gold=0,shop_items=[item_id] if shop else [])
        for target in (state.setdefault("mobs",{}),custom.setdefault("mobs",{})):
            if str(v) in target:
                raise ValueError(f"Landmark mob VNUM occupied {v}")
            target[str(v)]=deepcopy(t)
        key=f"mob:{v}:{room}"
        points=spawn.setdefault("points",{})
        if key in points:
            raise ValueError(f"Landmark spawn occupied {key}")
        points[key]={"kind":"mob","vnum":v,"room_vnum":room,"total_cap":1,"per_period_cap":1}
    meta[MARKER]=True
    return (state,registry,custom,spawn),True

def install_once():
    import storage,shutil,tempfile
    from pathlib import Path
    output,changed=plan(storage.load_world_state(),storage.load_areas(),
                        storage.load_custom_templates(),storage.load_spawn_points())
    if not changed:
        return False
    root=Path(storage.DATA_DIR)
    backup=Path(tempfile.mkdtemp(prefix="before-mainland-landmarks-",dir=root))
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
    print("[Mainland] Landmarks installed and bandit camp paths updated.")
    return True
