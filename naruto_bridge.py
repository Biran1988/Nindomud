"""The unfinished Great Naruto Bridge: repeatable mainland level 66–90 area."""
from copy import deepcopy
from dataclasses import asdict
from collections import deque

BASE=26001
HAKU_ROOM=BASE+23
ZABUZA_ROOM=BASE+29
HAKU=26201
ZABUZA=26202
GATO=26203
HAKU_RELIC=26251
ZABUZA_RELIC=26252
GATO_RYO=25000
MARKER="great_naruto_bridge_15_597"
TITLE="Great Naruto Bridge"
CARDINAL=("north","east","south","west")
# All directions derive from a physical layout. The far end of the bridge
# is unfinished; there is no road across the missing span.
SCENES=(
 ("Coastal Approach","A rough coastal track leads toward an unfinished bridge in the Land of Waves.",0,0,""),
 ("Coastal Track","Salt-laden air drifts across muddy tracks leading toward the construction site.",0,1,"coast"),
 ("Wooded Embankment","A line of trees shelters a road watched by hired shinobi.",-1,1,"coast"),
 ("Fishing Shore","Small boats bob in the gray waters beside the shore.",1,1,"coast"),
 ("Abandoned Wharf","Rotting ropes and planks lie scattered around a deserted wharf.",1,2,"coast"),
 ("Supply Yard","Unloaded construction timber and crates surround the track.",0,2,"coast"),
 ("Timber Shed","Stacks of timber shelter hired mercenaries.",-1,2,"coast"),
 ("Overgrown Path","Reeds and tall grass obscure a narrow path along the coast.",-2,2,"coast"),
 ("Stone Embankment","A retaining wall overlooks the water and the unfinished structure.",0,3,"coast"),
 ("Workers' Shelter","Empty benches and abandoned tools mark a deserted rest shelter.",1,3,"coast"),
 ("Construction Gate","A rough barricade stands at the entrance to the bridge works.",0,4,"works"),
 ("Equipment Yard","Ropes, pulleys and heavy tools clutter the ground.",-1,4,"works"),
 ("Crane Platform","A timber lifting frame towers over stacks of stone.",-2,4,"works"),
 ("Scaffold Landing","Wooden staging leads along the unfinished bridge supports.",1,4,"works"),
 ("Support Pier","Waves wash against a massive stone pier.",2,4,"works"),
 ("Bridge Foundation","Fresh mortar and bare stone mark the start of the crossing.",0,5,"works"),
 ("Western Scaffold","An unfinished railing overlooks the cold water.",-1,5,"works"),
 ("Eastern Scaffold","A narrow platform clings to the side of the bridge.",1,5,"works"),
 ("Lower Work Platform","Loose timber rattles beneath the construction deck.",2,5,"works"),
 ("First Completed Span","The broad stone deck extends above the sea.",0,6,"span"),
 ("Fogbound Span","Mist gathers thickly around bare bridge pillars.",0,7,"span"),
 ("Western Work Deck","A temporary deck overlooks the swirling fog.",-1,7,"span"),
 ("Ice-Scarred Platform","Traces of frost cling to the planks beside the bridge.",1,7,"span"),
 ("Haku's Ice Mirror Arena","Shards of ice reflect the dim light around Haku's isolated platform.",2,7,"haku"),
 ("Unfinished Railing","An open edge and scattered stone blocks mark the unfinished crossing.",0,8,"span"),
 ("Exposed Bridge Support","A temporary scaffold hugs the edge of the open span.",-1,8,"span"),
 ("Mist-Covered Deck","Hired shinobi search through the fog on the exposed deck.",0,9,"span"),
 ("Broken Work Platform","A narrow temporary platform ends above the water.",1,9,"span"),
 ("Last Complete Span","The completed deck ends ahead at the open construction edge.",0,10,"span"),
 ("Zabuza's Battlefield","The unfinished bridge ends here. Zabuza Momochi stands at the edge of the fog, his immense blade ready.",0,11,"zabuza"),
)
REGULARS=("a mercenary shinobi","a hired missing-nin","a wandering rogue shinobi",
          "a Gato Company shinobi","a mist-trained mercenary")
