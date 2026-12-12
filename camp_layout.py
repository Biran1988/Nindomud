"""Cardinal, irregular layouts for the existing five bandit camps."""
CARDINAL=("north","east","south","west")
# Coordinates for the four approach rooms and thirteen existing camp rooms.
# The road is (0,0); the palisade opens onto an actual camp courtyard.
COORDS=((0,1),(0,2),(1,2),(1,3),(1,4),(1,5),(1,6),(2,6),
        (1,7),(0,5),(2,5),(0,6),(2,7),(3,6),(3,5),(0,7),(1,8))
# Trail, palisade, courtyard, captain, lookout, racks, barracks, ring,
# supplies, cooking, cages and cargo. Interior paths form a walkable camp.
CORE=((0,1),(1,2),(2,3),(3,4),(4,5),(5,6),(6,7),(6,8),
      (5,9),(5,10),(9,11),(8,12),(7,13),(10,14),(11,15),(8,16))
EXTRAS=(((7,10),(6,11)),((7,12),(13,14)),((6,11),(8,15)),
        ((7,10),(7,12),(13,14)),((6,11),(8,15),(7,12)))

def heading(road,first,preferred):
    for d,v in road.exits.items():
        if v==first and d in CARDINAL:
            return d
    # Choose a free cardinal spur, keeping any existing cardinal approach.
    import mainland_roads
    p=mainland_roads.HEADINGS.index(preferred)
    choices=sorted(CARDINAL,key=lambda d:min((mainland_roads.HEADINGS.index(d)-p)%8,
                                             (p-mainland_roads.HEADINGS.index(d))%8))
    for d in choices:
        if road.exits.get(d) in (None,first):
            return d
    raise ValueError(f"No cardinal camp entrance available at {road.vnum}")

def layout(index,direction):
    """Return geometric edges rotated to the actual highway entrance."""
    turns=CARDINAL.index(direction)
    def rotate(x,y):
        if index%2:
            x=-x
        for _ in range(turns):
            x,y=y,-x
        return x,y
    coords=[rotate(*p) for p in COORDS]
    offsets={(0,1):"north",(1,0):"east",(0,-1):"south",(-1,0):"west"}
    return [(a,offsets[(coords[b][0]-coords[a][0],coords[b][1]-coords[a][1])],b)
            for a,b in (*CORE,*EXTRAS[index])]

def migrate(state):
    """Move the commissioned camp exits only. Preserve VNUMs and all spawns."""
    from copy import deepcopy
    from world import Room
    import roadside_encounters as e
    state=deepcopy(state)
    rooms=state.get("rooms",{})
    if not rooms:
        return state,False
    live={int(v):Room(**r) for v,r in rooms.items() if int(v) in range(20501,22114)}
    old,oldlinks,_,_,details=e.build_plan(road_rooms=live,legacy_camps=True)
    new,newlinks,_,_,_=e.build_plan(road_rooms=live)
    changed=False
    for i,info in enumerate(details["camps"].values()):
        ids=info["trail"]+info["camp"]
        anchor=info["anchor"]
        present=[v for v in ids if str(v) in rooms]
        if not present:
            continue
        if len(present)!=len(ids) or str(anchor) not in rooms:
            raise ValueError(f"Incomplete saved camp {info['name']}")
        a=rooms[str(anchor)]
        old_direction=next((d for d,v in a["exits"].items() if v==ids[0]),None)
        new_direction=newlinks[i][1]
        if old_direction is None:
            raise ValueError(f"Missing saved entrance for {info['name']}")
        if all(rooms[str(v)]["exits"]==new[v].exits for v in ids) and old_direction==new_direction:
            continue
        if any(rooms[str(v)].get("name")!=old[v].name or
               rooms[str(v)]["exits"]!=old[v].exits for v in ids):
            raise ValueError(f"Custom or incomplete camp exits at {info['name']}; no overwrite")
        for v in ids:
            r=rooms[str(v)]
            for field in ("exit_flags","exit_key_item","exit_passcode","exit_door_open"):
                if any(new[v].exits.get(d)!=r["exits"].get(d) for d in r.get(field,{})):
                    raise ValueError(f"Custom camp exit metadata at {v}")
        if old_direction!=new_direction:
            if new_direction in a["exits"]:
                raise ValueError(f"Occupied cardinal approach at {anchor}")
            del a["exits"][old_direction]
            a["exits"][new_direction]=ids[0]
            for field in ("exit_flags","exit_key_item","exit_passcode","exit_door_open"):
                if old_direction in a.get(field,{}):
                    a[field][new_direction]=a[field].pop(old_direction)
        for v in ids:
            rooms[str(v)]["exits"]=dict(new[v].exits)
        changed=True
    return state,changed
