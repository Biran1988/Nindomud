"""The Warring States Memorial Crypt and its transfer-only memory battlefield."""
from collections import deque
from copy import deepcopy
from dataclasses import asdict

CRYPT=26801
RELIC_ROOM=CRYPT+7
DREAM=26901
DREAM_COUNT=45
MARKER="warring_states_15_599"
TITLE="Warring States Memorial Crypt"
CARDINAL=("north","east","south","west")
CRYPT_SCENES=(
 ("Moss-Covered Stair","Weathered stairs descend from the road beneath a canopy of tangled roots.",0,0),
 ("Collapsed Entry Hall","Broken stone lanterns stand beside a fallen arch.",0,1),
 ("Ancestor Tablets","Weathered stone tablets preserve the names of forgotten warriors.",-1,1),
 ("Burial Alcove","Empty offering bowls sit before silent burial niches.",-1,2),
 ("Memorial Gallery","Faded carvings depict rival clans battling under ancient banners.",0,2),
 ("Abandoned Shrine","A cold altar bears the traces of a long-forgotten ritual.",1,2),
 ("Sealed Passage","Faded sealing script leads toward an inner chamber.",1,3),
 ("Ancient War Mirror","An ancient war mirror rests within a circle of seals. Its surface shimmers with memories of another age. TOUCH MIRROR or USE MIRROR to enter the vision.",0,3),
)
SECTIONS=(
 ("Outer Warfields",151,158,
  ("Muddy Track","Broken Supply Wagon","Ash-Covered Field","Abandoned Tent","Mercenary Crossing","Burned Cart","Scattered Spears","Trampled Grass","Old Rampart","Battlefield Ridge"),
  ("Muddy footprints cover the track.","A damaged wagon lies beside abandoned supplies.","Ash settles across the field.","A torn tent flaps in the wind.","Ancient mercenaries cross a narrow path.","Charred wooden wheels lie among the grass.","Discarded spears protrude from the mud.","Trampled grass marks an old charge.","Crude earthworks overlook the field.","A low ridge overlooks the ancient war."),
  ("an ancient mercenary shinobi","an armored clan scout","a battlefield swordsman","an ancient Uchiha foot soldier","an ancient Senju foot soldier","a wandering clan skirmisher")),
 ("Clan Borderlands",159,164,
  ("Border Trail","Forest Barricade","Splintered Grove","Hidden Scout Post","Charred Woodland","Abandoned Camp","Sealing Stones","Old Watchtower","Ravine Crossing","Uchiha Forward Line"),
  ("Faded clan banners hang above the trail.","Wooden stakes divide a wooded path.","Splintered trunks bear the scars of elemental jutsu.","A hidden lookout surveys the border.","Blackened trees surround a narrow path.","Cold ashes fill an abandoned firepit.","Ancient sealing script covers standing stones.","A rickety tower watches the forest.","A narrow crossing spans a shallow ravine.","Uchiha warriors guard a forward position."),
  ("an Uchiha fire-style veteran","a Senju border patrol shinobi","an ancient sealing specialist","a clan ambusher","an armored border guard","a mercenary archer")),
 ("Clan Encampments",165,171,
  ("Uchiha War Camp","Fire Training Ground","Crimson Banner Hall","Armored Sentry Post","Clan Supply Depot","Senju War Camp","Water Training Ground","Earthen Barricade","Senju Command Post","Ancient Command Ridge"),
  ("Crimson banners stand among armored warriors.","Scorched targets surround an ancient training ground.","Warriors gather beneath a faded clan crest.","Armored guards watch the camp perimeter.","Bundles of weapons lie beside rows of supplies.","Senju banners mark the opposing encampment.","Water-cut channels surround the training ground.","A massive earth wall divides the battlefield.","Officers gather around a rough command table.","The ridge overlooks both clan armies."),
  ("an elite Uchiha warrior","an elite Senju warrior","an ancient clan commander","a veteran clan swordsman","a battlefield medical shinobi","an armored banner guard")),
 ("Founders' Battlefield",172,174,
  ("Shattered Battlefield","Broken Clan Standard","Devastated Grove","Ancient Duel Ground","Cracked Plateau","Scorched Earth","Fallen Champion's Ridge","War-Torn Clearing","Crimson Horizon","Final Battlefield Approach"),
  ("The earth bears scars from decades of conflict.","A broken standard lies among discarded armor.","The grove flickers like a fading memory.","An ancient duel has left the ground cracked.","Fractures cross the rocky plateau.","The air carries the heat of distant fire.","A ruined memorial overlooks the battlefield.","Ash drifts through a silent clearing.","A crimson sky hangs above the forgotten war.","A solitary clearing lies beyond the last battle line."),
  ("an ancient clan champion","a veteran Uchiha fire specialist","a veteran Senju combatant","an ancient master swordsman","an elite sealing shinobi","a legendary-era mercenary")),
)
# Three separate mini-boss rooms and a final boss arena.
BOSSES=(
 (27151,27201,"Tajima Uchiha",165,"ninjutsu","fire",(200,135,115),"Tajima's War Crest","armor","neck","",{"max_chakra":180,"intelligence":5}),
 (27152,27202,"Butsuma Senju",170,"taijutsu","earth",(225,140,115),"Butsuma's War Armor","armor","body","",{"constitution":5,"max_health":220}),
 (27153,27203,"Ancient Clan Champion",173,"bukijutsu","wind",(240,145,120),"Ancient Champion's War Sword","weapon","wielded","sword",{"hitroll":12,"damroll":15}),
 (27154,27204,"Izuna Uchiha",175,"ninjutsu","fire",(375,160,125),"Izuna's War Blade","weapon","wielded","sword",{"hitroll":12,"damroll":20,"max_chakra":200}),
)

