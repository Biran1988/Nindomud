"""Opt-in in-character scenes and cosmetic participation progression."""
import time

DAY=86400
CAP=10
INTERVAL=300

def command(session,args):
    p=session.player
    sub=args[0].lower() if args else "status"
    if sub in ("on","off"):
        p.roleplay_enabled=sub=="on"
        import storage
        storage.save_player(p)
        session.send(f"Roleplay mode {sub.upper()}.")
        return
    if sub in ("say","emote"):
        if not getattr(p,"roleplay_enabled",False):
            session.send("Enable roleplay first with RP ON.")
            return
        message=" ".join(args[1:]).strip()
        if not message or len(message)>500:
            session.send("Write an in-character message (1–500 characters).")
            return
        import commands,chat_moderation
        if commands._is_silenced(session) or chat_moderation.record_and_check_spam(session):
            return
        message=chat_moderation.censor(message)
        line=f"&p[IC]&x {p.name} "+(f"says, '{message}'" if sub=="say" else message)
        session.send(line)
        session.broadcast_room(line,exclude_self=True)
        _credit(session,message)
        return
    if sub=="profile":
        session.send(f"&W{p.name} — Roleplay profile&x\n"+(p.description or "No description yet.")+"\n"+(p.biography or "No biography yet."))
        return
    points=getattr(p,"roleplay_points",0)
    title="Storyteller" if points>=250 else "Roleplayer" if points>=100 else "Participant" if points>=25 else "Newcomer"
    session.send(f"Roleplay: {'ON' if getattr(p,'roleplay_enabled',False) else 'OFF'} | {points} points ({title})\nRP ON/OFF | RP SAY <speech> | RP EMOTE <action> | RP PROFILE. DESCRIPTION and BIOGRAPHY edit your profile. Points are cosmetic only.")

def _credit(session,message):
    p=session.player
    if len(message)<20:
        return
    now=time.time()
    day=int(now)//DAY
    if getattr(p,"roleplay_day",-1)!=day:
        p.roleplay_day=day
        p.roleplay_today=0
    if p.roleplay_today>=CAP or now-getattr(p,"roleplay_last_at",0)<INTERVAL:
        return
    account=getattr(session,"account",None)
    own=getattr(p,"account_name",None) or getattr(account,"username",None) or getattr(account,"name",None)
    if not own:
        return
    witnesses=[s for s in session.active_sessions() if s is not session and getattr(s,"player",None)
               and s.player.room_vnum==p.room_vnum and getattr(s.player,"roleplay_enabled",False)
               and (getattr(s.player,"account_name",None) or getattr(getattr(s,"account",None),"username",None) or getattr(getattr(s,"account",None),"name",None)) not in (None,own)]
    if not witnesses or message.casefold()==getattr(p,"roleplay_last_message",""):
        return
    p.roleplay_points+=1
    p.roleplay_today+=1
    p.roleplay_last_at=now
    p.roleplay_last_message=message.casefold()
    import storage
    storage.save_player(p)
    session.send("&G+1 roleplay point.&x")
