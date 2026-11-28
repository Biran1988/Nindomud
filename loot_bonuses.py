"""One persistent, independently rolled bonus on ordinary dropped equipment."""
import random
import re

DROP_CHANCE = 15
_PATTERN = re.compile(r" \[loot:(keen|forceful|guardian):(\d{1,2})\]", re.IGNORECASE)
LABELS = {"keen": "Keen", "forceful": "Forceful", "guardian": "Guardian"}
STATS = {"keen": "hitroll", "forceful": "damroll", "guardian": "armor_class"}

def base(item):
    return _PATTERN.sub("",item) if isinstance(item,str) else item

def _prototype(item):
    import olc
    import ninja_arts
    name = ninja_arts.base_item(base(item)).casefold()
    matches = [p for p in olc.OBJECT_TEMPLATES.values()
               if str(p.get("short_desc","")).casefold()==name]
    return matches[0] if len(matches)==1 else None

def bonus(item):
    if not isinstance(item,str):
        return None
    matches=list(_PATTERN.finditer(item))
    if len(matches)!=1:
        return None
    kind=matches[0].group(1).lower()
    value=int(matches[0].group(2))
    proto=_prototype(item)
    if not proto or not 1<=value<=10:
        return None
    if proto.get("item_type") != ("armor" if kind=="guardian" else "weapon"):
        return None
    return kind,value

def stat(item,key):
    result=bonus(item)
    return result[1] if result and STATS[result[0]]==key else 0

def roll(item,rng=random):
    if not isinstance(item,str) or _PATTERN.search(item):
        return item
    proto=_prototype(item)
    if not proto or proto.get("craft_materials") or proto.get("item_type") not in ("weapon","armor"):
        return item
    if rng.randint(1,100)>DROP_CHANCE:
        return item
    kind=rng.choice(("keen","forceful")) if proto["item_type"]=="weapon" else "guardian"
    level=max(1,int(proto.get("level",proto.get("level_requirement",1)) or 1))
    cap=min(10,2+level//30)
    return f"{item} [loot:{kind}:{rng.randint(1,cap)}]"

def description(item):
    result=bonus(item)
    if not result:
        return ""
    kind,value=result
    return f"{LABELS[kind]} (+{value} {STATS[kind].replace('_',' ').title()})"
