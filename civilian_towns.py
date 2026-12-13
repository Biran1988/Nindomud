"""Public mainland settlements, specialist trading and existing casino games."""
from copy import deepcopy
from dataclasses import asdict
from collections import deque
import mainland_road_names, fishing, farming

MARKER="civilian_towns_15_592"
BAMBOO,SHUKUBA,TANZAKU=24501,24541,24561
RECEPTION,BATH=SHUKUBA+3,SHUKUBA+8
MASTER=24701
MASTER_PRICE=500000
MASTER_ROD_PRICE=MASTER_PRICE//2
CARDINAL=("north","east","south","west")
# Label, description, x, y. A compact street network, not a maze.
BAMBOO_ROOMS=(
 ("Village Entrance","Bamboo fences frame a peaceful rural settlement.",0,0),
 ("Market Lane","Baskets of produce line the lane.",0,1),
 ("Market Square","Farmers and fishers meet beside a bamboo pavilion.",0,2),
 ("Fish Exchange","A wholesaler pays 50% more than ordinary food shops for raw catches.",-1,2),
 ("Produce Exchange","A crop buyer pays 50% more than ordinary farming shops for raw harvests.",1,2),
 ("Seed Shop","Drawers of seeds line the counter.",1,1),
 ("Basic Tool Shop","Basic gathering tools hang on the walls.",-1,1),
 ("Timber Merchant","Cut wood and timber samples fill the shed.",-2,2),
 ("Ore Buyer","Crates of ore wait to be weighed.",2,2),
 ("Gem Dealer","A magnifying lens rests beside gemstone scales.",2,3),
 ("Cooking Stall","A hot hearth welcomes traveling cooks.",-1,3),
 ("Bamboo Grove","Tall bamboo sways above a footpath.",0,3),
 ("Farm Plot","Rich soil has been prepared for planting.",1,3),
 ("Irrigated Field","A channel carries water between neat rows.",1,4),
 ("Riverbank","A quiet river winds beside the village.",0,4),
 ("Fishing Jetty","A platform extends over clear water.",-1,4),
 ("Farmer's Cottage","A tidy cottage stands beside the fields.",2,4),
 ("Master Tool Merchant","Masterwork Chakra Steel Heartwood fishing rods cost 250,000 ryo. Other masterwork tools cost 500,000 ryo each. Normal profession level requirements apply.",-2,3),
 ("Village Storehouse","Villagers stack sacks for market day.",0,5),
 ("Travelers' Rest","A shaded veranda overlooks the river.",-1,5),
)
SHUKUBA_ROOMS=(
 ("Town Entrance","Lanterns welcome visitors to the hospitality district.",0,0),
 ("Main Street","Paper lanterns hang above a busy street.",0,1),
 ("Town Square","Travelers pause beside a public well.",0,2),
 ("Inn Reception","A healing bath costs 100 ryo. Type INN ENTER to bathe.",-1,2),
 ("Guest Room","Clean futons provide shelter.",-2,2),
 ("Noodle Shop","Fresh ramen and tea are served at a counter.",1,1),
 ("Tea House","Travelers exchange stories over tea.",1,2),
 ("Postal Office","A mailman sorts letters and parcels.",0,3),
 ("Healing Bathhouse","Warm mineral water soothes tired travelers.",-1,3),
 ("Supply Stall","A merchant sells traveling provisions.",1,3),
)
TANZAKU_ROOMS=(
 ("Town Entrance","Colorful signs welcome visitors to a lively entertainment town.",0,0),
 ("Lantern Avenue","Lanterns illuminate the avenue.",0,1),
 ("Entertainment Square","Travelers gather around a bustling plaza.",0,2),
 ("Casino Entrance","A grand entrance opens into the gaming halls.",0,3),
 ("Grand Casino Lobby","Signs point to slots, dice and roulette rooms.",0,4),
 ("Central Gaming Hall","Attendants tend tables beneath painted ceilings.",0,5),
 ("Festival Arcade","Wooden stalls display carnival attractions.",0,6),
 ("Cherry Slots Hall","Rows of cherry-themed machines line the wall.",-1,4),
 ("Bell Slots Hall","Brass bells adorn rows of slot machines.",-2,4),
 ("Seven Slots Hall","Painted sevens decorate the machines.",-2,5),
 ("Bar Slots Hall","A row of machines sits beneath red lanterns.",-1,5),
 ("Lucky Cat Slots Hall","Decorative lucky cats watch over the machines.",-1,6),
 ("Moonlight Slots Hall","Silver lanterns cast soft light across the machines.",-2,6),
 ("Chou-Han Dice Hall","Seated guests watch dealers shake dice cups.",1,4),
 ("Bamboo Dice Room","Bamboo mats surround low dice tables.",2,4),
 ("Crimson Dice Room","Scarlet curtains frame the tables.",1,5),
 ("Golden Dice Room","Golden screens enclose dice tables.",2,5),
 ("Roulette Salon","A croupier tends the mission-point roulette wheel.",1,6),
 ("Eastern Roulette Room","An ornate wheel stands beneath a screen.",2,6),
 ("Festival Toy Shop","Bright wooden toys crowd the shelves.",-1,2),
 ("Mask Shop","Decorative festival masks hang from hooks.",-2,2),
 ("Novelty Emporium","Unusual souvenirs and wind-up toys fill cases.",-2,3),
 ("Lucky Charm Shop","Keepsakes hang on red cords.",-1,3),
 ("Street Food Stall","Rice balls and hot tea are offered to passersby.",1,1),
 ("Restaurant","A cook serves meals in a busy dining room.",2,1),
 ("Tea Garden","Small tables overlook a courtyard.",1,2),
 ("Festival Stage","Performers entertain visitors beneath banners.",2,2),
 ("Souvenir Avenue","Travelers browse displays of regional keepsakes.",-1,1),
 ("Paper Goods Shop","Origami, painted fans and lanterns fill shelves.",-2,1),
 ("Travelers' Inn","Clean rooms welcome visitors after a journey.",1,3),
 ("Guest Quarters","Simple bedding fills quiet lodging.",2,3),
 ("West Market Gate","The western lane opens onto the festival district.",-3,2),
 ("Puppet Workshop","Handmade puppets line the workbench.",-3,3),
 ("Prize Gallery","Decorative collectibles are on display.",-3,4),
 ("Quiet Courtyard","A stone bench offers a break from the crowds.",-3,5),
)
TOWNS=(("Bamboo Village",4,.58,BAMBOO,BAMBOO_ROOMS),
       ("Shukuba Town",10,.42,SHUKUBA,SHUKUBA_ROOMS),
       ("Tanzaku Town",9,.48,TANZAKU,TANZAKU_ROOMS))
