"""Distinct, navigable country road names; no changes to room topology."""
from copy import deepcopy
from village_shop_roads import ROAD_NAMES
from regional_temples import REGIONS

MARKER = "country_road_names_15_589"
# Recognizable local route names, retaining existing road identities.
NAMES = {**ROAD_NAMES, 14501: "Reedbank Road", 15501: "Feathercrest Road"}
VILLAGES = {
    32501:"Grass Village",33001:"Konoha",33501:"Suna",34001:"Kumo",
    34501:"Iwa",35001:"Rain Village",35501:"Waterfall Village",
    36001:"Whirlpool Village",36501:"Sound Village",37001:"Frost Village",
    37501:"Hot Water Village",38001:"Mist Village",38501:"Moon Village",
}
# Generic labels describe relative location; actual junctions and landmarks
# always take precedence. Unique room titles help clients build maps.
STRETCHES = (
    "Village Gate Approach","Village Outskirts","Inner Approach",
    "Inner Trail","First Milestone","Inner Road","Lower Approach",
    "Lower Trail","Lower Roadside","Lower Stretch","Midway Approach",
    "Midway Trail","Midway Rest Area","Central Stretch","Upper Approach",
    "Upper Trail","Upper Roadside","Upper Stretch","Outer Approach",
    "Outer Trail","Outer Roadside","Outer Stretch","Border Approach",
    "Final Approach","Mainland Junction",
)
LANDMARKS = ("Stone Mile Marker","Roadside Well","Travelers' Campsite",
             "Wooden Bridge","Roadside Shrine","Border Watchtower")
PREFIX = " Navigation: "

def _legacy_name(name, first):
    title=NAMES[first]
    country=REGIONS[first][0]
    if first in (14501,15501):
        return name in ("Rivers Country Entrance","Birds Country Entrance",
                        "River Country Entrance","Bird Country Entrance",title)
    return any(name==p or name.startswith(p+" - ")
               for p in ("Country Road","Road",title,country+" Country Road",
                         "Waterfalls Country Road","Water Country Road"))

def _target_label(rooms,meta,first,dest):
    r=rooms[str(dest)]
    name=r.get("name","")
    # Known destination names on local signposts are the preferred labels.
    group=meta.get("groups",{}).get(str(first),{})
    if str(dest) in group.get("targets",{}):
        return group["targets"][str(dest)]
    if name.endswith(" - Approach") and " Temple" in name:
        return name.split(" - ",1)[0]
    if name.endswith(" - Entrance"):
        return name.split(" - ",1)[0]
    return name.split(" - ",1)[0] if " - " in name else name

def plan(state):
    """Rename only known commissioned road rooms; keep custom titles and exits."""
    state=deepcopy(state)
    meta=state.get("country_expansion_v1")
    if not meta or meta.get(MARKER):
        return state,False
    rooms=state["rooms"]
    for first,title in NAMES.items():
        if first not in (14501,15501) and str(first) not in meta["country_rooms"]:
            continue
        length=1 if first in (14501,15501) else 25
        road=set(range(first,first+length))
        for i in range(length):
            v=first+i
            r=rooms.get(str(v))
            if not r or not _legacy_name(r.get("name",""),first):
                continue
            # Keep actual harbor names, and any unrelated/custom room title.
            old=r["name"]
            connections=[]
            for direction,dest in r.get("exits",{}).items():
                if str(dest) not in rooms:
                    raise ValueError(f"Broken road exit at {v}:{direction}")
                if dest in road:
                    continue
                label=_target_label(rooms,meta,first,dest)
                if label:
                    connections.append((direction,label))
            if length==1:
                label=REGIONS[first][0]+" Temple Junction" if any("Temple" in n for d,n in connections) else "Country Entrance"
            elif i==0:
                label=VILLAGES[first]+" Approach"
            elif i==24:
                label="Mainland Junction"
            elif connections:
                # All local junctions identify the area they actually lead to.
                label=" / ".join(n for _,n in connections)+" Junction"
            else:
                label=next((x for x in LANDMARKS if old.endswith(" - "+x)),STRETCHES[i])
            r["name"]=f"{title} - {label}"
            parts=[]
            if length>1:
                for direction,dest in r.get("exits",{}).items():
                    if dest==v-1 and i>0:
                        parts.append(f"{direction} toward {VILLAGES[first]}")
                    elif dest==v+1 and i<length-1:
                        outer="the harbor" if first in (36001,38001,38501) else "the mainland"
                        parts.append(f"{direction} toward {outer}")
            parts.extend(f"{d} to {n}" for d,n in connections)
            if parts:
                desc=r.get("description","").split(PREFIX,1)[0]
                r["description"]=desc+PREFIX+"; ".join(parts)+"."
    meta[MARKER]=True
    return state,True

def install_once():
    import storage
    from pathlib import Path
    import shutil,tempfile
    state,changed=plan(storage.load_world_state())
    if not changed:
        return False
    root=Path(storage.DATA_DIR)
    backup=Path(tempfile.mkdtemp(prefix="before-country-road-names-",dir=root))
    path=root/"world_state.json"
    if path.exists():
        shutil.copy2(path,backup/path.name)
    try:
        storage.save_world_state(state)
    except BaseException:
        if (backup/path.name).exists():
            shutil.copy2(backup/path.name,path)
        raise
    print("[Countries] Installed distinct road landmarks and destination junction names.")
    return True
