"""Westward country forests, preserving room VNUMs and existing save records."""
from copy import deepcopy
from dataclasses import asdict
from collections import deque
import re

# Existing commissioned forest and former standalone water blocks.
# First/last room IDs are inclusive; None means the region had no forest.
REGIONS = {
    32501: ((32526,32625),(32776,32810),"Bamboo Grove","river"),
    33001: ((33026,33175),(33276,33310),"Woodland","lake"),
    33501: ((33526,33590),(33641,33665),"Dead Forest","lake"),
    34001: ((34026,34115),(34181,34205),"Mountain Pine Forest","lake"),
    34501: ((34526,34585),(34636,34655),"Dry Woodland","lake"),
    35001: ((35026,35125),(35191,35290),"Flooded Forest","swamp"),
    35501: ((35526,35635),(35686,35805),"Verdant Forest","river"),
    36001: ((36026,36115),(36191,36315),"Coastal Forest","ocean"),
    36501: ((36526,36650),(36726,36750),"Dark Forest","lake"),
    37001: ((37026,37150),(37186,37235),"Frozen Forest","lake"),
    37501: ((37527,37527),(37530,37530),"Cedar Grove","river"),
    38001: (None,None,"Mistveil Forest","river"),
    38501: (None,None,"Moonlit Forest","river"),
}
MARKER = "country_forest_15_587"
EXIT_FIELDS = ("exit_flags","exit_door_open","exit_key_item","exit_passcode")


