"""Private level-cap technique builder. No globally registered or teachable skills."""
import math
import re
import time
from copy import deepcopy

KEY = '_personal_jutsu'
BASE = 30
MAX_EXTRA = 15
REDESIGN = 50000
# cost, cap, applicable modes, description
ATTACK = ('instant',)
BUFF = ('temporary', 'sustained', 'reactive', 'channeled')
BOTH = ATTACK + BUFF
UNIVERSAL = {
    'damage': (1, BASE + MAX_EXTRA, BOTH, '+5% attack damage (buff: melee damage); limited only by available points'),
    'accuracy': (1, 5, BOTH, '+2 accuracy'),
    'efficiency': (1, 5, BOTH, '-3% resource cost'),
    'cooldown': (2, 5, BOTH, '-1s recovery'),
    'duration': (2, 5, ('instant','temporary','reactive','channeled'), '+2s effect duration'),
    'penetration': (2, 5, ATTACK, 'ignore 5 percentage points of damage reduction'),
    'lifesteal': (3, 3, ATTACK, 'heal 5% of landed damage'),
    'reduction': (2, 5, BUFF, '+3% incoming damage reduction'),
    'area': (8, 1, ATTACK, '65% splash against eligible NPCs'),
    'dot': (5, 1, ATTACK, 'burning damage over time'),
    'healing': (5, 1, BUFF, 'restore 5% max HP on activation; channel repeats at upkeep'),
}
CLASSES = {
    'ninjutsu': {
        'elemental_amplification': (5,1,BUFF,'+15% matching elemental jutsu damage'),
        'elemental_weakness': (6,1,ATTACK,'target takes 15% more damage from chosen element'),
        'chakra_absorption': (6,1,ATTACK,'steal up to 5% of target max chakra'),
        'chakra_barrier': (8,1,BUFF,'20% damage reduction with increased upkeep'),
        'elemental_aura': (8,1,BUFF,'+15% melee damage with an unlocked element'),
        'elemental_explosion': (8,1,ATTACK,'+25% attack damage'),
        'chakra_overload': (10,1,BUFF,'+20% outgoing jutsu damage'),
        'elemental_suppression': (10,1,ATTACK,'target deals 20% less elemental jutsu damage'),
    },
    'taijutsu': {
        'combo_strike': (5,1,ATTACK,'15% extra damage from a follow-up strike'),
        'guard_break': (5,1,ATTACK,'ignore 15 points of damage reduction'),
        'counterattack': (6,1,('reactive',),'after being hurt, +20% melee damage'),
        'evasion_stance': (6,1,BUFF,'+10 dodge'),
        'pressure_point': (7,1,ATTACK,'drain stamina over time'),
        'physical_reinforcement': (8,1,BUFF,'+20% melee damage'),
        'unrelenting_assault': (10,1,BUFF,'25% chance of one additional melee attack per round'),
        'body_overdrive': (12,1,BUFF,'+20% melee damage and +10 dodge'),
    },
    'genjutsu': {
        'disorientation': (4,1,ATTACK,'reduce enemy accuracy'),
        'false_opening': (5,1,ATTACK,'reduce enemy dodge by 10'),
        'phantom_pain': (5,1,ATTACK,'periodic illusion damage'),
        'chakra_suppression': (6,1,ATTACK,'drain chakra over time'),
        'false_image': (7,1,BUFF,'+12 dodge'),
        'sensory_disruption': (8,1,ATTACK,'reduce enemy accuracy and outgoing damage'),
        'nightmare': (8,1,ATTACK,'stronger periodic illusion damage'),
        'mind_imprisonment': (12,1,ATTACK,'chance to briefly prevent actions'),
    },
    'bukijutsu': {
        'sharpened_edge': (4,1,BUFF,'+15% wielded weapon attack damage'),
        'deep_wound': (5,1,ATTACK,'apply bleeding'),
        'precision_strike': (5,1,ATTACK,'+10 accuracy and +15% attack damage'),
        'weapon_deflection': (6,1,BUFF,'15% reduction while wielding a weapon'),
        'disarming_strike': (7,1,ATTACK,'temporarily suppress weapon damage bonuses'),
        'tactical_disruption': (7,1,ATTACK,'reduce accuracy and dodge'),
        'chakra_infused_weapon': (8,1,BUFF,'+20% wielded weapon damage'),
        'weapon_resonance': (8,1,BUFF,'+25% wielded weapon damage'),
        'blade_storm': (10,1,ATTACK,'+20% weapon damage and NPC splash'),
        'weapon_manifestation': (12,1,BUFF,'manifest chakra around wielded weapon: +35% damage; no inventory item created'),
    },
}
# alternatives in the same family cannot be combined
DRAWBACKS = {
    'cost25': (3,'cost','+25% resource price'), 'cost50': (6,'cost','+50% resource price'),
    'cooldown10': (4,'cooldown','+10s recovery'), 'cooldown30': (8,'cooldown','+30s recovery'),
    'cast2': (4,'cast','2s windup'), 'cast5': (8,'cast','5s windup'),
    'health10': (5,'health','consume 10% max HP'), 'health20': (10,'health','consume 20% max HP'),
    'weak_defense': (5,'defense','take 15% more damage for 20s'),
    'weak_dodge': (5,'dodge','-15 dodge for 20s'),
    'low_health': (8,'threshold','usable only below 25% HP'),
    'no_regen': (8,'regen','no natural recovery for 30s'),
    'once_combat': (10,'combat','once per continuous fight'),
    'sealed': (10,'seal','other jutsu disabled for 15s'),
}
ELEMENTS = {'none','fire','water','earth','wind','lightning'}


