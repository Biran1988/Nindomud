import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock, patch
import village_diplomacy as dip
import village_economy as market
import criminal_reputation as crime
import roleplay

class VillageSystemsTests(unittest.TestCase):
    def setUp(self):
        self.player=NS(name="Tester", village="leaf", room_vnum=1, account_name="one",
                       criminal_reputation={}, village_reputation={}, roleplay_enabled=True,
                       roleplay_day=-1, roleplay_today=0, roleplay_last_at=0,
                       roleplay_last_message="", roleplay_points=0)
        self.session=NS(player=self.player, account=None, send=Mock())
    def test_alliance_only(self):
        with patch.object(dip,"village_at",return_value="sand"):
            for state in ("neutral","hostile"):
                with patch.object(dip,"_load",return_value={"leaf|sand":state}):
                    self.assertTrue(dip.entry_denial(self.session,10001))
            with patch.object(dip,"_load",return_value={"leaf|sand":"allied"}):
                self.assertFalse(dip.entry_denial(self.session,10001))
                self.assertEqual(dip.relation("sand","leaf"),"allied")
                self.player.criminal_reputation["sand"]=250
                self.assertTrue(dip.entry_denial(self.session,10001))
        with patch.object(dip,"village_at",return_value="leaf"):
            self.assertFalse(dip.entry_denial(self.session,1))
    def test_daily_market_stable_and_bounded(self):
        day=market.DAY*20000
        values=[market.adjustment("leaf",i,day) for i in range(1000)]
        self.assertEqual(values,[market.adjustment("leaf",i,day+86399) for i in range(1000)])
        self.assertTrue(any(v<0 for v in values))
        self.assertTrue(any(v>0 for v in values))
        self.assertTrue(all(v==0 or 10<=abs(v)<=20 for v in values))
        self.assertNotEqual(values,[market.adjustment("leaf",i,day+86400) for i in range(1000)])
        self.assertNotEqual(values,[market.adjustment("sand",i,day) for i in range(1000)])
        self.assertEqual(market.adjustment(None,1,day),0)
    def test_crime_independent_by_village(self):
        with patch("storage.save_player"):
            crime.offense(self.session,"leaf",50)
            crime.offense(self.session,"sand",250)
        self.assertEqual(crime.points(self.player,"leaf"),50)
        self.assertEqual(crime.standing(crime.points(self.player,"sand")),"Wanted")
        self.assertEqual(self.player.village_reputation["sand"],-250)
    def test_roleplay_credit_requires_distinct_account_and_cooldown(self):
        witness=NS(player=NS(room_vnum=1,account_name="two",roleplay_enabled=True),account=None)
        self.session.active_sessions=lambda:[self.session,witness]
        with patch("storage.save_player"), patch("roleplay.time.time",return_value=1000000):
            roleplay._credit(self.session,"A meaningful in-character action.")
            roleplay._credit(self.session,"Another in-character action.")
        self.assertEqual(self.player.roleplay_points,1)

if __name__=="__main__":
    unittest.main()