def in_dream(room_vnum):
    return isinstance(room_vnum,int) and DREAM<=room_vnum<DREAM+DREAM_COUNT

def _busy(session):
    return any(getattr(session,k,None) for k in ("combat_target","pvp_target","pending_cast","duel"))

def _transfer(session,destination,message):
    import world,combat,storage,commands
    room=world.WORLD.get(destination)
    if not room or not room.enabled:
        session.send("The memory seal is not responding.")
        return False
    player=session.player
    old=player.room_vnum
    player.room_vnum=destination
    player.position="standing"
    combat.follow_owner_summon(player,old,destination)
    storage.save_player(player)
    session.send(message)
    commands.cmd_look(session,[])
    return True

def touch(session,args):
    if " ".join(args).casefold() not in ("mirror","war mirror","ancient war mirror","relic"):
        return False
    if session.player.room_vnum!=RELIC_ROOM:
        return False
    if _busy(session) or getattr(session.player,"in_chunin_exam",False) or getattr(session.player,"in_genin_exam",False):
        session.send("You cannot enter the memory while fighting, casting or taking an exam.")
        return True
    import whirlpool_fuinjutsu
    if whirlpool_fuinjutsu.blocks_teleport(session.player):
        session.send("A teleportation anchor prevents the memory from taking hold.")
        return True
    _transfer(session,DREAM,"&MThe mirror draws you into a deep genjutsu sleep. The Warring States era rises around you. Type WAKE outside combat to return.&x")
    return True

def wake(session):
    if not in_dream(getattr(session.player,'room_vnum',None)):
        return False
    if _busy(session):
        session.send("You cannot wake from the memory while fighting or casting.")
        return True
    import whirlpool_fuinjutsu
    if whirlpool_fuinjutsu.blocks_teleport(session.player):
        session.send("A teleportation anchor prevents you from leaving the memory.")
        return True
    _transfer(session,RELIC_ROOM,"&CThe battlefield dissolves. You awaken beside the ancient war mirror.&x")
    return True

def defeat_destination(player):
    import world
    if in_dream(player.room_vnum) and world.WORLD.get(RELIC_ROOM):
        return RELIC_ROOM
    return None

