import unittest
from workflow_resume_checkpoint.evals import run_evals, report_json
class TestEvals(unittest.TestCase):
    def test_all_pass(self):
        r=run_evals(); self.assertTrue(r["all_passed"]); self.assertEqual(r["passed"],r["total"])
    def test_report_byte_stable(self): self.assertEqual(report_json(), report_json())
    def test_no_network(self):
        import socket
        orig=socket.socket
        class Blocked(orig):
            def connect(self,*a,**k): raise AssertionError("network")
        socket.socket=Blocked
        try: run_evals()
        finally: socket.socket=orig
if __name__=="__main__": unittest.main()