def forest_plan(ids, fishing_id):
    """A westward spine with short, non-reconnecting north/south branches."""
    ids = list(ids)
    n = len(ids)
    if n < 17 or len(set(ids)) != n:
        raise ValueError("Forest requires at least 17 distinct rooms")
    spine_count = (7*n+16)//17
    spine = ids[:spine_count]
    rest = ids[spine_count:]
    # Use the former water entrance as a branch tip, not a main path.
    if fishing_id in spine:
        index = spine.index(fishing_id)
        if index == 0:
            raise ValueError("Forest and fishing entrances must differ")
        spine[index], rest[-1] = rest[-1], spine[index]
    if fishing_id in rest:
        index = rest.index(fishing_id)
        rest[index], rest[-1] = rest[-1], rest[index]
    else:
        raise ValueError("Missing fishing clearing")
    slots = [(i,d) for i in range(2,spine_count-1) if i%3 != 0
             for d in ("north","south")]
    count = (len(rest)+1)//2
    if len(slots) < count:
        raise ValueError("Insufficient branch slots")
    if n == 17:
        chosen = slots[:count]
    else:
        chosen = [slots[i*(len(slots)-1)//max(1,count-1)] for i in range(count)]
    edges = [(a,"west",b) for a,b in zip(spine,spine[1:])]
    labels = {v:"Westward Trail" for v in spine}
    labels[spine[0]] = "Entrance"
    labels[spine[-1]] = "Deep Forest End"
    endings = ("Quiet Grove","Herb Clearing","Abandoned Camp","Wildlife Clearing","Secluded Glade")
    for j,(i,d) in enumerate(chosen):
        branch = rest[j*2:j*2+2]
        last = spine[i]
        for v in branch:
            edges.append((last,d,v))
            labels[v] = "Side Trail"
            last = v
        labels[last] = "Fishing Clearing" if last == fishing_id else endings[j%len(endings)]
    return edges,labels


def _remove_exit(room, direction):
    room["exits"].pop(direction,None)
    for field in EXIT_FIELDS:
        room.get(field,{}).pop(direction,None)


def _link(rooms, a, d, b):
    from world import OPPOSITE_DIRECTION
    reverse = OPPOSITE_DIRECTION[d]
    if d in rooms[str(a)]["exits"] or reverse in rooms[str(b)]["exits"]:
        raise ValueError(f"Occupied forest exit {a}:{d} / {b}:{reverse}")
    rooms[str(a)]["exits"][d] = b
    rooms[str(b)]["exits"][reverse] = a


def rebuild(rooms, first, forest, water, theme, fish_biome, *, add_missing=False):
    """Replace only forest/water topology; leave unrelated roads and rooms intact."""
    from world import Room, OPPOSITE_DIRECTION
    forest, water = list(forest), list(water)
    anchor = first + (7 if first == 37501 else 3)
    old_anchors = {anchor,first+11}
    if first == 37501:
        # Keep the separate thermal springs; replace the large-pond equivalent.
        old_anchors = {anchor,first+19}
    ids = forest+water
    if any(str(v) not in rooms for v in ids):
        raise ValueError(f"Missing existing country forest/water room: {first}")
    if len(ids)<17:
        if not add_missing:
            raise ValueError("Incomplete forest reservation")
        for v in range(first+25,first+500):
            if len(ids)>=17:
                break
            if str(v) not in rooms:
                ids.append(v)
                rooms[str(v)] = asdict(Room(v,"Forest","",sector="field",flags=["biome_forest"]))
    if len(ids)<17:
        raise ValueError(f"No free VNUMs for forest {first}")
    root = ids[0]
    fish_id = water[0] if water else ids[-1]
    if fish_id == root:
        raise ValueError("Invalid fishing root")
    inside=set(ids)
    # Preflight all outside links, including custom incoming one-way links.
    # Only the commissioned road attachments may be replaced.
    for key,r in rooms.items():
        if int(key) in inside:
            continue
        for d,dest in r.get("exits",{}).items():
            if dest in inside:
                if int(key) not in old_anchors or dest not in (root,fish_id):
                    raise ValueError(f"Custom external forest connection at {key}:{d}")
                if rooms[str(dest)].get("exits",{}).get(OPPOSITE_DIRECTION[d]) != int(key):
                    raise ValueError(f"Nonreciprocal forest entrance {key}:{d}")
    for v in ids:
        r=rooms[str(v)]
        for d,dest in list(r.get("exits",{}).items()):
            if dest not in inside:
                if dest not in old_anchors or v not in (root,fish_id):
                    raise ValueError(f"Custom external exit at {v}:{d}")
                other=rooms[str(dest)]
                rev=OPPOSITE_DIRECTION[d]
                if other.get("exits",{}).get(rev)!=v:
                    raise ValueError(f"Broken original forest entrance {v}:{d}")
                _remove_exit(other,rev)
            _remove_exit(r,d)
    edges,labels=forest_plan(ids,fish_id)
    _link(rooms,anchor,"west",root)
    for a,d,b in edges:
        _link(rooms,a,d,b)
    for v in ids:
        r=rooms[str(v)]
        label=labels[v]
        biome=fish_biome if v==fish_id else "forest"
        r["name"]=f"{theme} - {label}"
        r["description"]={
            "Entrance":f"A clear trail leads west into the {theme.lower()}. The country road lies east.",
            "Westward Trail":f"The main trail runs east and west through the {theme.lower()}.",
            "Deep Forest End":"The main trail ends in a secluded clearing. The way back lies east.",
            "Side Trail":"A narrow side trail leads away from the main forest path.",
            "Fishing Clearing":"A small sheltered fishing spot lies at the end of the side trail.",
        }.get(label,f"A quiet {label.lower()} marks the end of this side trail.")
        r["flags"]=[f for f in r.get("flags",[]) if not f.startswith("biome_") and f.casefold()!="prototype"]+["biome_"+biome]
        r["biome"]=biome
        r["enabled"]=True
    for a in old_anchors:
        r=rooms.get(str(a))
        if r:
            r["description"]=re.sub(r" A sign points [a-z]+ toward the [^.]+\.","",r.get("description",""))
    road=rooms[str(anchor)]
    road["description"]+=f" A sign points west toward the {theme.lower()}."
    # Confirm the complete tree is reachable, reciprocal and contains no loops.
    seen={root}
    q=deque([root])
    while q:
        v=q.popleft()
        for d,dest in rooms[str(v)]["exits"].items():
            if rooms[str(dest)]["exits"].get(OPPOSITE_DIRECTION[d])!=v:
                raise ValueError(f"Nonreciprocal redesigned forest exit {v}:{d}")
            if dest in inside and dest not in seen:
                seen.add(dest);q.append(dest)
    if seen!=inside or len(edges)!=len(ids)-1:
        raise ValueError("Forest is disconnected or cyclic")
    return ids,fish_id


def plan(state,registry):
    """Stage the saved-world migration without writing player or config files."""
    state,registry=deepcopy(state),deepcopy(registry)
    meta=state.get("country_expansion_v1")
    if not meta or meta.get(MARKER):
        return state,registry,False
    if state.get(MARKER):
        meta[MARKER]=True
        return state,registry,True
    rooms=state["rooms"]
    # Older autosaves retained the redesigned rooms and country metadata
    # but omitted the former top-level migration flag. Recognize the
    # already-installed westward entrances before touching any room.
    def already_redesigned(first,theme):
        anchor=first+(7 if first==37501 else 3)
        root=rooms.get(str(rooms.get(str(anchor),{}).get("exits",{}).get("west")),{})
        next_room=rooms.get(str(root.get("exits",{}).get("west")),{})
        return (root.get("name")==theme+" - Entrance"
                and next_room.get("name")==theme+" - Westward Trail")
    installed_regions=[(first,spec[2]) for first,spec in REGIONS.items()
                       if str(first) in meta["country_rooms"]]
    if installed_regions and all(already_redesigned(first,theme) for first,theme in installed_regions):
        state[MARKER]=True
        meta[MARKER]=True
        return state,registry,True
    for first,(f,w,theme,biome) in REGIONS.items():
        key=str(first)
        if key not in meta["country_rooms"]:
            continue
        forest=range(f[0],f[1]+1) if f else ()
        water=range(w[0],w[1]+1) if w else ()
        ids,fish=rebuild(rooms,first,forest,water,theme,biome,add_missing=True)
        meta["country_rooms"][key]=sorted(set(meta["country_rooms"][key])|set(ids))
        # Mist and Moon were shipped with country roads but no local sign group.
        # Create their local-only navigation group; never add island links to
        # the mainland or reveal their routes in the mainland sign group.
        if key not in meta["groups"]:
            road=set(meta["country_rooms"][key])
            first_room=rooms[str(first)]
            gates=[v for v in first_room["exits"].values() if v not in road]
            targets={str(v):rooms[str(v)]["name"] for v in gates if str(v) in rooms}
            targets[str(first+24)]=rooms[str(first+24)]["name"]
            meta["groups"][key]={"allowed":sorted(road|set(gates)),"targets":targets}
        group=meta["groups"][key]
        group["allowed"]=sorted(set(group["allowed"])|set(ids))
        for v in ids:
            group["targets"].pop(str(v),None)
        group["targets"][str(ids[0])]=theme
        group["targets"][str(fish)]=theme+" Fishing Clearing"
        meta["signs"][str(first+(7 if first==37501 else 3))]=key
        for area in registry.values():
            if area.get("vnum_start")==first:
                area["prototype"]=False
                area["prototype_owner"]=""
    state[MARKER]=True
    meta[MARKER]=True
    return state,registry,True


def install_once():
    """Run before content.populate, with backups and rollback on write failure."""
    import storage
    from pathlib import Path
    import shutil,tempfile
    state,registry,changed=plan(storage.load_world_state(),storage.load_areas())
    if not changed:
        return False
    root=Path(storage.DATA_DIR)
    backup=Path(tempfile.mkdtemp(prefix="before-country-forests-",dir=root))
    names=("world_state.json","areas.json")
    for name in names:
        if (root/name).exists():
            shutil.copy2(root/name,backup/name)
    try:
        storage.save_areas(registry)
        storage.save_world_state(state)
    except BaseException:
        for name in names:
            if (backup/name).exists():
                shutil.copy2(backup/name,root/name)
            else:
                (root/name).unlink(missing_ok=True)
        raise
    print("[Countries] Installed westward forests and removed standalone pond grids.")
    return True
