import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
import healing_channel as h
import data_jutsu

class HealingChannelTests(unittest.TestCase):
    def setUp(self):
        self.p=NS(primary_class="ninjutsu",health=100,maximum_health=1000,chakra=1000,room_vnum=1,active_status_effects={})
        self.s=NS(player=self.p,chakra_charge=None,pending_cast=None,is_busy=lambda:False,send=Mock())
    def begin(self,args):
        with patch("combat._can_use_jutsu",return_value=True),patch("healing_channel.blocked",return_value=False),patch("healing_channel.time.time",return_value=100):
            h.start(self.s,h.KEYS["ninjutsu"],args)
    def test_cost_and_timing(self):
        self.begin(["500"])
        self.assertEqual(self.p.chakra,1000)
        with patch("healing_channel.blocked",return_value=False),patch("combat.grow_skill_from_usage"):
            h.tick(self.s,104)
            self.assertEqual((self.p.health,self.p.chakra),(150,900))
            h.tick(self.s,120)
        self.assertEqual((self.p.health,self.p.chakra),(350,500))
        self.assertIsNone(self.s.chakra_charge)
    def test_movement_cancels(self):
        self.begin(["500"])
        self.p.room_vnum=2
        h.tick(self.s,104)
        self.assertIsNone(self.s.chakra_charge)
        self.assertEqual(self.p.chakra,1000)
    def test_no_overheal(self):
        self.p.health=998
        self.begin([])
        with patch("healing_channel.blocked",return_value=False),patch("combat.grow_skill_from_usage"):
            h.tick(self.s,120)
        self.assertEqual((self.p.health,self.p.chakra),(1000,996))
    def test_combat_blocks_start_and_cancels(self):
        self.s.combat_target=object()
        self.begin(["500"])
        self.assertIsNone(self.s.chakra_charge)
        self.s.combat_target=None
        self.begin(["500"])
        self.s.pvp_target=object()
        h.tick(self.s,104)
        self.assertIsNone(self.s.chakra_charge)
        self.assertEqual(self.p.chakra,1000)
    def test_unlock(self):
        for school,key in h.KEYS.items():
            self.assertIn(key,data_jutsu.all_unlocked_for_class(school,35))
            self.assertNotIn(key,data_jutsu.all_unlocked_for_class(school,34))
            self.assertNotIn(key,data_jutsu.all_unlocked_for_class("taijutsu",250))
            self.assertFalse(data_jutsu.scroll_can_cross_class(data_jutsu.JUTSU[key]))
