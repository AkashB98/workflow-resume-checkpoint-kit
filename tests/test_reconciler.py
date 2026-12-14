import unittest
from workflow_resume_checkpoint.models import Journal, Step
from workflow_resume_checkpoint.probes import ReceiverRegistry
from workflow_resume_checkpoint.reconciler import reconcile
S=Step
def plan(steps, landed): return reconcile(Journal("t", tuple(steps)), ReceiverRegistry(landed))
class TestReconciler(unittest.TestCase):
    def test_landed_skips(self):
        p=plan([S("a","e-a","in_flight",True)], {"e-a":True}); self.assertEqual(p.decisions[0].action,"skip"); self.assertEqual(p.decisions[0].verdict,"landed")
    def test_not_landed_retries_only_when_authoritative(self):
        p=plan([S("a","e-a","in_flight",True,True)], {"e-a":False}); self.assertEqual(p.decisions[0].action,"retry"); self.assertEqual(p.decisions[0].verdict,"not_landed")
    def test_negative_non_authoritative_escalates(self):
        # "not found" does not prove absence — receiver may still be processing
        p=plan([S("a","e-a","in_flight",True,False)], {"e-a":False}); self.assertEqual(p.decisions[0].verdict,"unknown_no_lookup"); self.assertEqual(p.decisions[0].action,"escalate")
    def test_negative_default_is_not_authoritative(self):
        p=plan([S("a","e-a","in_flight",True)], {"e-a":False}); self.assertEqual(p.decisions[0].action,"escalate")
    def test_no_probe_escalates_even_if_record_exists(self):
        p=plan([S("a","e-a","in_flight",False)], {"e-a":True}); self.assertEqual(p.decisions[0].verdict,"unknown_no_lookup"); self.assertEqual(p.decisions[0].action,"escalate")
    def test_no_key_escalates(self):
        p=plan([S("a","","in_flight",True)], {}); self.assertEqual(p.decisions[0].action,"escalate")
    def test_probe_no_record_escalates(self):
        p=plan([S("a","e-a","in_flight",True)], {}); self.assertEqual(p.decisions[0].action,"escalate")
    def test_completed_and_pending(self):
        p=plan([S("a","e-a","completed",True),S("b","e-b","pending",True)], {"e-a":True})
        self.assertEqual([d.action for d in p.decisions],["skip","pending"]); self.assertTrue(p.to_dict()["safe_to_resume"])
    def test_unknown_blocks_safe_resume(self):
        p=plan([S("a","e-a","in_flight",False)], {}); self.assertFalse(p.to_dict()["safe_to_resume"]); self.assertEqual(p.escalations(),["a"])
    def test_two_inflight_rejected(self):
        with self.assertRaises(ValueError): Journal.from_dict({"run_id":"x","steps":[{"step_id":"a","status":"in_flight"},{"step_id":"b","status":"in_flight"}]})
    def test_duplicate_step_rejected(self):
        with self.assertRaises(ValueError): Journal.from_dict({"run_id":"x","steps":[{"step_id":"a"},{"step_id":"a"}]})
    def test_bad_status_rejected(self):
        with self.assertRaises(ValueError): Journal.from_dict({"run_id":"x","steps":[{"step_id":"a","status":"weird"}]})
if __name__=="__main__": unittest.main()