BANDS={"coast":(66,73),"works":(74,81),"span":(82,88)}

def plan(state,registry,custom,spawns):
    import world,combat,olc,mainland_road_names
    state,registry,custom,spawns=map(deepcopy,(state,registry,custom,spawns))
    meta=state.get("country_expansion_v1")
    if not meta or meta.get(MARKER):
        return (state,registry,custom,spawns),False
    area=next((a for a in registry.values() if (a.get("vnum_start"),a.get("vnum_end"))==(20501,30500)),None)
    if not area:
        raise ValueError("Mainland area reservation missing")
    area["prototype"]=False
    rooms=state["rooms"]
    _,_,_,specs,_=mainland_road_names._catalog()
    # East of Fire Country, off the Fire–Hot Water mainland route.
    candidates=sorted(v for v in meta["retained"] if v in specs and specs[v][0]==10 and str(v) in rooms)
    ideal=round((len(candidates)-1)*.30)
    choice=next(((candidates[i],d) for i in sorted(range(len(candidates)),key=lambda i:(abs(i-ideal),i))
                 for d in CARDINAL if d not in rooms[str(candidates[i])]["exits"]),None)
    if not choice:
        raise ValueError("No free coastal approach for the Great Naruto Bridge")
    anchor,heading=choice
    shift=CARDINAL.index(heading)
    coords={}
    ids=set(range(BASE,BASE+len(SCENES)))
    for i,(label,desc,x,y,section) in enumerate(SCENES):
        v=BASE+i
        if str(v) in rooms or (x,y) in coords:
            raise ValueError(f"Occupied bridge room {v}")
        coords[x,y]=v
        flags=["no_wander"] if section in ("","haku","zabuza") else []
        room=world.Room(v,f"{TITLE} - {label}",desc,sector="field",flags=flags)
        rooms[str(v)]=asdict(room)
    def link(a,d,b):
        rev=world.OPPOSITE_DIRECTION[d]
        if d in rooms[str(a)]["exits"] or rev in rooms[str(b)]["exits"]:
            raise ValueError(f"Bridge exit collision {a}:{d}")
        rooms[str(a)]["exits"][d]=b
        rooms[str(b)]["exits"][rev]=a
    link(anchor,heading,BASE)
    for (x,y),v in coords.items():
        for dx,dy,d in ((1,0,"east"),(0,1,"north")):
            target=coords.get((x+dx,y+dy))
            if target is not None:
                link(v,CARDINAL[(CARDINAL.index(d)+shift)%4],target)
    seen={BASE};q=deque([BASE])
    while q:
        v=q.popleft()
        for d,dest in rooms[str(v)]["exits"].items():
            if rooms[str(dest)]["exits"].get(world.OPPOSITE_DIRECTION[d])!=v:
                raise ValueError("Nonreciprocal bridge exit")
            if dest in ids and dest not in seen:
                seen.add(dest);q.append(dest)
    if seen!=ids or any(len(rooms[str(v)]["exits"])!=1 for v in (HAKU_ROOM,ZABUZA_ROOM)):
        raise ValueError("Incomplete bridge layout or boss isolation")
    group=meta["groups"]["mainland"]
    group["targets"][str(BASE)]=TITLE
    group["allowed"]=sorted(set(group["allowed"])|ids)
    meta["signs"][str(anchor)]="mainland"
    rooms[str(anchor)]["description"]+=" A coastal sign points "+heading+" toward the unfinished Great Naruto Bridge."
    def item(v,name,level,weapon,bonus):
        obj=olc.default_object(v,name)
        obj.update(item_type="weapon",weapon_type=weapon,wear_loc="wielded",level=level,
                   rarity="rare",extra_flags=["AutoBalance"],stat_bonuses=bonus,
                   cost=level*200,description="A renowned weapon from the battle at the unfinished bridge.")
        for table in (state.setdefault("items",{}),custom.setdefault("items",{})):
            if str(v) in table:
                raise ValueError(f"Bridge relic occupied {v}")
            table[str(v)]=deepcopy(obj)
    item(HAKU_RELIC,"Haku's Senbon",89,"shuriken",{"hitroll":8,"damroll":7})
    item(ZABUZA_RELIC,"Zabuza's Executioner's Blade",90,"sword",{"damroll":12,"hitroll":5})
    def mob(v,place,name,level,patrol=(),reward=None,loot=None,spawn=True,**fields):
        obj=combat.default_template(v,name)
        reward=level*2 if reward is None else reward
        obj.update(level=level,auto_balance=True,respawns=spawn,ryo_reward=reward,gold=reward,
                   leveling_spawn_room=place,roadside_patrol_vnums=list(patrol),
                   act_flags=["Npc","Wander" if patrol else "Sentinel"])
        obj.update(fields)
        if loot:
            obj["mob_programs"]=[{"trigger":"death","action":"drop_chance","args":f"5 {loot}"}]
        for table in (state.setdefault("mobs",{}),custom.setdefault("mobs",{})):
            if str(v) in table:
                raise ValueError(f"Bridge mob occupied {v}")
            table[str(v)]=deepcopy(obj)
        if spawn:
            key=f"mob:{v}:{place}"
            points=spawns.setdefault("points",{})
            if key in points:
                raise ValueError(f"Bridge spawn occupied {key}")
            points[key]={"kind":"mob","vnum":v,"room_vnum":place,"total_cap":1,"per_period_cap":1}
    for section,(lo,hi) in BANDS.items():
        patrol=[BASE+i for i,scene in enumerate(SCENES) if scene[-1]==section]
        for j,place in enumerate(patrol):
            level=lo+round((hi-lo)*j/max(1,len(patrol)-1))
            for k,name in enumerate(REGULARS):
                # Default mob AI rolls class and chakra nature on each spawn.
                mob(BASE+(place-BASE)*5+k,place,name,level,patrol)
    mob(HAKU,HAKU_ROOM,"Haku",89,primary_class="ninjutsu",leveling_element="water",
        leveling_balance=(220,135,115),loot=HAKU_RELIC)
    mob(ZABUZA,ZABUZA_ROOM,"Zabuza Momochi",90,primary_class="bukijutsu",leveling_element="water",
        roadside_weapon="Zabuza's Executioner's Blade",leveling_balance=(300,150,120),loot=ZABUZA_RELIC)
    mob(GATO,ZABUZA_ROOM,"Gato",1,reward=GATO_RYO,spawn=False,
        auto_balance=False,hit_dice="1d1+49",damage_dice="0d1+0",
        hit_roll=0,attacks=1,description="A wealthy, terrified shipping magnate. He is no shinobi.")
    meta[MARKER]=True
    return (state,registry,custom,spawns),True

