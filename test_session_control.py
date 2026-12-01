import tempfile, unittest, time, json
from pathlib import Path
from session_control import published_job, start_monitor, monitor_status, active

class SessionTests(unittest.TestCase):
    def test_published_then_live(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); state=root/'monitor_state.json'; stop=root/'monitor.stop'
            (root/'published_worker.py').write_text('import json\nprint(json.dumps({"stage":"test"}))\nprint(json.dumps({"result":2}))\n')
            (root/'worker.py').write_text('import time\ntime.sleep(.4)\n')
            r={'proc':None,'log':None}; stages=[]
            self.assertEqual(published_job(r,root,{'url':'test'},stages.append),2)
            self.assertFalse(r['published_busy']); self.assertEqual(stages,['test'])
            stop.touch(); self.assertTrue(start_monitor(r,root,state,stop,{'url':'live'})); self.assertFalse(stop.exists()); self.assertTrue(active(r))
            self.assertFalse(start_monitor(r,root,state,stop,{}))
            r['proc'].wait(timeout=5); self.assertFalse(monitor_status(r,state)['running']); self.assertIsNone(r['log'])
            self.assertTrue(start_monitor(r,root,state,stop,{})); r['proc'].wait(timeout=5); monitor_status(r,state)
    def test_failed_published_releases_busy(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); (root/'published_worker.py').write_text('raise RuntimeError("test")')
            r={'proc':None,'log':None}
            with self.assertRaises(RuntimeError): published_job(r,root,{},lambda x:None)
            self.assertFalse(r['published_busy'])
    def test_live_stop_then_published(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); state=root/'monitor_state.json'; stop=root/'monitor.stop'
            (root/'worker.py').write_text('import time\nfrom pathlib import Path\nwhile not Path("monitor.stop").exists(): time.sleep(.02)\ntime.sleep(.15)\n')
            (root/'published_worker.py').write_text('import json\nprint(json.dumps({"result":1}))\n')
            r={'proc':None,'log':None}
            self.assertTrue(start_monitor(r,root,state,stop,{}))
            stop.touch()
            with self.assertRaises(RuntimeError): published_job(r,root,{},lambda x:None)
            r['proc'].wait(timeout=5)
            self.assertFalse(active(r)); monitor_status(r,state)
            self.assertEqual(published_job(r,root,{},lambda x:None),1)
            self.assertFalse(r['published_busy'])
if __name__=='__main__': unittest.main()
