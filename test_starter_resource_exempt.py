import unittest
from unittest.mock import patch
from models import Player
import jobs
import jutsu_balance


class StarterResourceTests(unittest.TestCase):
    def test_jutsu_and_job_costs_through_level_ten(self):
        for level in (1, 10):
            player = Player("Tester", "Tester", level=level)
            player.chakra = 0
            player.stamina = 0
            jutsu = {"chakra_cost": 10, "stamina_cost": 10}
            self.assertEqual(jutsu_balance.cast_cost(player, jutsu, "chakra"), 0)
            self.assertEqual(jutsu_balance.cast_cost(player, jutsu, "stamina"), 0)
            self.assertTrue(jobs.try_deduct_action_stamina(player))
            self.assertEqual(player.stamina, 0)

    def test_level_eleven_resumes_normal_costs(self):
        player = Player("Tester", "Tester", level=11)
        jutsu = {"chakra_cost": 10, "stamina_cost": 10}
        self.assertGreater(jutsu_balance.cast_cost(player, jutsu, "chakra"), 0)
        self.assertGreater(jutsu_balance.cast_cost(player, jutsu, "stamina"), 0)
        player.stamina = 2
        with patch("random.randint", return_value=2):
            self.assertTrue(jobs.try_deduct_action_stamina(player))
            self.assertEqual(player.stamina, 0)
            self.assertFalse(jobs.try_deduct_action_stamina(player))


if __name__ == "__main__":
    unittest.main()
