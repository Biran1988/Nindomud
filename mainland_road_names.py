"""Recognizable mainland road identities without changing any world geometry."""
from copy import deepcopy
from functools import lru_cache
import mainland_roads as roads

# One name per existing canonical segment, in SEGMENTS order.
ROUTE_NAMES = (
    "Red Cedar Lane","Lanternwood Lane","Sunfield Lane",
    "Flintcrest Highway","Silverleaf Trail","Blackstone Canyon Road",
    "Willowbend Road","Ambergrass Highway","Twin Rivers Causeway",
    "Sunstone Highway","Pilgrims' Way","Thunderpeak Pass",
    "Whisperwood Trail","Ravenridge Road","White Summit Pass",
    "Fernveil Highway","Highstone Escarpment","Eaglecrest Road",
    "Golden Dunes Highway","Mosswood Trail","Saltwind Coast Road",
)
HUB_NAMES = (
    "Konoha Southern Crossroads","Three Cedars Junction","Lanternstone Crossroads",
    "Sunfield Fork","Flintgate Crossroads","Greenbriar Junction",
    "Rainstone Crossroads","Twin Bridges Junction","Eaglewatch Fork",
    "Silvercascade Crossroads","Whisperbell Junction","Snowcrest Crossroads",
    "Steamstone Junction","Thunderpeak Crossroads","Golden Gate Junction",
)
COUNTRIES = {
    "leaf_gate":"Fire Country / Konoha","stone":"Earth Country / Iwa",
    "grass":"Grass Country","rain":"Rain Country","rivers":"Rivers Country",
    "birds":"Birds Country","waterfall":"Waterfall Country","sound":"Sound Country",
    "frost":"Frost Country","hotwater":"Hot Water Country",
    "cloud":"Lightning Country / Kumo","sand":"Wind Country / Suna",
}
LANDMARKS = ("stone mile marker","wooden bridge","roadside shrine",
             "abandoned watchtower","roadside well","travelers' campsite")
MARKER = "mainland_road_names_15_590"
NAV = " Mainland navigation: "

@lru_cache(maxsize=1)
def _catalog():
    canonical,hubs=roads.build_rooms()
    titles={}
    specs={}
    route_by_vnum={}
    for i,(key,_,_) in enumerate(roads.JUNCTIONS):
        titles[hubs[key]]=HUB_NAMES[i]
    for i,(a,b,steps,_,_,old,biome) in enumerate(roads.SEGMENTS):
        name=ROUTE_NAMES[i]
        chain=sorted(v for v,r in canonical.items() if r.name.startswith(old+" - "))
        for j,v in enumerate(chain,1):
            titles[v]=f"{name} - Waymark {j:02d}"
            specs[v]=(i,a,b,biome)
            route_by_vnum[v]=name
    return canonical,hubs,titles,specs,route_by_vnum

def known_name(vnum,name):
    """Accept old canonical titles or this road's exact new title."""
    canonical,_,titles,specs,_=_catalog()
    if vnum not in canonical:
        return False
    if name in (canonical[vnum].name,titles[vnum]):
        return True
    if vnum in specs and isinstance(name,str):
        return any(name==titles[vnum]+" - "+x.title() for x in LANDMARKS)
    return False

