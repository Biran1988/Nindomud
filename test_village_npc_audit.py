import unittest
from unittest.mock import patch, Mock
from types import SimpleNamespace as NS
import tempfile
from pathlib import Path
import combat, local_exam_migration, village_world_payload, village_npc_audit, storage, smaug_progs
from models import Player

class VillageNPCAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        w=village_world_payload.load()['world']
        cls.original, cls.original_custom, cls.points=local_exam_migration.plan(w['world_state'],w['templates'],w['spawn_points'],w)
        cls.state,cls.custom=village_npc_audit.plan(cls.original,cls.original_custom)
        cls.routes=cls.state['country_expansion_v1']['village_clones']

    def test_all_roles_and_programs(self):
        self.assertEqual(len(self.routes),12)
        for village,r in self.routes.items():
            label,full=village_npc_audit.VILLAGES[village]
            self.assertEqual(len(r['mob_map']),33)
            for role,v in r['mob_map'].items():
                a=self.state['mobs'][str(v)]
                self.assertEqual(a,self.custom['mobs'][str(v)])
                for p in a['mob_programs']:
                    if p.get('script'):
                        smaug_progs.compile_script(p['script'])
                if role in ('20','21','22'):
                    self.assertNotIn('leaf',[k.casefold() for k in a['keywords']])
                if role=='11':
                    name=a['short_desc'].split()[0]
                    for prog in a['mob_programs']:
                        for line in prog['script'].splitlines():
                            if ' says,' in line: self.assertIn('&G'+name+'&x says,',line)
                if role=='1':
                    self.assertIn(full,a['mob_programs'][0]['script'])
                    self.assertNotIn('Village Village',a['short_desc'])
        self.assertEqual(village_npc_audit.plan(self.state,self.custom),(self.state,self.custom))
        self.assertEqual(self.state['rooms'],self.original['rooms'])
        self.assertEqual(self.state['mobs']['6'],self.original['mobs']['6'])

    def test_all_dummies_real_combat_behavior(self):
        templates={int(v):t for v,t in self.custom['mobs'].items()}
        with patch.object(combat,'MOB_TEMPLATES',templates),patch.object(combat,'MOBS_BY_ROOM',{}):
            for village,r in self.routes.items():
                v=r['mob_map']['6']; room=r['start']+25
                p=self.points['points'][f'mob:{v}:{room}']; self.assertEqual(p['total_cap'],10)
                for _ in range(p['total_cap']):
                    mob=combat.spawn_mob(v,room)
                    self.assertTrue(combat.is_training_dummy(mob))
                    self.assertEqual(mob.max_health,combat.TRAINING_DUMMY_HEALTH)
                    self.assertEqual(mob.damage_dice,'0d1+0')
                    self.assertEqual(combat._mob_attack_damage(mob),0)
                    self.assertEqual((mob.experience_reward,mob.ryo_reward),(0,0))
                    self.assertIsNone(mob.primary_class)
                    self.assertFalse(combat.is_immortal_mob(mob))
                    self.assertFalse(combat.is_wandering(mob))
                    mob.health=0; self.assertEqual(mob.health,mob.max_health)
                    player=Player('Trainee','Trainee',room_vnum=room)
                    session=NS(player=player,send=Mock())
                    before=(player.npc_kills,player.experience,player.ryo)
                    combat.handle_mob_defeat(session,mob)
                    self.assertEqual((player.npc_kills,player.experience,player.ryo),before)
                    self.assertIn(mob,combat.mobs_in_room(room))
            ordinary=combat.spawn_mob(self.routes['stone']['mob_map']['7'],999)
            self.assertFalse(combat.is_training_dummy(ordinary))

    def test_existing_save_migration_and_marker(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(storage,'DATA_DIR',tmp):
            storage.ensure_dirs()
            storage.save_world_state(self.original);storage.save_custom_templates(self.original_custom)
            self.assertTrue(village_npc_audit.install_once())
            self.assertFalse(village_npc_audit.install_once())
            self.assertEqual(storage.load_world_state(),self.state)
            self.assertEqual(storage.load_custom_templates(),self.custom)
            self.assertTrue((Path(tmp)/village_npc_audit.MARKER).exists())