def plan(state,registry,custom,spawns):
    import world,combat,olc,mainland_road_names
    state,registry,custom,spawns=map(deepcopy,(state,registry,custom,spawns))
    meta=state.get("country_expansion_v1")
    if not meta or meta.get(MARKER):
        return (state,registry,custom,spawns),False
    area=next((a for a in registry.values() if (a.get("vnum_start"),a.get("vnum_end"))==(20501,30500)),None)
    if not area:
        raise ValueError("Mainland reservation missing")
    area["prototype"]=False
    rooms=state["rooms"]
    _,_,_,specs,_=mainland_road_names._catalog()
    # Grass/Fire woodland trail, away from the other higher-level areas.
    candidates=sorted(v for v in meta["retained"] if v in specs and specs[v][0]==4 and str(v) in rooms)
    ideal=round((len(candidates)-1)*.35)
    choice=next(((candidates[i],d) for i in sorted(range(len(candidates)),key=lambda i:(abs(i-ideal),i))
                 for d in CARDINAL if d not in rooms[str(candidates[i])]["exits"]),None)
    if not choice:
        raise ValueError("No free memorial crypt entrance")
    anchor,heading=choice
    def add_room(v,name,desc,sector,safe=False):
        if str(v) in rooms:
            raise ValueError(f"Memorial room occupied {v}")
        flags=["no_wander","safe"] if safe else []
        r=world.Room(v,name,desc,sector=sector,flags=flags,safe=safe)
        rooms[str(v)]=asdict(r)
    def link(a,d,b):
        rev=world.OPPOSITE_DIRECTION[d]
        if d in rooms[str(a)]["exits"] or rev in rooms[str(b)]["exits"]:
            raise ValueError(f"Memorial exit collision {a}:{d}")
        rooms[str(a)]["exits"][d]=b
        rooms[str(b)]["exits"][rev]=a
    coords={}
    for i,(name,desc,x,y) in enumerate(CRYPT_SCENES):
        v=CRYPT+i
        coords[x,y]=v
        add_room(v,f"{TITLE} - {name}",desc,"inside",True)
    link(anchor,heading,CRYPT)
    shift=CARDINAL.index(heading)
    for (x,y),v in coords.items():
        for dx,dy,d in ((1,0,"east"),(0,1,"north")):
            if (x+dx,y+dy) in coords:
                link(v,CARDINAL[(CARDINAL.index(d)+shift)%4],coords[x+dx,y+dy])
    add_room(DREAM,"Warring States - Fading Memory","The ancient battlefield takes shape around you. WAKE outside combat to return to the memorial crypt.","field",True)
    # Two-column woodland/warfield trails with alternating loop closures
    # and single narrow transitions between sections. No physical exit.
    for section,(name,lo,hi,names,descs,mobnames) in enumerate(SECTIONS):
        start=DREAM+1+section*10
        for j,(label,desc) in enumerate(zip(names,descs)):
            add_room(start+j,f"Warring States - {label}",desc+" The scene flickers like a memory.","field")
        for j in range(0,10,2):
            link(start+j,"east",start+j+1)
            if j<8:
                link(start+j,"north",start+j+2)
                if j in (0,4,6):
                    link(start+j+1,"north",start+j+3)
        if section==0:
            link(DREAM,"north",start)
        else:
            link(start-2,"north",start)
    # Place the commanders in the appropriate progression bands:
    # Tajima at the border, Butsuma at the camps, champion and Izuna
    # on separate branches of the final battlefield.
    for i,approach in enumerate((DREAM+20,DREAM+30,DREAM+38,DREAM+40)):
        bossroom=DREAM+41+i
        boss=BOSSES[i]
        add_room(bossroom,f"Warring States - {boss[2]}'s Battlefield",
                 f"{boss[2]} waits in a solitary clearing, a powerful memory from the ancient war.","field")
        rooms[str(bossroom)]["flags"].append("no_wander")
        link(approach,"east",bossroom)
    def verify(start,expected,external=None):
        seen={start};q=deque([start])
        while q:
            v=q.popleft()
            for d,dest in rooms[str(v)]["exits"].items():
                if rooms[str(dest)]["exits"].get(world.OPPOSITE_DIRECTION[d])!=v:
                    raise ValueError("Nonreciprocal memorial exit")
                if dest not in expected and dest!=external:
                    raise ValueError("Unexpected connection from memorial")
                if dest in expected and dest not in seen:
                    seen.add(dest);q.append(dest)
        if seen!=expected:
            raise ValueError("Disconnected memorial")
    verify(CRYPT,set(range(CRYPT,CRYPT+8)),anchor)
    verify(DREAM,set(range(DREAM,DREAM+DREAM_COUNT)))
    group=meta["groups"]["mainland"]
    group["targets"][str(CRYPT)]=TITLE
    group["allowed"]=sorted(set(group["allowed"])|set(range(CRYPT,CRYPT+8)))
    meta["signs"][str(anchor)]="mainland"
    rooms[str(anchor)]["description"]+=" A weathered memorial sign points "+heading+" toward the Warring States Memorial Crypt."
    def insert(table_name,v,obj):
        for table in (state.setdefault(table_name,{}),custom.setdefault(table_name,{})):
            if str(v) in table:
                raise ValueError(f"Memorial {table_name} VNUM occupied {v}")
            table[str(v)]=deepcopy(obj)
    def mob(v,place,name,level,cls,element,patrol=(),balance=None,loot=None):
        t=combat.default_template(v,name)
        t.update(level=level,auto_balance=True,respawns=True,ryo_reward=level*2,gold=level*2,
                 primary_class=cls,leveling_element=element,leveling_spawn_room=place,
                 roadside_patrol_vnums=list(patrol),act_flags=["Npc","Wander" if patrol else "Sentinel"])
        if balance:
            t["leveling_balance"]=balance
        if loot:
            t["mob_programs"]=[{"trigger":"death","action":"drop_chance","args":f"5 {loot}"}]
        insert("mobs",v,t)
        p=f"mob:{v}:{place}"
        points=spawns.setdefault("points",{})
        if p in points:
            raise ValueError(f"Memorial spawn occupied {p}")
        points[p]={"kind":"mob","vnum":v,"room_vnum":place,"total_cap":1,"per_period_cap":1}
    styles=(("ninjutsu","fire"),("taijutsu","earth"),("bukijutsu","wind"),
            ("ninjutsu","water"),("genjutsu","lightning"),("bukijutsu","earth"))
    for i,(_,lo,hi,_,_,names) in enumerate(SECTIONS):
        places=list(range(DREAM+1+i*10,DREAM+11+i*10))
        for j,place in enumerate(places):
            level=lo+round((hi-lo)*j/9)
            for k,name in enumerate(names):
                cls,element=styles[k]
                mob(27301+i*60+j*6+k,place,name,level,cls,element,places)
    for i,(v,item_v,name,level,cls,element,balance,relic,kind,slot,weapon,bonus) in enumerate(BOSSES):
        o=olc.default_object(item_v,relic)
        o.update(item_type=kind,wear_loc=slot,weapon_type=weapon,level=level,rarity="rare",
                 extra_flags=["AutoBalance"],cost=level*200,stat_bonuses=bonus,
                 description="A relic drawn from the ancient memory of the Warring States era.")
        insert("items",item_v,o)
        mob(v,DREAM+41+i,name,level,cls,element,balance=balance,loot=item_v)
    meta[MARKER]=True
    return (state,registry,custom,spawns),True

def install_once():
    import storage,shutil,tempfile
    from pathlib import Path
    output,changed=plan(storage.load_world_state(),storage.load_areas(),storage.load_custom_templates(),storage.load_spawn_points())
    if not changed:
        return False
    root=Path(storage.DATA_DIR)
    backup=Path(tempfile.mkdtemp(prefix="before-warring-states-",dir=root))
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
    print("[Mainland] Warring States Memorial Crypt installed.")
    return True
