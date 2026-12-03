"""Help catalog regression: coverage, live metadata, updated rules and links."""
import unittest
import commands
import data_jutsu
import data_summons
import help_system
import help_refresh

class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.pages = {p["primary_keyword"]:p for p in help_system.DEFAULT_HELP_ENTRIES}
    def test_every_stock_topic_reviewed(self):
        self.assertGreaterEqual(len(self.pages), 745)
        self.assertEqual(len(self.pages), len(help_system.DEFAULT_HELP_ENTRIES))
        for key,p in self.pages.items():
            with self.subTest(topic=key):
                self.assertEqual(p["reviewed_revision"], help_refresh.REVISION)
                self.assertIn("Related help:", p["body"])
                self.assertNotIn("Try the command without arguments to see available options.",p["body"])
    def test_live_jutsu_reference(self):
        for key,art in data_jutsu.JUTSU.items():
            if key not in self.pages:
                continue
            body=self.pages[key]["body"]
            self.assertIn(f"Level gained: {art['level_requirement']}",body)
            self.assertIn(f"Catalog base cost: {art['chakra_cost']} Chakra, {art['stamina_cost']} Stamina",body)
            self.assertNotIn("Individual cooldown:", body)
    def test_current_gameplay(self):
        for key in ("barrier","reinforced barrier","fortress barrier"):
            self.assertIn("no countdown",self.pages[key]["body"])
        self.assertNotIn("60-second",self.pages["summon"]["body"])
        for family,tiers in data_summons.CONTRACT_TIERS.items():
            for tier in tiers:
                self.assertIn(tier["display_name"],self.pages[family+" summons"]["body"])
        self.assertIn("suspended",self.pages["mine"]["body"])
        self.assertIn("any number of techniques",self.pages["jutsu cooldowns"]["body"])