def options(player):
    return {**UNIVERSAL, **CLASSES.get(player.primary_class,{})}


def new_design():
    return {'name':'', 'mode':'instant','element':'none','alloc':{},'drawbacks':[], 'message':'','hit_message':'','end_message':''}


def spent(design, player):
    opts = options(player)
    return sum(opts[k][0]*v for k,v in design['alloc'].items())


def extra(design):
    return sum(DRAWBACKS[k][0] for k in design['drawbacks'])


def validate(player, d, final=False):
    if player.level < 250 or player.primary_class not in CLASSES:
        raise ValueError('Custom jutsu are available at level 250 to all four classes.')
    if d.get('mode') not in BOTH:
        raise ValueError('Invalid activation type.')
    if d.get('element') not in ELEMENTS or (d['element']!='none' and d['element'] not in (player.chakra_nature, player.chakra_nature_secondary, player.chakra_nature_tertiary)):
        raise ValueError('Choose none or one of your unlocked chakra natures.')
    if d.get('name') and not re.fullmatch(r"[A-Za-z][A-Za-z0-9 '\-]{2,39}",d['name']):
        raise ValueError('Use a 3–40 character name (letters, numbers, spaces, apostrophes, hyphens).')
    if final and d.get('name'):
        import data_jutsu
        import commands
        if d['name'].split()[0].lower() in commands.COMMANDS or d['name'].split()[0].lower() in data_jutsu.SHORTCUT_JUTSU:
            raise ValueError('Choose a name that does not start with an existing command.')
        if d['name'].casefold() in data_jutsu.JUTSU or any(d['name'].casefold()==j['display_name'].casefold() for j in data_jutsu.JUTSU.values()):
            raise ValueError('Choose a name distinct from existing techniques.')
    if final and not d.get('name'):
        raise ValueError('Choose a name before confirming.')
    for field in ('message','hit_message','end_message'):
        if not isinstance(d.get(field,''),str) or len(d.get(field,''))>120 or any(not c.isprintable() or c=='&' for c in d.get(field,'')):
            raise ValueError('Messages must be plain text, up to 120 characters.')
    opts = options(player)
    for key, value in d['alloc'].items():
        if key not in opts or type(value) is not int or not 1 <= value <= opts[key][1] or d['mode'] not in opts[key][2]:
            raise ValueError(f'{key} is unavailable for your class or activation type.')
    flaws = d['drawbacks']
    if any(k not in DRAWBACKS for k in flaws) or len({DRAWBACKS[k][1] for k in flaws}) != len(flaws):
        raise ValueError('Only one drawback per family is allowed.')
    if extra(d)>MAX_EXTRA or spent(d,player)>BASE+extra(d):
        raise ValueError('Point budget exceeded (30 base + at most 15 drawback points).')
    a = d['alloc']
    if (a.get('efficiency') and any(k.startswith('cost') for k in flaws) or a.get('cooldown') and any(k.startswith('cooldown') for k in flaws)
        or (a.get('healing') or a.get('lifesteal')) and any(k.startswith('health') or k=='low_health' for k in flaws)
        or (a.get('reduction') or a.get('chakra_barrier') or a.get('weapon_deflection')) and 'weak_defense' in flaws
        or any(a.get(k) for k in ('evasion_stance','body_overdrive','false_image')) and 'weak_dodge' in flaws):
        raise ValueError('A benefit cannot cancel a selected drawback.')
    if d['element']=='none' and any(a.get(k) for k in ('elemental_amplification','elemental_weakness','elemental_aura')):
        raise ValueError('That elemental effect requires an unlocked element.')
    if 'once_combat' in flaws and d['mode']!='instant':
        raise ValueError('Once per combat is limited to instant attacks.')
    if final and not a:
        raise ValueError('Allocate at least one effect.')
    if final and d['mode'] in BUFF and not any(k not in ('efficiency','cooldown','duration') for k in a):
        raise ValueError('A self technique needs at least one functional effect.')


