"""Public mainland real estate, using existing shop and apartment deeds."""
from copy import deepcopy
from dataclasses import asdict

MARKER = "mainland_properties_v1"
# Six storefronts in each commercial town, six homes in each public town.
DISTRICTS = (
    ("Bamboo Village", "Merchant Row", "player_shop", (24502,24503,24508,24509,24510)),
    ("Tanzaku Town", "Merchant Row", "player_shop", (24562,24563,24580,24588,24592)),
    ("Bamboo Village", "Residential Lane", "apartment", (24519,24520,24518,24514,24515)),
    ("Shukuba Town", "Residential Lane", "apartment", (24543,24544,24548,24550,24546)),
    ("Tanzaku Town", "Residential Lane", "apartment", (24595,24591,24590,24587,24586)),
)
CARDINAL = ("north","east","south","west")
COUNT = 6

def plan(state, registry):
    from world import Room, OPPOSITE_DIRECTION
    import config
    state, registry = deepcopy(state), deepcopy(registry)
    meta = state.get("country_expansion_v1", {})
    if not meta or meta.get(MARKER) or not meta.get("civilian_towns_15_592"):
        return state,registry,False
    area = next((a for a in registry.values() if a.get("vnum_start")==20501
                 and a.get("vnum_end")==30500), None)
    if not area:
        raise ValueError("Mainland area reservation missing")
    if area.get("prototype"):
        raise ValueError("Mainland area must be live")
    rooms = state["rooms"]
    group = meta["groups"]["mainland"]
    free = iter(v for v in range(24900,24950) if str(v) not in rooms
                and not any(d.get("start",v+1)<=v<=d.get("end",v-1)
                            for d in state.get("deleted_areas",[])))
    records = []
    def allocate(title,description,kind=None):
        v = next(free,None)
        if v is None:
            raise ValueError("No free mainland property room VNUM")
        flags = ["safe","no_wander"] + ([kind] if kind else [])
        room = Room(v,title,description,sector="inside" if kind else "field",
                    flags=flags,safe=True,apartment=kind=="apartment",player_shop=kind=="player_shop")
        rooms[str(v)] = asdict(room)
        return v
    def link(a,d,b):
        rev = OPPOSITE_DIRECTION[d]
        if d in rooms[str(a)]["exits"] or rev in rooms[str(b)]["exits"]:
            raise ValueError("Property exit collision")
        rooms[str(a)]["exits"][d]=b
        rooms[str(b)]["exits"][rev]=a
    for town,title,kind,anchors in DISTRICTS:
        anchor,direction=next(((v,d) for v in anchors if str(v) in rooms
                                and rooms[str(v)]["name"].startswith(town+" - ")
                                for d in CARDINAL
                                if not any(d in rooms[str(v)].get(f,{}) for f in
                                           ("exits","exit_flags","exit_door_open","exit_key_item","exit_passcode"))),
                               (None,None))
        if anchor is None:
            raise ValueError("No free street entrance in "+town)
        side = CARDINAL[(CARDINAL.index(direction)+1)%4]
        opposite = OPPOSITE_DIRECTION[side]
        last=anchor
        street=[]
        properties=[]
        price = config.PLAYER_SHOP_COST_RYO if kind=="player_shop" else config.APARTMENT_COST_RYO
        label = "Storefront" if kind=="player_shop" else "Apartment"
        verb = "shop" if kind=="player_shop" else "apartment"
        for i in range(COUNT//2):
            v=allocate(f"{town} - {title} {i+1}",
                       f"A quiet public lane leads past {label.lower()} entrances. Unclaimed properties may be purchased inside.")
            link(last,direction,v)
            street.append(v)
            last=v
            for j,heading in enumerate((side,opposite)):
                number=i*2+j+1
                p=allocate(f"{town} - {label} {number}",
                           f"A clean {label.lower()} ready for an owner. Type BUY {verb.upper()} to purchase this property for {price:,} ryo if vacant.",
                           kind)
                link(v,heading,p)
                properties.append(p)
        rooms[str(anchor)]["description"]+=f" A sign points {direction} toward {title}."
        group["allowed"]=sorted(set(group["allowed"])|set(street)|set(properties))
        group["targets"][str(street[0])]=town+" - "+title
        meta["signs"][str(anchor)]="mainland"
        records.append(dict(town=town,kind=kind,anchor=anchor,direction=direction,
                            streets=street,properties=properties))
    meta[MARKER]=records
    return state,registry,True

def install_once():
    import storage, shutil, tempfile
    from pathlib import Path
    state,registry,changed=plan(storage.load_world_state(),storage.load_areas())
    if not changed:
        return False
    root=Path(storage.DATA_DIR)
    backup=Path(tempfile.mkdtemp(prefix="before-mainland-properties-",dir=root))
    file=root/"world_state.json"
    if file.exists():
        shutil.copy2(file,backup/file.name)
    try:
        storage.save_world_state(state)
    except BaseException:
        if (backup/file.name).exists():
            shutil.copy2(backup/file.name,file)
        else:
            file.unlink(missing_ok=True)
        raise
    return True
