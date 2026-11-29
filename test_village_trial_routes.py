"""Data-driven local exam routing, without touching actual player saves."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch
import chunin_exam

class VillageTrialTests(unittest.TestCase):
    def test_local_and_legacy_exam_routes(self):
        p=SimpleNamespace(village="sand",room_vnum=10001,in_chunin_exam=False)
        route=dict(entrance=10045,tower=10357,arena=10670,exam_rooms=list(range(10045,10671)),theme="Desert Wasteland",kage="Kazekage")
        with patch("chunin_exam.local_routes",return_value={"sand":route}):
            self.assertEqual(chunin_exam.entrance_for(p),10045)
            self.assertEqual(chunin_exam.arena_for(p),10670)
            p.in_chunin_exam=True
            p.room_vnum=357
            self.assertEqual(chunin_exam.tower_for(p),357)
            p.room_vnum=10357
            self.assertEqual(chunin_exam.tower_for(p),10357)
            self.assertNotIn(10009,chunin_exam.rooms_for(p))
            p.village="water"
            p.in_chunin_exam=False
            self.assertEqual(chunin_exam.entrance_for(p),45)
