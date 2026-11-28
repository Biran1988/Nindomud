"""Stable pseudorandom daily item prices, different for each village.
UTC day + village + prototype ID makes the market restart-safe without
rewriting object prototypes or any existing data.
"""
import hashlib
import time
import village_diplomacy

DAY = 86400

def adjustment(village,vnum,now=None):
    if not village:
        return 0
    day = int(time.time() if now is None else now)//DAY
    seed = f"nindo-market-v1:{day}:{village}:{vnum}".encode()
    digest = hashlib.sha256(seed).digest()
    bucket = digest[0] % 100
    if bucket < 10:
        return -(10 + digest[1]%11)
    if bucket < 20:
        return 10 + digest[1]%11
    return 0

def price(player,base,vnum,now=None):
    if base <= 0:
        return base
    import village_reputation
    village = village_diplomacy.village_at(player.room_vnum)
    percent = adjustment(village,vnum,now)
    market = max(1,(int(base)*(100+percent)+99)//100)
    if village_diplomacy.relation(player.village,village) == "allied":
        return max(1,(market*95+99)//100)
    return village_reputation.shop_price(player,market)

def label(player,vnum):
    percent = adjustment(village_diplomacy.village_at(player.room_vnum),vnum)
    return f" &Y[Market {percent:+d}%]&x" if percent else ""

def command(session,args):
    import data_villages
    village = village_diplomacy.village_at(session.player.room_vnum)
    remaining = DAY-int(time.time())%DAY
    hours,minutes = divmod(remaining//60,60)
    name = data_villages.VILLAGES.get(village,{}).get("village_name","Outside village markets")
    session.send(f"&WMarket: {name}&x\nDaily rotation in {hours}h {minutes}m. About 10% of stocked items become 10–20% cheaper and 10% become 10–20% more expensive. LIST shows the current prices. NPC resale payouts are unchanged.")
