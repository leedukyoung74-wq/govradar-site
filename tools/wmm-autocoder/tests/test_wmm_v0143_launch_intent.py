"""Durable pre-launch record tests: no real Windows children or Ollama."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import wmm_supervisor as S
import wmm_local_autocoder as M

class Child:
    def __init__(self,code): self.code=code
    def wait(self): return self.code

class DurableLaunchIntent(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory(prefix='wmm-launch-intent-')
        self.addCleanup(t.cleanup)
        base=Path(t.name)
        self.repo=base/'repo';self.repo.mkdir()
        subprocess.run(['git','init','-q'],cwd=self.repo,check=True)
        (self.repo/'src').mkdir()
        (self.repo/'src'/'seed.py').write_text('x = 1\n')
        subprocess.run(['git','add','.'],cwd=self.repo,check=True)
        subprocess.run(['git','-c','user.name=QA','-c','user.email=qa@invalid.local',
                        'commit','-qm','init'],cwd=self.repo,check=True)
        subprocess.run(['git','remote','add','origin',
                        'https://github.com/leedukyoung74-wq/govradar-site.git'],
                       cwd=self.repo,check=True)
        self.state=base/'state';self.state.mkdir()
        (self.state/'pc-config.json').write_text(json.dumps({
            'repo':str(self.repo),'mode':'local_inbox_only'}))
        db=M.db_connect(self.state)
        try:M.ensure_state_repo_binding(db,self.repo,self.state)
        finally:db.close()

    def status(self):
        return json.loads((self.state/'supervisor_status.json').read_text())

    def test_launch_intent_is_durable_before_each_spawn(self):
        observed=[]
        def spawn():
            entry=self.status()
            observed.append((entry['status'],entry['attempts'],entry.get('launch_intent_at_utc')))
            return Child(1 if len(observed)==1 else 0)
        result=S.supervise(self.state,spawn=spawn,sleep=lambda _:None)
        self.assertEqual(result['status'],'STOPPED_CLEAN_NO_RESTART')
        self.assertEqual([x[0] for x in observed],['WORKER_LAUNCH_INTENT']*2)
        self.assertEqual([x[1] for x in observed],[1,2])
        self.assertTrue(all(x[2] for x in observed))

    def test_existing_launch_intent_is_a_persistent_hold(self):
        (self.state/'supervisor_status.json').write_text(json.dumps({
            'schema':'WMM_LOCAL_SUPERVISOR_V1','status':'WORKER_LAUNCH_INTENT',
            'attempts':1,'restart_count':0}))
        called=[]
        result=S.supervise(self.state,spawn=lambda:called.append(True))
        self.assertEqual(called,[])
        self.assertEqual(result['status'],'HOLD_PREVIOUS_SESSION_UNACKNOWLEDGED')

    def test_hard_parent_death_after_launch_intent_cannot_auto_replay(self):
        def die_after_claiming_launch():
            self.assertEqual(self.status()['status'],'WORKER_LAUNCH_INTENT')
            raise SystemExit('simulated hard supervisor death before Popen return')
        with self.assertRaises(SystemExit):
            S.supervise(self.state,spawn=die_after_claiming_launch)
        self.assertEqual(self.status()['status'],'WORKER_LAUNCH_INTENT')
        calls=[]
        again=S.supervise(self.state,spawn=lambda:calls.append(1))
        self.assertEqual(calls,[])
        self.assertEqual(again['status'],'HOLD_PREVIOUS_SESSION_UNACKNOWLEDGED')

    def test_durable_write_failure_prevents_spawn(self):
        original=S.json_dump
        spawned=[]
        def io_fail_on_intent(path,payload):
            if payload.get('status')=='WORKER_LAUNCH_INTENT':
                raise OSError('simulated disk write failure')
            return original(path,payload)
        with patch.object(S,'json_dump',side_effect=io_fail_on_intent):
            result=S.supervise(self.state,spawn=lambda:spawned.append(1))
        self.assertEqual(spawned,[])
        self.assertEqual(result['status'],'HOLD_SUPERVISOR_SAFETY_GATE')

    def test_ack_quarantines_orders_without_auto_relaunch(self):
        (self.state/'supervisor_status.json').write_text(json.dumps({
            'schema':'WMM_LOCAL_SUPERVISOR_V1','status':'WORKER_LAUNCH_INTENT',
            'attempts':1,'restart_count':0}))
        receipt=S.acknowledge_prior_session(self.state)
        self.assertEqual(receipt['prior_status'],'WORKER_LAUNCH_INTENT')
        self.assertEqual(receipt['replayed_orders'],0)
        self.assertFalse(receipt['worker_started'])

if __name__=='__main__':unittest.main()
