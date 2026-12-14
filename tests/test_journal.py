import unittest, json
from workflow_resume_checkpoint.journal import load_journal
class TestJournal(unittest.TestCase):
    def test_load(self):
        j=load_journal(json.dumps({"run_id":"r1","steps":[{"step_id":"a","status":"completed"}]}))
        self.assertEqual(j.run_id,"r1"); self.assertIsNone(j.in_flight())
    def test_missing_run_id(self):
        with self.assertRaises(ValueError): load_journal("{}")
if __name__=="__main__": unittest.main()
