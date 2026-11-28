import unittest
from types import SimpleNamespace as NS
from unittest.mock import Mock
import programs

class ReputationGateTests(unittest.TestCase):
    def setUp(self):
        self.player = NS(village="sand", village_reputation={"leaf":249,"sand":500}, level=50)
        self.session = NS(player=self.player, send=Mock())
    def gate(self, args, direction="north"):
        return programs.check_level_gate(self.session, [{"trigger":"move","action":"min_reputation","args":args}], direction, "Guard")
    def test_named_village_and_threshold(self):
        self.assertTrue(self.gate("north leaf 250"))
        self.assertIn("249", self.session.send.call_args.args[0])
        self.player.village_reputation["leaf"] = 250
        self.assertFalse(self.gate("north leaf 250"))
    def test_home_direction_and_message(self):
        self.assertFalse(self.gate("n home 500"))
        self.assertFalse(self.gate("north leaf 250", "south"))
        self.assertTrue(self.gate("north home 501 Earn our trust."))
        self.assertIn("Earn our trust.", self.session.send.call_args.args[0])
    def test_missing_reputation_is_zero(self):
        self.assertTrue(self.gate("north cloud 1"))
        self.assertFalse(self.gate("north cloud 0"))
    def test_validation(self):
        for args in ("north leaf -1","north unknown 10","bogus leaf 10","north leaf","north leaf 2.5"):
            self.assertTrue(programs.validate_program("move","min_reputation",args,programs.MOB_TRIGGERS))
        self.assertFalse(programs.validate_program("move","min_reputation","n home 100",programs.MOB_TRIGGERS))
        self.assertTrue(programs.validate_program("greet","min_reputation","north leaf 100",programs.MOB_TRIGGERS))
