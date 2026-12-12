"""Persistent mutual village relations and border access."""
import json
import os
import data_villages

STATES = ("allied", "neutral", "hostile")

def village_at(vnum):
    import areas
    area = areas.find_area_for_vnum(vnum)
    if not area:
        return None
    name = area.name.casefold()
    for key, info in data_villages.VILLAGES.items():
        if name in {key, str(info.get("area_key", "")).casefold(), info["village_name"].casefold()}:
            return key
    return None

def _path():
    import storage
    return os.path.join(storage.DATA_DIR, "village_diplomacy.json")

def _load():
    try:
        with open(_path(), encoding="utf-8") as file:
            data = json.load(file)
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, ValueError, OSError):
        return {}

def _key(a,b):
    return "|".join(sorted((a,b)))

def relation(a,b):
    if not a or not b:
        return "neutral"
    if a == b:
        return "home"
    value = _load().get(_key(a,b))
    if value in STATES:
        return value
    va = data_villages.VILLAGES.get(a,{})
    vb = data_villages.VILLAGES.get(b,{})
    if b in va.get("enemy_villages",[]) or a in vb.get("enemy_villages",[]):
        return "hostile"
    if b in va.get("ally_villages",[]) or a in vb.get("ally_villages",[]):
        return "allied"
    return "neutral"

def set_relation(a,b,state):
    if a == b or a not in data_villages.VILLAGES or b not in data_villages.VILLAGES or state not in STATES:
        raise ValueError("Choose two different villages and allied, neutral or hostile.")
    import storage
    data = _load()
    data[_key(a,b)] = state
    data.setdefault("_proposals",{}).pop(_key(a,b),None)
    storage.ensure_dirs()
    storage._atomic_write_json(_path(),data)

def staff(session):
    return getattr(getattr(session,"account",None),"staff_level","player") not in (None,"player")

def entry_denial(session,destination):
    if staff(session):
        return ""
    player = session.player
    import regional_temples
    temple_denial = regional_temples.denial(session,destination)
    if temple_denial:
        return temple_denial
    village = village_at(destination)
    if not village:
        return ""
    if village == getattr(player,"village",None):
        return ""
    name = data_villages.VILLAGES[village]["village_name"]
    if relation(getattr(player,"village",None),village) != "allied":
        return f"The border guard blocks your way. {name} only admits its own shinobi and allies."
    import criminal_reputation
    if criminal_reputation.points(player,village) >= 250:
        return f"The border guard recognizes you as wanted in {name} and denies entry."
    return ""

def enforce_presence(session):
    """Fail-safe for forced movement, old saves and revoked alliances."""
    player = session.player
    if not getattr(player,"village",None) or staff(session):
        return False
    denial = entry_denial(session,player.room_vnum)
    if not denial:
        return False
    import world
    home = data_villages.VILLAGES.get(player.village,{}).get("starting_room_vnum")
    if home is None or not world.WORLD.get(home) or home == player.room_vnum:
        return False
    opponent = getattr(session,"pvp_target",None)
    if opponent and getattr(opponent,"pvp_target",None) is session:
        opponent.pvp_target = None
    session.pvp_target = None
    session.combat_target = None
    session.pending_cast = None
    session.pending_action = None
    player.room_vnum = home
    session.send(denial + " You are escorted back to your home village.")
    return True

def _save_proposals(data):
    import storage
    storage.ensure_dirs()
    storage._atomic_write_json(_path(),data)

def command(session,args):
    player = session.player
    if args and args[0].lower() == "set":
        import olc
        if not olc._require_admin(session):
            return
        if len(args) != 4:
            session.send("Usage: diplomacy set <village> <village> <allied|neutral|hostile>")
            return
        a,b = (data_villages.resolve_village_key(v) for v in args[1:3])
        try:
            set_relation(a,b,args[3].lower())
        except (ValueError, OSError) as error:
            session.send(str(error))
            return
        session.send(f"Diplomacy updated: {a} and {b} are {args[3].lower()}.")
        return
    if args and args[0].lower() in ("propose","accept","decline","neutral","hostile"):
        if not getattr(player,"is_kage",False):
            session.send("Only an appointed village Kage may negotiate diplomacy.")
            return
        if len(args)!=2:
            session.send("Usage: diplomacy propose|accept|decline|neutral|hostile <village>")
            return
        a=player.village
        b=data_villages.resolve_village_key(args[1])
        if not b or not a or a==b:
            session.send("Choose another valid village.")
            return
        action=args[0].lower()
        data=_load()
        offers=data.setdefault("_proposals",{})
        key=_key(a,b)
        try:
            if action in ("neutral","hostile"):
                set_relation(a,b,action)
            elif action=="propose":
                if relation(a,b)=="allied":
                    session.send("Your villages are already allied.")
                    return
                if offers.get(key)==b:
                    session.send("They have already proposed an alliance. Use DIPLOMACY ACCEPT.")
                    return
                offers[key]=a
                _save_proposals(data)
            elif action in ("accept","decline"):
                if offers.get(key)!=b:
                    session.send("No incoming alliance proposal from that village.")
                    return
                if action=="accept":
                    set_relation(a,b,"allied")
                else:
                    offers.pop(key,None)
                    _save_proposals(data)
        except (ValueError,OSError) as error:
            session.send(str(error))
            return
        session.send(f"Diplomacy: {action} recorded for {a} and {b}.")
        return
    lines = ["&WVillage diplomacy:&x"]
    if getattr(player,"is_kage",False):
        offers=_load().get("_proposals",{})
        for key,sender in offers.items():
            pair=key.split("|")
            if player.village in pair and len(pair)==2:
                other=next(v for v in pair if v!=player.village)
                lines.append(f"  {'Outgoing' if sender==player.village else 'Incoming'} alliance proposal: {other}")
        lines.append("Kage: DIPLOMACY PROPOSE/ACCEPT/DECLINE/NEUTRAL/HOSTILE <village>")
    for key,info in data_villages.VILLAGES.items():
        if key == player.village or not info.get("hidden_at_creation") or staff(session):
            lines.append(f"  {info['village_name']}: {relation(player.village,key).title()}")
    session.send("\n".join(lines))
