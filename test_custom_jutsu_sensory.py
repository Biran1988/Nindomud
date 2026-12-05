import unittest
from unittest.mock import patch
from types import SimpleNamespace as NS
import combat, commands, custom_jutsu as cj, sensory, world, data_jutsu, skill_training, status_effects, jutsu_global_cooldown, jutsu_balance, regen
from models import Player
from session import Session, State, ACTIVE_SESSIONS


class CustomJutsuTests(unittest.TestCase):
    def setUp(self):
        self.out=[]
        self.p=Player('Creator','Creator',level=250,primary_class='bukijutsu',chakra_nature='fire',room_vnum=989881)
        self.p.health=self.p.maximum_health=1000
        self.p.chakra=self.p.maximum_chakra=10000
        self.p.stamina=self.p.maximum_stamina=10000
        self.s=Session(self.out.append,lambda:None); self.s.player=self.p; self.s.state=State.PLAYING; self.s.account=NS(staff_level='player')
        self.addCleanup(lambda: ACTIVE_SESSIONS.remove(self.s) if self.s in ACTIVE_SESSIONS else None)
        self.room=world.Room(989881,'Test field','Empty field'); world.WORLD.rooms[self.room.vnum]=self.room; self.addCleanup(world.WORLD.rooms.pop,self.room.vnum,None)
        p=patch('storage.save_player'); p.start(); self.addCleanup(p.stop)
    def cmd(self,text): commands.dispatch_line(self.s,text)
    def design(self,mode='instant',alloc=None,drawbacks=None):
        d=cj.new_design(); d.update(name='Scarlet Meridian',mode=mode,alloc=alloc or {'damage':3},drawbacks=drawbacks or [])
        return d
    def test_creation_persistence_and_owner(self):
        for line in ['jutsu create','jutsu create name Scarlet Meridian','customjutsu alloc damage 8','customjutsu alloc precision_strike 1','customjutsu drawback cooldown10','customjutsu confirm']:
            self.cmd(line)
        self.assertEqual(self.p.custom_jutsu['alloc'],{'damage':8,'precision_strike':1})
        self.assertEqual(self.p.custom_jutsu_mastery,1)
        loaded=Player.from_dict(self.p.to_dict()); self.assertEqual(loaded.custom_jutsu,self.p.custom_jutsu)
        j=cj.tech(self.p,self.p.custom_jutsu); self.assertTrue(combat._can_use_jutsu(self.p,j,cj.KEY))
        other=Player('Other','Other',level=250,primary_class='bukijutsu'); other.copied_jutsu_key=cj.KEY
        self.assertFalse(combat._can_use_jutsu(other,j,cj.KEY)); self.assertNotIn(cj.KEY,data_jutsu.JUTSU)
    def test_budget_and_class_restrictions(self):
        d=self.design(alloc={'damage':10,'accuracy':5,'efficiency':5,'cooldown':5,'penetration':5})
        with self.assertRaises(ValueError): cj.validate(self.p,d,True)
        d=self.design(alloc={'damage':10,'penetration':5,'cooldown':5,'precision_strike':1},drawbacks=['health10'])
        cj.validate(self.p,d,True); self.assertEqual(cj.spent(d,self.p),35)
        for d in [self.design(alloc={'mind_imprisonment':1}),self.design(alloc={'efficiency':1},drawbacks=['cost25']),self.design(alloc={'damage':1},drawbacks=['health20','cooldown30'])]:
            with self.assertRaises(ValueError): cj.validate(self.p,d,True)
        self.p.level=249
        with self.assertRaises(ValueError): cj.validate(self.p,self.design(),True)
    def test_sustained_cost_weapon_buff_and_global_cooldown(self):
        self.p.equipment['wielded']='A Basic Ninja Sword'
        self.p.custom_jutsu=self.design('sustained',{'sharpened_edge':1,'weapon_resonance':1},['cost25']); self.p.custom_jutsu_mastery=1
        before=self.p.stamina
        self.cmd('customjutsu use'); self.assertEqual(cj.boost(self.p,'melee'),40); self.assertLess(self.p.stamina,before)
        self.assertIn(jutsu_global_cooldown.COOLDOWN_KEY,self.p.cooldowns)
        state=cj.active(self.p); state['due']=0
        before=self.p.stamina; cj.tick(self.s); self.assertLess(self.p.stamina,before)
        status_effects.tick_effects(self.p.active_status_effects); self.assertTrue(cj.active(self.p))
        self.p.equipment['wielded']=''; self.assertEqual(cj.boost(self.p,'melee'),0)
        self.cmd('customjutsu use off'); self.assertFalse(cj.active(self.p))
    def test_attack_engine_and_cooldown(self):
        self.p.custom_jutsu=self.design(alloc={'damage':5,'dot':1}); self.p.custom_jutsu_mastery=1
        mob=combat.Mob(989882,989882,'Test Bandit',250,1000000,1000000,self.room.vnum,0,0)
        prior=list(combat.MOBS_BY_ROOM.get(self.room.vnum,[])); combat.MOBS_BY_ROOM[self.room.vnum]=[mob]; self.addCleanup(lambda:combat.MOBS_BY_ROOM.__setitem__(self.room.vnum,prior))
        with patch.object(combat.random,'randint',side_effect=lambda a,b:a):
            self.cmd('customjutsu use Test Bandit')
        self.assertLess(mob.health,1000000, ''.join(self.out)); self.assertIn('burning',mob.active_status_effects)
        self.assertNotIn(cj.KEY,data_jutsu.JUTSU); self.assertIn(cj.KEY,self.p.cooldowns)
        hp=mob.health; self.cmd('customjutsu use Test Bandit'); self.assertEqual(hp,mob.health)
    def test_all_classes_can_allocate_damage_above_old_cap(self):
        import pve_balance
        ordinary = NS(balanced_defense_dexterity=50)
        self.p.custom_jutsu_mastery = 100
        for cls in cj.CLASSES:
            self.p.primary_class = cls
            moderate = self.design(alloc={'damage':10})
            powerful = self.design(alloc={'damage':30})
            cj.validate(self.p,powerful,True)
            weak, strong = cj.tech(self.p,moderate), cj.tech(self.p,powerful)
            a = jutsu_balance.boosted_damage(self.p,weak,weak['damage'][1])
            b = jutsu_balance.boosted_damage(self.p,strong,strong['damage'][1])
            self.assertGreater(b,a)
            self.assertGreater(b,40000)
            self.assertEqual(pve_balance.player_jutsu_damage(self.p,strong,ordinary,b),b)
            normal = dict(strong,personal=False)
            self.assertEqual(pve_balance.player_jutsu_damage(self.p,normal,ordinary,b),b)
            with self.assertRaises(ValueError): cj.validate(self.p,self.design(alloc={'damage':31}),True)
        self.p.active_status_effects['personal_jutsu_buff'] = {'alloc':{'damage':30}}
        self.assertEqual(cj.boost(self.p,'melee'),150)

    def test_reactive_damage_penalty_and_regen(self):
        self.p.custom_jutsu=self.design('reactive',{'reduction':3},['no_regen','weak_dodge']); self.p.custom_jutsu_mastery=1
        self.cmd('customjutsu use'); self.assertTrue(cj.active(self.p)['armed']); self.assertEqual(status_effects.reduce_incoming_damage(self.p.active_status_effects,100),100)
        self.p.health-=100; cj.tick(self.s); self.assertFalse(cj.active(self.p)['armed'])
        self.assertEqual(status_effects.reduce_incoming_damage(self.p.active_status_effects,100),91)
        before=self.p.health; regen.tick_player(self.p); self.assertEqual(before,self.p.health)
    def test_drawback_applies_on_cast(self):
        self.p.custom_jutsu=self.design('temporary',{'damage':5},['health10','cooldown10']); self.p.custom_jutsu_mastery=1
        self.cmd('customjutsu use'); self.assertEqual(self.p.health,900); self.assertGreater(self.p.cooldowns[cj.KEY],self.p.cooldowns[jutsu_global_cooldown.COOLDOWN_KEY]+25)