TOYS=(
 ("A Wooden Spinning Top",15),("A Bamboo Whistle",10),("A Kendama Toy",30),
 ("A Painted Wooden Yo-Yo",25),("A Fox Festival Mask",80),("A Toad Festival Mask",80),
 ("A Tanuki Festival Mask",80),("A Wind-Up Frog",100),("A Toy Ninja Puppet",120),
 ("A Miniature Wooden Cart",60),("A Ceramic Lucky Cat",100),("A Red Lucky Charm",35),
 ("A Silver Bell Charm",45),("A Decorative Paper Fan",30),("An Origami Crane",10),
 ("A Painted Paper Lantern",55),("A Wooden Shuriken Toy",25),("A Plush Toad",90),
 ("A Plush Nine-Tailed Fox",150),("A Miniature Hokage Monument",200),
 ("A Tiny Gambling Dice Set",40),("A Souvenir Snow Globe",120),("A Painted Kokeshi Doll",85),
 ("A Miniature Festival Drum",60),
)
TOOL_IDS=(20005,20103,20203,32,35,38)
TOOL_KINDS=("rod","pickaxe","axe","hoe","pot","chisel")
BASIC=(20000,20100,20200,20802,20500,20803)
FOOD=(9705,9706,9707,9708)

def premium_accepts(template,item):
    """None means ordinary shop behavior; exact harvested names prevent arbitrage."""
    role=template.get("bamboo_buyer")
    if role=="fish":
        return item.casefold() in {n.casefold() for n,*_ in fishing.FIND_TABLE}
    if role=="farm":
        names={n.casefold() for n,*_ in farming.FIND_TABLE}
        names.update(r[0].casefold() for r in farming.CROPS.values())
        return item.casefold() in names
    return None

