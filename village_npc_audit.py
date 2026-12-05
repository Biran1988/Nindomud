"""Targeted village NPC repairs; safe for an already installed world."""
from copy import deepcopy
from pathlib import Path
import re
import shutil
import tempfile
import storage

MARKER = '.village_npc_audit_15_560.json'
VILLAGES = {'stone': ('Stone','Iwagakure'), 'cloud': ('Cloud','Kumogakure'),
    'sand': ('Sand','Sunagakure'), 'grass': ('Grass','Kusagakure'),
    'rain': ('Rain','Amegakure'), 'waterfall': ('Waterfall','Takigakure'),
    'sound': ('Sound','Otogakure'), 'frost': ('Frost','Shimogakure'),
    'hotwater': ('Hot Water','Yugakure'), 'water': ('Mist','Kirigakure'),
    'moon': ('Moon','Tsukigakure'), 'whirlpool': ('Whirlpool','Uzushiogakure')}


def repair_template(template, village, role):
    """Only repair known copied fields; keep custom stock and other settings."""
    label, full_name = VILLAGES[village]
    if role == '6':
        template.update(training_dummy=True, auto_balance=False, level=1,
                        primary_class=None, hit_dice='1d1+999999', damage_dice='0d1+0',
                        hit_roll=-100, damage_roll=0, attacks=1, act_flags=['Npc','Sentinel'],
                        experience_reward=0, ryo_reward=0, gold=0, loot_items=[],
                        mob_programs=[], respawns=True, enabled=True, teacher='', gambler=False,
                        shop_items=[], shop_buys_categories=[])
    if role in ('20','21','22'):
        template['keywords'] = list(dict.fromkeys(word for keyword in template.get('keywords', [])
            for word in (label.lower().split() if keyword.casefold() == 'leaf' else [keyword])))
    if role == '2' and isinstance(template.get('description'), str):
        template['description'] = re.sub(r'\bLeaf flak jacket\b', label+' flak jacket', template['description'])
    if role == '1':
        for field in ('short_desc','long_desc'):
            if field in template:
                template[field] = template[field].replace('Village Village Leader','Village Leader').replace('Whirlpool Village Whirlpool Leader','Whirlpool Village Leader')
        if 'keywords' in template:
            template['keywords'] = list(dict.fromkeys(template['keywords']))
    # Colour codes are adjacent to the name, so a word-boundary replacement
    # would fail to match &GAkio&x. Keep the original script and its commands.
    for program in template.get('mob_programs', []):
        for field in ('script','args'):
            value = program.get(field)
            if not isinstance(value,str):
                continue
            if role == '1' and village == 'whirlpool':
                value = re.sub(r'\bIwagakure\b', full_name, value)
            if role == '11':
                name = template.get('short_desc','').split(' Sensei')[0]
                if name and re.fullmatch(r'[A-Za-z]+',name):
                    value = re.sub(r'(&G)(?:Iruka|Akio|Riku|Sora|Haru|Rei|Nagi|Kaito|Yuki|Ren|Kaien)(&x)(?= says,)',lambda m:m[1]+name+m[2],value)
            program[field] = value
    return template


def plan(state, custom):
    state, custom = deepcopy(state), deepcopy(custom)
    routes = state.get('country_expansion_v1',{}).get('village_clones',{})
    for village, route in routes.items():
        if village not in VILLAGES:
            continue
        for role,vnum in route['mob_map'].items():
            for source in (state.get('mobs',{}), custom.get('mobs',{})):
                if str(vnum) in source:
                    repair_template(source[str(vnum)],village,str(role))
    return state,custom


def install_once():
    dest=Path(storage.DATA_DIR)
    if (dest/MARKER).exists():
        return False
    state=storage.load_world_state()
    if not state.get('country_expansion_v1',{}).get('village_clones'):
        return False
    output=plan(state,storage.load_custom_templates())
    backup=Path(tempfile.mkdtemp(prefix='before-village-npc-audit-',dir=dest))
    files=('world_state.json','templates.json')
    for name in files:
        if (dest/name).exists(): shutil.copy2(dest/name,backup/name)
    try:
        storage.save_world_state(output[0]); storage.save_custom_templates(output[1])
        storage._atomic_write_json(str(dest/MARKER), {'version':15560,'backup':backup.name})
    except BaseException:
        for name in files:
            if (backup/name).exists(): shutil.copy2(backup/name,dest/name)
            else: (dest/name).unlink(missing_ok=True)
        raise
    return True