class SensoryTests(unittest.TestCase):
    def test_five_ranks_and_branching_graph(self):
        p=Player('Sensor','Sensor',level=250); p.room_vnum=0
        rooms={i:world.Room(i,f'Room {i}','',exits={'east':i+1} if i<27 else {}) for i in range(28)}
        rooms[0].exits['north']=100; rooms[100]=world.Room(100,'Branch','')
        rooms[1].exits['west']=0
        s=NS(player=p)
        def other(name,room,hidden=False):
            t=Player(name,name,room_vnum=room); t.wizinvis=hidden; t.active_status_effects['camouflage']={'duration':1}; return NS(player=t,state=NS(name='PLAYING'))
        sessions=[s,other('Nearby',5),other('Far',25),other('Outside',26),other('Staff',1,True),other('Branch',100)]
        for pct,expected in [(1,5),(25,10),(50,15),(75,20),(100,25),(150,25)]:
            p.skill_proficiencies[sensory.SKILL]=pct
            self.assertEqual(sensory.rank(p)*5,expected)
            self.assertEqual(set(sensory.distances(rooms,0,expected)),set(range(expected+1))|{100})
        self.assertEqual(sensory.contacts(s,rooms,sessions,5),[(1,'Branch'),(5,'Nearby')])
        self.assertEqual(sensory.contacts(s,rooms,sessions,25),[(1,'Branch'),(5,'Nearby'),(25,'Far')])