def on_defeat(session,mob):
    """One non-respawning Gato per genuine Zabuza defeat, never a reset spawn."""
    import combat,world
    if (mob.template_vnum!=ZABUZA or mob.room_vnum!=ZABUZA_ROOM
            or mob not in combat.mobs_in_room(ZABUZA_ROOM)
            or getattr(mob,"bridge_gato_triggered",False)
            or mob.health>0):
        return False
    if GATO not in combat.MOB_TEMPLATES or not world.WORLD.get(ZABUZA_ROOM):
        return False
    mob.bridge_gato_triggered=True
    if any(m.template_vnum==GATO for m in combat.mobs_in_room(ZABUZA_ROOM)):
        return False
    if not combat.spawn_mob(GATO,ZABUZA_ROOM):
        return False
    combat._broadcast_to_room(ZABUZA_ROOM,"&YGato steps out from behind the construction supplies, his mercenary protector defeated!&x")
    return True

def install_once():
    import storage,shutil,tempfile
    from pathlib import Path
    output,changed=plan(storage.load_world_state(),storage.load_areas(),storage.load_custom_templates(),storage.load_spawn_points())
    if not changed:
        return False
    root=Path(storage.DATA_DIR)
    backup=Path(tempfile.mkdtemp(prefix="before-great-naruto-bridge-",dir=root))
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
    print("[Mainland] Great Naruto Bridge installed.")
    return True