def buy_price(shopkeeper,vnum,obj,normal):
    import combat,data_crafting
    t=combat.MOB_TEMPLATES.get(getattr(shopkeeper,"template_vnum",None),{})
    if (t.get("bamboo_master_tools") or t.get("kinto_tools")) and obj.get("short_desc") in {
        data_crafting.job_tool_name(k,"chakra") for k in TOOL_KINDS}:
        if obj.get("short_desc")==data_crafting.job_tool_name("rod","chakra"):
            return MASTER_ROD_PRICE
        return max(MASTER_PRICE,normal)
    return normal

def master_stock(template,objects):
    """Reuse exact existing prototypes instead of duplicate names or global repricing."""
    import data_crafting
    if not template.get("bamboo_master_tools"):
        return None
    stock=[]
    for kind,preferred in zip(TOOL_KINDS,TOOL_IDS):
        name=data_crafting.job_tool_name(kind,"chakra")
        matches=[v for v,o in objects.items() if o.get("item_type")=="tool"
                 and o.get("short_desc")==name]
        if matches:
            stock.append(preferred if preferred in matches else min(matches))
    return stock

def plan(state,registry,custom,spawns):
    import world,combat,olc,data_crafting
    state,registry,custom,spawns=map(deepcopy,(state,registry,custom,spawns))
    meta=state.get("country_expansion_v1")
    if not meta:
        return (state,registry,custom,spawns),False
    if meta.get(MARKER):
        # Update only the original price notice on already installed worlds.
        room=state.get("rooms",{}).get(str(BAMBOO+17),{})
        if room.get("name")=="Bamboo Village - Master Tool Merchant" and "Masterwork Chakra Steel Heartwood tools cost 500,000 ryo each. Normal profession level requirements apply." in room.get("description",""):
            room["description"]=room["description"].replace("Masterwork Chakra Steel Heartwood tools cost 500,000 ryo each. Normal profession level requirements apply.","Masterwork Chakra Steel Heartwood fishing rods cost 250,000 ryo. Other masterwork tools cost 500,000 ryo each. Normal profession level requirements apply.")
            return (state,registry,custom,spawns),True
        return (state,registry,custom,spawns),False
    rooms=state["rooms"]
    area=next(a for a in registry.values() if a.get("vnum_start")==20501 and a.get("vnum_end")==30500)
    area["prototype"]=False
    area["prototype_owner"]=""
    _,_,_,specs,_=mainland_road_names._catalog()
    group=meta["groups"]["mainland"]
    def link(a,d,b):
        rev=world.OPPOSITE_DIRECTION[d]
        if d in rooms[str(a)]["exits"] or rev in rooms[str(b)]["exits"]:
            raise ValueError(f"Town exit conflict {a}:{d}")
        rooms[str(a)]["exits"][d]=b
        rooms[str(b)]["exits"][rev]=a
    for title,route,fraction,base,scenes in TOWNS:
        candidates=sorted(v for v in meta["retained"] if v in specs and specs[v][0]==route and str(v) in rooms)
        ideal=round((len(candidates)-1)*fraction)
        anchor,heading=next((candidates[i],d) for i in sorted(range(len(candidates)),key=lambda i:(abs(i-ideal),i))
                            for d in CARDINAL if d not in rooms[str(candidates[i])]["exits"])
        ids=list(range(base,base+len(scenes)))
        coords={}
        for v,(label,desc,x,y) in zip(ids,scenes):
            if str(v) in rooms or (x,y) in coords:
                raise ValueError(f"Occupied town room or duplicate coordinate {v}")
            coords[x,y]=v
            biome={BAMBOO+11:"forest",BAMBOO+12:"plains",BAMBOO+13:"plains",
                   BAMBOO+14:"river",BAMBOO+15:"river"}.get(v,"none")
            flags=["safe"]+(["biome_"+biome] if biome!="none" else [])
            if v==BATH:
                flags.append("accelerated_healing")
            indoor=any(word in label for word in ("Shop","Hall","Room","Exchange","Cottage","Office","Reception","Bathhouse","Merchant","Buyer","Dealer","Inn","Lobby","Emporium","Workshop","Gallery","Restaurant","Quarters","Salon","Storehouse"))
            r=world.Room(v,f"{title} - {label}",desc,sector="inside" if indoor else "field",
                         flags=flags,biome=biome,safe=True)
            rooms[str(v)]=asdict(r)
        link(anchor,heading,base)
        shift=CARDINAL.index(heading)
        for (x,y),v in coords.items():
            for dx,dy,d in ((1,0,"east"),(0,1,"north")):
                other=coords.get((x+dx,y+dy))
                if other is not None and BATH not in (v,other):
                    link(v,CARDINAL[(CARDINAL.index(d)+shift)%4],other)
        if title=="Shukuba Town":
            rooms[str(BATH)]["exits"]["outside"]=RECEPTION
        rooms[str(anchor)]["description"]+=f" A sign points {heading} toward {title}."
        group["targets"][str(base)]=title
        group["allowed"]=sorted(set(group["allowed"])|set(ids)-{BATH})
        meta["signs"][str(anchor)]="mainland"
        seen={base};q=deque([base])
        while q:
            v=q.popleft()
            for d,dest in rooms[str(v)]["exits"].items():
                if rooms[str(dest)]["exits"].get(world.OPPOSITE_DIRECTION[d])!=v:
                    raise ValueError(f"Nonreciprocal town exit {v}:{d}")
                if dest in ids and dest not in seen:
                    seen.add(dest);q.append(dest)
        if seen!=set(ids)-{BATH}:
            raise ValueError(f"Disconnected {title}")
    def item(v,name,price,**fields):
        t=olc.default_object(v,name)
        t.update(cost=price,item_type="misc",**fields)
        for target in (state.setdefault("items",{}),custom.setdefault("items",{})):
            if str(v) in target:
                raise ValueError(f"Occupied town object {v}")
            target[str(v)]=deepcopy(t)
    for i,(name,price) in enumerate(TOYS):
        item(24801+i,name,price,description="A decorative souvenir from Tanzaku. It grants no combat bonuses.")
    # The three classic tool prototypes are registered by content.populate.
    # For the other three reuse existing exact names, or add a nonconflicting
    # fallback if the legacy 30-38 reservation contains builder objects.
    for i,kind in enumerate(TOOL_KINDS[3:],3):
        name=data_crafting.job_tool_name(kind,"chakra")
        objects={**state.get("items",{}),**custom.get("items",{})}
        if any(o.get("short_desc")==name and o.get("item_type")=="tool" for o in objects.values()):
            continue
        preferred=TOOL_IDS[i]
        v=preferred if str(preferred) not in objects else 24840+i
        t=olc.default_object(v,name)
        t.update(item_type="tool",wear_loc="tool",cost=data_crafting.TOOL_RECIPES["chakra"]["price"],
                 max_uses=data_crafting.TOOL_RECIPES["chakra"]["uses"])
        for target in (state.setdefault("items",{}),custom.setdefault("items",{})):
            if str(v) in target:
                raise ValueError(f"Occupied master tool object {v}")
            target[str(v)]=deepcopy(t)
    def mob(v,name,room,flags=(),**fields):
        t=combat.default_template(v,name)
        t.update(level=1,auto_balance=False,hit_dice="1d1+9999",damage_dice="0d1+0",
                 act_flags=["Npc","Sentinel","Immortal",*flags],respawns=True,
                 experience_reward=0,ryo_reward=0,gold=0,**fields)
        for target in (state.setdefault("mobs",{}),custom.setdefault("mobs",{})):
            if str(v) in target:
                raise ValueError(f"Occupied town NPC {v}")
            target[str(v)]=deepcopy(t)
        key=f"mob:{v}:{room}"
        points=spawns.setdefault("points",{})
        if key in points:
            raise ValueError(f"Occupied town spawn {key}")
        points[key]={"kind":"mob","vnum":v,"room_vnum":room,"total_cap":1,"per_period_cap":1}
    def shop(v,name,room,kind="ShopGeneral",stock=(),**fields):
        mob(v,name,room,("Shopkeeper",kind),shop_items=list(stock),**fields)
    shop(MASTER,"the Bamboo master tool merchant",BAMBOO+17,stock=TOOL_IDS,bamboo_master_tools=True)
    shop(24702,"the Bamboo fish wholesaler",BAMBOO+3,"ShopFood",bamboo_buyer="fish")
    shop(24703,"the Bamboo produce wholesaler",BAMBOO+4,"ShopFarming",bamboo_buyer="farm")
    shop(24704,"the Bamboo seed merchant",BAMBOO+5,stock=farming.SEED_VNUMS.values())
    shop(24705,"the Bamboo tool merchant",BAMBOO+6,stock=BASIC)
    shop(24706,"the Bamboo timber merchant",BAMBOO+7,"ShopLumberjack")
    shop(24707,"the Bamboo ore buyer",BAMBOO+8,"ShopMining")
    shop(24708,"the Bamboo gem dealer",BAMBOO+9,"ShopGemcutter")
    shop(24709,"the Bamboo cook",BAMBOO+10,"ShopFood",FOOD)
    mob(24710,"a Bamboo farmer",BAMBOO+16)
    mob(24711,"the Shukuba innkeeper",RECEPTION)
    shop(24712,"the Shukuba noodle vendor",SHUKUBA+5,"ShopFood",FOOD)
    shop(24713,"the Shukuba tea merchant",SHUKUBA+6,"ShopFood",(9708,))
    mob(24714,"the Shukuba mailman",SHUKUBA+7)
    shop(24715,"the Shukuba supply merchant",SHUKUBA+9,stock=FOOD)
    # Existing commands support all three games at a gambler NPC. Mark
    # each themed dealer so command availability matches its room.
    for i in range(7,19):
        game="slots" if i<=12 else "gamble" if i<=16 else "roulette"
        mob(24720+i,f"the Tanzaku {TANZAKU_ROOMS[i][0].lower()} attendant",TANZAKU+i,
            gambler=True,town_game=game)
    for j,(room,indices) in enumerate(((19,(0,1,2,3)),(20,(4,5,6)),(21,(7,8,9,17,18)),
                                      (22,(10,11,12)),(28,(13,14,15)),(32,(16,22,23)),
                                      (33,(19,20,21)))):
        shop(24745+j,f"the Tanzaku {TANZAKU_ROOMS[room][0].lower()} merchant",TANZAKU+room,
             stock=[24801+i for i in indices])
    for j,room in enumerate((23,24,25)):
        shop(24755+j,"a Tanzaku food vendor",TANZAKU+room,"ShopFood",FOOD)
    for j,room in enumerate((1,2,6,26,27,29,30,31,34)):
        mob(24760+j,"a Tanzaku "+("innkeeper" if room==29 else "festival visitor"),TANZAKU+room)
    meta[MARKER]=True
    return (state,registry,custom,spawns),True

def install_once():
    import storage,shutil,tempfile
    from pathlib import Path
    output,changed=plan(storage.load_world_state(),storage.load_areas(),storage.load_custom_templates(),storage.load_spawn_points())
    if not changed:
        return False
    root=Path(storage.DATA_DIR)
    backup=Path(tempfile.mkdtemp(prefix="before-civilian-towns-",dir=root))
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
    print("[Mainland] Installed Bamboo, Shukuba and Tanzaku.")
    return True