def plan(state):
    """Rename only original mainland road rooms, not camps or local roads."""
    state=deepcopy(state)
    meta=state.get("country_expansion_v1",{})
    records=state.get("rooms",{})
    canonical,hubs,titles,specs,route_by_vnum=_catalog()
    eligible=set(meta.get("retained",canonical))
    public=meta.get("groups",{}).get("mainland",{}).get("targets",{})
    reverse_hubs={v:k for k,v in hubs.items()}
    changed=0
    for v in sorted(eligible & set(canonical)):
        r=records.get(str(v))
        if not r or not known_name(v,r.get("name")):
            continue
        desc=r.get("description","")
        # Preserve existing custom descriptions, camps, waymarkers and other
        # additions; replace only the original generated opening paragraph.
        old=canonical[v].description
        title=titles[v]
        if v in specs:
            i,a,b,biome=specs[v]
            landmark=next((x for x in LANDMARKS if f"A {x} marks this stretch of road." in desc),None)
            if landmark:
                title+=" - "+landmark.title()
            opening=(f"{ROUTE_NAMES[i]} winds through the surrounding {biome} terrain "
                     f"between {titles[hubs[a]]} and {titles[hubs[b]]}.")
        else:
            opening=f"{title} is a maintained crossroads marked by a stone waymarker."
        if desc.startswith(old):
            desc=opening+desc[len(old):]
        # Only describe visible, verified exits. Never advertise hidden content.
        directions=[]
        for direction,dest in r.get("exits",{}).items():
            if "hidden" in r.get("exit_flags",{}).get(direction,[]):
                continue
            other=records.get(str(dest))
            if not other or not other.get("enabled",True):
                continue
            if dest in reverse_hubs:
                label=titles[dest]
                if reverse_hubs[dest] in COUNTRIES:
                    label+=" ("+COUNTRIES[reverse_hubs[dest]]+")"
            elif dest in route_by_vnum:
                if v in specs and specs.get(dest)==specs[v]:
                    _,a,b,_=specs[v]
                    toward=a if dest<v else b
                    label=titles[hubs[toward]]
                    if toward in COUNTRIES:
                        label+=" ("+COUNTRIES[toward]+")"
                else:
                    label=route_by_vnum[dest]
            elif str(dest) in public:
                label=public[str(dest)]
            elif v in reverse_hubs and reverse_hubs[v] in COUNTRIES:
                key=reverse_hubs[v]
                # Known country spur: only the original entrance or the
                # installed country road's outer end, never an arbitrary exit.
                original=next((x[2] for x in roads.DESTINATIONS if x[3]==key),None)
                local={"leaf_gate":33025,"stone":34525,"grass":32525,"rain":35025,
                       "waterfall":35525,"sound":36525,"frost":37025,
                       "hotwater":37525,"cloud":34025,"sand":33525}.get(key)
                if dest not in (original,local):
                    continue
                label=COUNTRIES[key]
            else:
                continue
            directions.append(f"{direction} to {label}")
        if directions:
            desc=desc.split(NAV,1)[0]+NAV+"; ".join(directions)+"."
        if (r.get("name"),r.get("description"))!=(title,desc):
            r["name"],r["description"]=title,desc
            changed+=1
    if changed and meta:
        meta[MARKER]=True
    return state,changed

def undo_local_names_once():
    """Undo only the previous mistaken migration, using its own backup."""
    import storage,json
    from pathlib import Path
    import country_road_names as prior
    state=storage.load_world_state()
    meta=state.get("country_expansion_v1",{})
    if not meta.get(prior.MARKER):
        return 0
    root=Path(storage.DATA_DIR)
    backups=sorted(root.glob("before-country-road-names-*/world_state.json"),
                   key=lambda p:p.stat().st_mtime,reverse=True)
    if not backups:
        print("[Mainland roads] Previous country-road naming backup unavailable; local room names kept.")
        return 0
    before=json.loads(backups[0].read_text(encoding="utf-8"))
    applied,_=prior.plan(before)
    count=0
    for key,old in before.get("rooms",{}).items():
        new=applied.get("rooms",{}).get(key,{})
        live=state.get("rooms",{}).get(key)
        if not live or old.get("name")==new.get("name"):
            continue
        if live.get("name")==new.get("name"):
            live["name"]=old["name"]
            count+=1
        if live.get("description")==new.get("description"):
            live["description"]=old["description"]
    meta.pop(prior.MARKER,None)
    storage.save_world_state(state)
    return count

def install():
    """Run after highway recovery, then synchronize the live room labels."""
    import storage,world
    state=storage.load_world_state()
    output,count=plan(state)
    if count:
        storage.save_world_state(output)
        for key,r in output.get("rooms",{}).items():
            old=state.get("rooms",{}).get(key,{})
            if (r.get("name"),r.get("description"))==(old.get("name"),old.get("description")):
                continue
            live=world.WORLD.get(int(key))
            if live:
                live.name=r["name"]
                live.description=r["description"]
        print(f"[Mainland roads] Renamed {count} highway rooms with distinct waymarks.")
    return count