def active(player):
    return getattr(player,'active_status_effects',{}).get('personal_jutsu_buff',{})


def boost(player, kind, element='none'):
    state=active(player)
    if not state or state.get('armed'):
        return 0
    a=state.get('alloc',{})
    weapon=bool(getattr(player,'equipment',{}).get('wielded'))
    if kind=='melee':
        return (5*a.get('damage',0)+20*a.get('physical_reinforcement',0)+20*a.get('body_overdrive',0)+20*a.get('counterattack',0)+15*a.get('elemental_aura',0)+(15*a.get('sharpened_edge',0)+20*a.get('chakra_infused_weapon',0)+25*a.get('weapon_resonance',0)+35*a.get('weapon_manifestation',0) if weapon else 0))
    if kind=='jutsu':
        return 20*a.get('chakra_overload',0)+15*a.get('elemental_amplification',0)*(element==state.get('element') and element!='none')
    if kind=='accuracy':
        return 2*a.get('accuracy',0)
    if kind=='dodge':
        return min(20,10*a.get('evasion_stance',0)+10*a.get('body_overdrive',0)+12*a.get('false_image',0))
    return 0


def grow(player,session):
    import skill_training
    pct=player.custom_jutsu_mastery
    if pct<100 and skill_training.mastery_gain_roll(100-pct):
        player.custom_jutsu_mastery=min(100,pct+2)
        session.send(f'&GYour custom jutsu improves to {player.custom_jutsu_mastery}%!&x')


