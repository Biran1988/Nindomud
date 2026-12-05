import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch, Mock
import combat, commands, cooking, country_runtime, farming, olc, storage, world
import village_shop_roads as update
import village_world_payload, local_exam_migration
from models import Player

class VillageShopRoadTests(unittest.TestCase):
    def test_commissioned_world_repairs(self):
        w=deepcopy(village_world_payload.load()['world'])
        state,custom,points=local_exam_migration.plan(w['world_state'],w['templates'],w['spawn_points'],w)
        state['rooms']['33002']['name']='Builder Road'
        before=deepcopy(state['rooms']['33002'])
        update.plan(state,custom,points)
        self.assertEqual(state['rooms']['33002'],before)
        for v,title in update.ROAD_NAMES.items():
            self.assertEqual(state['rooms'][str(v)]['name'],title)
        self.assertEqual(state['rooms']['5034']['name'],'&MMist Village General Store - Jobs Shop')
        self.assertEqual(state['rooms']['85034']['name'],'&MMoon Village General Store - Jobs Shop')
        self.assertEqual(state['rooms']['80034']['name'],'&MWhirlpool Village General Store - Jobs Shop')
        self.assertEqual(state['rooms']['5750']['name'],'Eastern Harbor Market Street')
        self.assertEqual(state['rooms']['85750']['name'],'Eastern Moonlight Market Street')
        self.assertEqual(state['rooms']['3250']['name'],'Eastern Quarry Market Street')
        self.assertIn('mob:80017:80034',points['points'])
        after=deepcopy((state,custom,points))
        update.plan(state,custom,points)
        self.assertEqual((state,custom,points),after)

    def test_stock_actual_clones(self):
        w=deepcopy(village_world_payload.load()['world'])
        state,custom,points=update.plan(*local_exam_migration.plan(w['world_state'],w['templates'],w['spawn_points'],w))
        templates={int(v):t for v,t in custom['mobs'].items()}
        rooms={int(v):SimpleNamespace(name=r['name'],player_shop=r.get('player_shop',False)) for v,r in state['rooms'].items()}
        with patch.object(combat,'MOB_TEMPLATES',templates),patch.object(olc,'OBJECT_TEMPLATES',{}),patch.object(world.WORLD,'get',side_effect=rooms.get),patch.object(storage,'load_spawn_points',return_value=points):
            update.stock_general_stores();update.stock_general_stores()
            for v,info in update.VILLAGES.items():
                if info.get('retired_at_creation'): continue
                stock=templates[info['starting_room_vnum']+16]['shop_items']
                for seed in farming.SEED_VNUMS.values(): self.assertEqual(stock.count(seed),1)
            self.assertFalse(set(templates[777]['shop_items']) & set(farming.SEED_VNUMS.values()))

    def test_meats_cook_with_short_and_old_names(self):
        p=Player('Cook','Cook',stamina=100)
        p.equipment['tool']='A Copper Cooking Pot'
        s=SimpleNamespace(player=p,send=Mock(),is_busy=lambda:False,start_timed_action=lambda a,b,c:c())
        for raw,(dish,_,xp,_) in country_runtime.MEALS.items():
            meat=raw.split()[-1]
            for carried in (raw,meat,'Raw '+meat,'A '+meat):
                p.inventory=[carried]
                with patch.object(commands.world.WORLD,'get',return_value=None),patch.object(commands,'_use_held_job_tool',return_value=True),patch.object(commands,'_award_job_action_xp') as award,patch.object(commands.jobs,'try_deduct_action_stamina',return_value=True),patch.object(cooking.random,'randint',return_value=100):
                    commands.cmd_cook(s,[meat.lower()])
                self.assertEqual(p.inventory,[dish]);award.assert_called_once_with(s,'cooking',xp)
                self.assertIsNone(cooking.ingredient_key(dish))
