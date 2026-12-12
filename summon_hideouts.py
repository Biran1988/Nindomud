"""One-time world-only installation of the six secret contract sanctuaries."""
from copy import deepcopy
from dataclasses import asdict
from pathlib import Path
import random
import shutil
import tempfile

from world import Room, OPPOSITE_DIRECTION
import combat
import data_summons
import sanctuary_wilderness as wilderness

MARKER = 'summon_hideouts_v1'
HEADINGS = ('north','northeast','east','southeast','south','southwest','west','northwest')
# Country road range, terrain, room flavor, contract guardian.
SPECS = {
    'toad': (33001, 'forest', 'Mossy Stone Trail', 'Water Lily Terrace', 'Toad Council', 'Gamabunta', ('Gamatatsu','Gamakichi','Gamahiro','Gamaken')),
    'snake': (36501, 'mountain', 'Twisting Cavern', 'Serpent Chamber', 'White Snake Altar', 'White Snake Sage', ('Aoda','Manda','Manda II')),
    'slug': (32501, 'forest', 'Shaded Woodland', 'Healing Glade', 'Slug Sanctuary', 'Giant Katsuyu', ()),
    'ninken': (33001, 'forest', 'Woodland Scent Trail', 'Hounds Rest', 'Kennel Council', 'Pakkun', ('Shiba','Urushi','Bull','Akino','Guruko','Bisuke','Uhei')),
    'monkey': (35501, 'forest', 'Canopy Trail', 'Stone Training Grove', 'Monkey Council', 'Monkey King Enma', ('Enra',)),
    'salamander': (35001, 'swamp', 'Reed-Covered Trail', 'Marsh Grotto', 'Salamander Sanctuary', 'Ibuse', ()),
}


def plan(state, registry, custom, spawns, rng=None):
    """Stage a non-destructive merge; random locations are chosen only once."""
    if state.get('country_expansion_v1', {}).get(wilderness.MARKER):
        return (state, registry, custom, spawns), False
    state, registry, custom, spawns = map(deepcopy, (state, registry, custom, spawns))
    meta = state.get('country_expansion_v1')
    if not meta:
        raise ValueError('Country roads must be installed first')
    rng = rng or random.SystemRandom()
    rooms = state['rooms']; mobs = state.setdefault('mobs', {})
    cm = custom.setdefault('mobs', {}); points = spawns.setdefault('points', {})
    records = meta.get(MARKER)
    if records:
        wilderness.relocate(state, registry, records, SPECS, HEADINGS, rng)
        meta[wilderness.MARKER] = True
        return (state, registry, custom, spawns), True
    records = {}
    # Remove obsolete cloned village-leader permissions; retain all other flags.
    for templates in (mobs, cm):
        for t in templates.values():
            name = t.get('short_desc', '').casefold()
            if 'village' in name and 'SummonElder' in t.get('act_flags', []):
                t['act_flags'] = [f for f in t['act_flags'] if f != 'SummonElder']
                t.pop('summon_family', None)
    for family, (first, biome, trail, chamber, altar, elder, residents) in SPECS.items():
        anchor, direction = rng.choice(wilderness.candidates(state, registry, first, family, HEADINGS))
        base = 90001
        while (any(base <= a['vnum_end'] and base+49 >= a['vnum_start'] for a in registry.values())
               or any(str(v) in rooms or str(v) in mobs or str(v) in cm for v in range(base,base+50))
               or any(base <= p['vnum'] <= base+49 for p in points.values() if p['kind']=='mob')):
            base += 50
        name = data_summons.CONTRACTS[family]['hideout_name'].removeprefix('the ')
        key = name.casefold()
        if key in registry:
            raise ValueError('Existing sanctuary area: '+name)
        registry[key] = dict(name=name,vnum_start=base,vnum_end=base+49,creator='system',prototype=False,prototype_owner='')
        def link(a,d,b):
            rev=OPPOSITE_DIRECTION[d]
            if d in rooms[str(a)]['exits'] or rev in rooms[str(b)]['exits']:
                raise ValueError('Occupied sanctuary exit')
            rooms[str(a)]['exits'][d]=b; rooms[str(b)]['exits'][rev]=a
        for i,label in enumerate((trail,chamber,'Secluded Resting Place',altar)):
            detail = ('A narrow passage winds through the wilderness.', 'Ancient tracks and weathered stone mark this quiet refuge.', 'The resident summons rest undisturbed.', 'A great contract scroll lies before the guardian.')[i]
            rooms[str(base+i)] = asdict(Room(base+i, name+' - '+label, detail,
                                           sector='inside' if family=='snake' else 'field',flags=['safe','biome_'+biome],safe=True))
        link(anchor,direction,base)
        rooms[str(anchor)].setdefault('exit_flags',{})[direction]=['hidden']
        link(base,direction,base+1)
        link(base+1,direction,base+2)
        link(base+2,direction,base+3)
        for index,npc in enumerate((elder,*residents)):
            v=base+index
            room=base+3 if index==0 else base+1+(index%2)
            level=250 if index==0 or npc in ('Manda II','Manda') else 200+min(45,index*5)
            t=combat.default_template(v,npc)
            t.update(level=level,act_flags=['Npc','SummonElder'] if index==0 else ['Npc','Immortal'],
                     summon_family=family if index==0 else '',experience_reward=0,ryo_reward=0,gold=0,
                     loot_items=[],description=f'{npc} resides peacefully in this sanctuary.')
            mobs[str(v)]=t; cm[str(v)]=deepcopy(t)
            points[f'mob:{v}:{room}']=dict(kind='mob',vnum=v,room_vnum=room,total_cap=1,per_period_cap=1)
        records[family]=dict(anchor=anchor,direction=direction,first=base,elder=base)
    meta[MARKER]=records
    meta[wilderness.MARKER] = True
    return (state,registry,custom,spawns),True


def install_once():
    import storage
    output,changed=plan(storage.load_world_state(),storage.load_areas(),
                        storage.load_custom_templates(),storage.load_spawn_points())
    if not changed:
        return False
    root=Path(storage.DATA_DIR)
    backup=Path(tempfile.mkdtemp(prefix='before-summon-hideouts-',dir=root))
    names=('world_state.json','areas.json','templates.json','spawn_points.json')
    for name in names:
        if (root/name).exists(): shutil.copy2(root/name,backup/name)
    try:
        storage.save_areas(output[1]); storage.save_custom_templates(output[2])
        storage.save_spawn_points(output[3]); storage.save_world_state(output[0])
    except BaseException:
        for name in names:
            if (backup/name).exists(): shutil.copy2(backup/name,root/name)
            else: (root/name).unlink(missing_ok=True)
        raise
    return True
