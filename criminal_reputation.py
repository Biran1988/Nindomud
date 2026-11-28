"""Separate village-specific criminal points and loyalty consequences."""
import data_villages
import village_diplomacy

def points(player,village):
    return max(0,getattr(player,"criminal_reputation",{}).get(village,0))

def standing(value):
    if value >= 500: return "Enemy of the Village"
    if value >= 250: return "Wanted"
    if value >= 100: return "Hostile"
    if value >= 25: return "Suspect"
    return "Clear"

def offense(session,village,amount):
    if village not in data_villages.VILLAGES or village_diplomacy.staff(session):
        return
    p = session.player
    if not hasattr(p,"criminal_reputation"):
        return
    p.criminal_reputation[village] = points(p,village) + amount
    p.village_reputation[village] = p.village_reputation.get(village,0) - amount
    session.send(f"&RCrime recorded in {data_villages.VILLAGES[village]['village_name']}: +{amount} criminal points ({standing(points(p,village))}); loyalty -{amount}.&x")
    import storage
    storage.save_player(p)

def mob_defeat(session,mob,template):
    flags = (template or {}).get("act_flags",[])
    if "VillageGuard" not in flags and "Garrison" not in flags:
        return
    village = (template or {}).get("crime_village") or village_diplomacy.village_at(mob.room_vnum)
    if village:
        offense(session,village,50)

def pvp_defeat(winner_session,loser_session):
    import pvp_organizations
    if pvp_organizations.is_accepted_duel(winner_session,loser_session):
        return
    winner,loser = winner_session.player,loser_session.player
    if getattr(winner_session,"_crime_initiator",None) is not loser_session:
        return
    village = getattr(loser,"village",None)
    if village_diplomacy.relation(getattr(winner,"village",None),village) in ("home","allied") and points(loser,village) < 250:
        offense(winner_session,village,100)

def command(session,args):
    player = session.player
    if args and args[0].lower() == "pardon":
        import olc,storage
        if not olc._require_admin(session):
            return
        if len(args)!=3:
            session.send("Usage: criminal pardon <player> <village>")
            return
        village = data_villages.resolve_village_key(args[2])
        target = next((s.player for s in session.active_sessions() if s.player and s.player.name.casefold()==args[1].casefold()),None)
        if not village or target is None:
            session.send("Choose a valid village and online player.")
            return
        target.criminal_reputation.pop(village,None)
        storage.save_player(target)
        session.send(f"Criminal record cleared for {target.name} in {village}. Loyalty is unchanged.")
        return
    records = getattr(player,"criminal_reputation",{})
    lines = ["&WCriminal reputation:&x"]
    for key,value in sorted(records.items()):
        if value and key in data_villages.VILLAGES:
            lines.append(f"  {data_villages.VILLAGES[key]['village_name']}: {value} ({standing(value)})")
    if len(lines)==1:
        lines.append("No criminal record.")
    session.send("\n".join(lines))
