import unittest
from workflow_resume_checkpoint.sweep import run_sweep
class TestSweep(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.s=run_sweep()
    def test_matrix_size(self): self.assertEqual(self.s["scenario_count"], 22)  # (6 boundaries + 5 sent) x 2 probe
    def test_zero_double_fires(self): self.assertEqual(self.s["double_fires"],0)
    def test_all_unknowns_escalated(self): self.assertGreater(self.s["unknowns"],0); self.assertEqual(self.s["unknowns_escalated"],self.s["unknowns"]); self.assertEqual(self.s["unknown_escalation_rate"],1.0)
    def test_zero_guessed(self): self.assertEqual(self.s["unknowns_guessed"],0)
    def test_unknown_count(self): self.assertEqual(self.s["unknowns"],5)  # 5 sent points x probe=no
if __name__=="__main__": unittest.main()