def heal(player, pct):
    player.health=min(player.maximum_health,player.health+max(1,player.maximum_health*pct//100))


def tech(player,d):
    a=d['alloc']; f=d['drawbacks']; cls=player.primary_class
    cost_mult=(1-.03*a.get('efficiency',0))*(1.5 if 'cost50' in f else 1.25 if 'cost25' in f else 1)
    cooldown=max(5,20-a.get('cooldown',0)+(30 if 'cooldown30' in f else 10 if 'cooldown10' in f else 0))
    # Personal attacks use endgame base power, not an early-level damage roll.
    damage=1+.05*a.get('damage',0)+.25*a.get('elemental_explosion',0)+.15*a.get('combo_strike',0)+.15*a.get('precision_strike',0)+.2*a.get('blade_storm',0)
    damage*=3.15*(.75+.25*player.custom_jutsu_mastery/100)
    chakra=65 if cls in ('ninjutsu','genjutsu') else 15
    stamina=65 if cls in ('taijutsu','bukijutsu') else 10
    return {'jutsu_id':KEY,'display_name':d['name'],'class_requirement':cls,'level_requirement':250,'element':d['element'],'tier':4,'chakra_cost':chakra,'stamina_cost':stamina,'cooldown':cooldown,'damage':(10300,10700),'damage_type':'mental' if cls=='genjutsu' else 'physical' if cls in ('taijutsu','bukijutsu') else 'chakra','effect':None,'jutsu_type':'area' if a.get('area') or a.get('blade_storm') else 'attack','area_splash_percent':65,'accuracy_bonus':2*a.get('accuracy',0)+10*a.get('precision_strike',0),'personal_owner':player.name,'personal':True,'personal_alloc':deepcopy(a),'balance_damage_multiplier':damage,'balance_cost_multiplier':cost_mult,'personal_penetration':min(35,5*a.get('penetration',0)+15*a.get('guard_break',0)),'requires_weapon':bool(a.get('blade_storm') or a.get('precision_strike') or a.get('disarming_strike') or a.get('deep_wound'))}


def apply_drawbacks(player,d,session):
    f=d['drawbacks']; hp=20 if 'health20' in f else 10 if 'health10' in f else 0
    if hp: player.health=max(1,player.health-math.ceil(player.maximum_health*hp/100))
    for key, duration in [('weak_defense',20),('weak_dodge',20),('no_regen',30),('sealed',15)]:
        if key in f:
            player.active_status_effects['personal_'+key]={'duration':duration,'strength':1,'source':KEY}
    if 'once_combat' in f:
        session._personal_used_fight=True


def tick(session):
    p=session.player
    if not getattr(session,'combat_target',None) and not getattr(session,'pvp_target',None):
        session._personal_used_fight=False
    state=active(p)
    if not state: return
    if state.get('alloc',{}).get('weapon_deflection') and not state.get('armed'):
        state['damage_reduction_pct']=min(40,3*state['alloc'].get('reduction',0)+15*bool(p.equipment.get('wielded')))
    if p.health<=0:
        p.active_status_effects.pop('personal_jutsu_buff',None); return
    now=time.time()
    if state.get('armed'):
        if p.health < state.get('last_health',p.health):
            state['armed']=False; state['duration']=state['window']
            state['damage_reduction_pct']=state.get('planned_reduction',0)
            if state['alloc'].get('healing'): heal(p,5)
            grow(p,session); session.send('Your reactive custom jutsu awakens!')
        state['last_health']=p.health
        return
    if state['mode']=='channeled' and p.room_vnum!=state['origin']:
        p.active_status_effects.pop('personal_jutsu_buff',None); session.send('Movement ends your custom jutsu channel.'); return
    if state['mode'] not in ('sustained','channeled') or now < state.get('due',now): return
    c,s=state['upkeep']
    if p.chakra<c or p.stamina<s or p.reaper_seal_id or (state['mode']=='channeled' and p.room_vnum!=state['origin']):
        p.active_status_effects.pop('personal_jutsu_buff',None); session.send('Your custom jutsu ends.'); return
    p.chakra-=c; p.stamina-=s; state['due']=now+5
    if state['mode']=='channeled' and state['alloc'].get('healing'): heal(p,5)
    grow(p,session)


def after_hit(session,target,jutsu,damage):
    if not jutsu.get('personal') or damage<=0: return
    p=session.player; a=jutsu['personal_alloc']; grow(p,session)
    if p.custom_jutsu.get('hit_message'): session.send(p.custom_jutsu['hit_message'])
    import combat
    if hasattr(target,'template_vnum') and combat.is_training_dummy(target): return
    if a.get('lifesteal'):
        p.health=min(p.maximum_health,p.health+damage*5*a['lifesteal']//100)
    if a.get('chakra_absorption'):
        loss=min(target.chakra,max(1,target.maximum_chakra//20)); target.chakra-=loss
        p.chakra=min(p.maximum_chakra,p.chakra+loss)
    if target.health<=0: return
    import random,status_effects
    effects=[]
    for attr, effect in [('dot','burning'),('deep_wound','bleeding'),('pressure_point','off_balance'),('disorientation','disoriented'),('phantom_pain','burning'),('nightmare','burning'),('chakra_suppression','drained'),('sensory_disruption','confused'),('tactical_disruption','confused'),('mind_imprisonment','genjutsu_locked')]:
        if a.get(attr): effects.append(effect)
    if a.get('sensory_disruption'): effects.append('weakened')
    # Custom mental control follows the same recast minimum as stock Genjutsu.
    gen=jutsu['class_requirement']=='genjutsu'
    for effect in set(effects):
        if gen and hasattr(target,'willpower') and status_effects.willpower_resists(target): continue
        if effect=='genjutsu_locked' and random.randint(1,100)>25: continue
        duration=min(4 if effect=='genjutsu_locked' else 15,status_effects.EFFECT_DEFS[effect]['duration']+2*a.get('duration',0)+(3 if a.get('nightmare') and effect=='burning' else 0))
        if gen and effect in status_effects.GENJUTSU_DURATIONS:
            import genjutsu
            duration = genjutsu.effect_duration(jutsu, duration)
        status_effects.apply_effect(target.active_status_effects,effect,source=KEY,duration_override=duration,genjutsu=gen)
    for attr,effect,fields in [('false_opening','personal_vulnerable',{'dodge':10}),('tactical_disruption','personal_vulnerable',{'dodge':10}),('disarming_strike','personal_disarmed',{}),('elemental_weakness','personal_elemental_weakness',{'element':jutsu['element']}),('elemental_suppression','personal_elemental_suppression',{})]:
        if a.get(attr): target.active_status_effects[effect]={'duration':min(15,5+2*a.get('duration',0)),'strength':1,'source':KEY,**fields}


def _queued_cast(session, key, words):
    return cast(session, words)

def cast(session,args, *, resolved=False, origin=None):
    import combat, data_jutsu, commands, jutsu_balance, jutsu_global_cooldown as shared, status_effects, healing_channel, whirlpool_fuinjutsu
    p=session.player; d=p.custom_jutsu
    if not d: session.send('Create a custom jutsu first: customjutsu create.'); return
    if args==['off']:
        if active(p):
            p.active_status_effects.pop('personal_jutsu_buff',None)
            if d.get('end_message'): session.send(d['end_message'])
        session.send('Custom jutsu is off.'); return
    try: validate(p,d,True)
    except ValueError as e: session.send(str(e)); return
    if not resolved and shared.queue_or_wait(session, KEY, args, _queued_cast): return
    if origin is not None and p.room_vnum!=origin: session.send('Movement breaks your concentration.'); return
    if p.health<=0 or p.downed_by or p.tsukuyomi_frozen or p.reaper_seal_id or 'personal_sealed' in p.active_status_effects or combat._is_action_blocked(p) or status_effects.has_effect(p.active_status_effects,'silenced') or getattr(session,'pending_cast',None) or healing_channel.active(session):
        session.send('You cannot perform a custom jutsu now.'); return
    if getattr(session,'pending_action',None): session.send('You are already busy.'); return
    if active(p): session.send('Your custom jutsu is already active. Use customjutsu use off.'); return
    j=tech(p,d); f=d['drawbacks']; now=time.time()
    if p.cooldowns.get(KEY,0)>now: return
    if whirlpool_fuinjutsu.blocked_jutsu(p,j):
        session.send('Your custom jutsu is sealed.'); return
    if 'low_health' in f and p.health*4>=p.maximum_health:
        session.send('Your health must be below 25%.'); return
    hp=20 if 'health20' in f else 10 if 'health10' in f else 0
    if p.health<=math.ceil(p.maximum_health*hp/100): session.send('Not enough health to survive the cost.'); return
    if 'once_combat' in f and (getattr(session,'combat_target',None) or getattr(session,'pvp_target',None)) and getattr(session,'_personal_used_fight',False): session.send('Already used during this fight.'); return
    if j['requires_weapon'] and not p.equipment.get('wielded'): session.send('Wield a weapon first.'); return
    c=jutsu_balance.cast_cost(p,j,'chakra'); s=jutsu_balance.cast_cost(p,j,'stamina')
    if p.chakra<c or p.stamina<s: session.send('Not enough chakra or stamina.'); return
    delay=5 if 'cast5' in f else 2 if 'cast2' in f else 0
    if not resolved and delay:
        room=p.room_vnum; initial_health=p.health; session.send(f'You begin forming {d["name"]}.')
        session.start_timed_action('custom jutsu',delay,lambda:cast(session,args,resolved=True,origin=room) if p.health>=initial_health else session.send('Damage breaks your custom jutsu concentration.')); shared.track(session,KEY); return
    if d['mode']=='instant':
        query=' '.join(args) or ' '.join(commands._current_jutsu_opponent(session))
        target_session=next((o for o in session.active_sessions() if o is not session and o.player and o.player.room_vnum==p.room_vnum and o.player.name.casefold()==query.casefold() and not commands._player_hidden_from(p,o.player)),None)
        mob=None if target_session else combat.find_mob(p.room_vnum,query) if query else None
        if not target_session and not mob: session.send('Choose a visible target in this room.'); return
        # Never register a personal technique in the persistent shared catalog.
        before=p.cooldowns.get(KEY,0)
        data_jutsu.JUTSU[KEY]=j
        try:
            if target_session: combat.use_jutsu_on_player(session,KEY,target_session)
            else: combat.use_jutsu(session,KEY,mob)
        finally: data_jutsu.JUTSU.pop(KEY,None)
        if p.cooldowns.get(KEY,0)==before: return
    else:
        if args: session.send('This technique is self-targeted. Use customjutsu use.'); return
        a=d['alloc']; mode=d['mode']; duration=15+2*a.get('duration',0)
        p.chakra-=c; p.stamina-=s; p.cooldowns[KEY]=now+j['cooldown']
        reduction=min(40,3*a.get('reduction',0)+20*a.get('chakra_barrier',0)+15*a.get('weapon_deflection',0)*bool(p.equipment.get('wielded')))
        p.active_status_effects['personal_jutsu_buff']={'duration':60 if mode=='reactive' else 1 if mode=='sustained' else duration,'strength':1,'source':KEY,'mode':mode,'alloc':deepcopy(a),'element':d['element'],'damage_reduction_pct':0 if mode=='reactive' else reduction,'planned_reduction':reduction,'window':duration,'armed':mode=='reactive','last_health':p.health,'origin':p.room_vnum,'due':now+5,'upkeep':[max(1,c//4)+5*a.get('chakra_barrier',0),max(1,s//4)]}
        if mode!='reactive':
            if a.get('healing'): heal(p,5)
            grow(p,session)
    apply_drawbacks(p,d,session); shared.start(session)
    if active(p).get('armed'): active(p)['last_health']=p.health
    if d.get('message'): session.send(d['message'])
    session.send(f'&C{d["name"]} activated.&x')


def show(session,d):
    p=session.player
    session.send(f'{d["name"] or "Unnamed"} | {p.primary_class} | {d["mode"]} | {d["element"]} | {spent(d,p)}/{BASE+extra(d)} points')
    for k,n in d['alloc'].items(): session.send(f'  {k}: {n} ({options(p)[k][2] and options(p)[k][3]})')
    for k in d['drawbacks']: session.send(f'  Drawback: {k} (+{DRAWBACKS[k][0]}): {DRAWBACKS[k][2]}')


def command(session,args):
    p=session.player
    if p.level<250 or p.primary_class not in CLASSES:
        session.send('Custom jutsu creation unlocks at level 250.'); return
    action=args[0].lower() if args else 'status'; rest=args[1:]
    if action in ('use','cast'): return cast(session,rest)
    if action=='options':
        for k,(cost,cap,modes,desc) in options(p).items(): session.send(f'{k:24} {cost}pt x{cap} [{"/".join(modes)}] {desc}')
        for k,(points,_,desc) in DRAWBACKS.items(): session.send(f'{k:24} +{points}pt  {desc}')
        return
    if action=='status':
        if p.custom_jutsu: show(session,p.custom_jutsu); session.send(f'Mastery: {p.custom_jutsu_mastery}%')
        else: session.send('No custom jutsu created.')
        session.send('CUSTOMJUTSU CREATE | OPTIONS | NAME <name> | MODE <type> | ELEMENT <nature> | ALLOC <effect> <rank> | DRAWBACK <key> | MESSAGE/HIT_MESSAGE/END_MESSAGE <text> | PREVIEW | CONFIRM | USE [target|off]')
        return
    if action=='create':
        p.custom_jutsu_draft=new_design(); session.send('New draft created. CUSTOMJUTSU OPTIONS lists your effects and drawbacks.'); return
    if not p.custom_jutsu_draft: session.send('Use customjutsu create to start a draft.'); return
    d=deepcopy(p.custom_jutsu_draft)
    try:
        if action=='preview': show(session,d); return
        if action=='name': d['name']=' '.join(rest)
        elif action in ('message','hit_message','end_message'): d[action]=' '.join(rest)
        elif action=='mode' and len(rest)==1: d['mode']=rest[0].lower()
        elif action=='element' and len(rest)==1: d['element']=rest[0].lower()
        elif action=='alloc' and len(rest)==2:
            key=rest[0].lower(); val=int(rest[1]);
            if val==0: d['alloc'].pop(key,None)
            else: d['alloc'][key]=val
        elif action=='drawback' and len(rest)==1:
            key=rest[0].lower()
            if key in d['drawbacks']: d['drawbacks'].remove(key)
            else: d['drawbacks'].append(key)
        elif action=='confirm':
            validate(p,d,True)
            if getattr(session,'combat_target',None) or getattr(session,'pvp_target',None) or active(p) or getattr(session,'pending_action',None): raise ValueError('Finish combat, active techniques and pending actions first.')
            if 'personal_sealed' in p.active_status_effects: raise ValueError('Wait for your custom jutsu exhaustion to expire.')
            if p.custom_jutsu and p.ryo<REDESIGN: raise ValueError(f'Redesign costs {REDESIGN:,} ryo.')
            if p.custom_jutsu: p.ryo-=REDESIGN
            p.custom_jutsu=d; p.custom_jutsu_mastery=1; p.custom_jutsu_draft={}
            import storage
            storage.save_player(p)
            session.send(f'Created {d["name"]}. Only you can use it. Mastery: 1%.'); return
        else: raise ValueError('Unknown option. Type customjutsu for help.')
        validate(p,d)
        p.custom_jutsu_draft=d; show(session,d)
    except (ValueError,KeyError) as e: session.send(str(e))


def elemental_damage(actor,target,jutsu,damage):
    element=jutsu.get('element','none')
    damage=damage*(100+boost(actor,'jutsu',element))//100
    if element!='none':
        if target.active_status_effects.get('personal_elemental_weakness',{}).get('element')==element:
            damage=damage*115//100
        if 'personal_elemental_suppression' in actor.active_status_effects:
            damage=damage*80//100
    return max(1,damage)
