"""Actual temporary Git repositories, no network or publication."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from restore_generated_feed_paths import restore

class RestoreFeedTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.git("init","-q")
        self.git("config","user.email","fixture@example.invalid")
        self.git("config","user.name","Fixture")
        self.write("feeds/a.json","base-a")
        self.write("feeds/b.json","base-b")
        self.write("feeds/today.json","base-today")
        self.write("hz/hazards.json","base-editorial")
        self.commit()
        self.base=self.git("rev-parse","HEAD").strip()
        self.write("feeds/a.json","generated-a")
        self.write("feeds/today.json","generated-today")
        self.commit()
        self.generated=self.git("rev-parse","HEAD").strip()
        self.git("checkout","--detach",self.base)
    def git(self,*args):
        return subprocess.check_output(["git","-C",str(self.root),*args],stderr=subprocess.STDOUT,text=True)
    def write(self,name,data):
        p=self.root/name
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(data)
    def commit(self):
        self.git("add",".")
        self.git("commit","-qm","fixture")
    def read(self,name): return (self.root/name).read_text()
    def test_preserve_unrelated_remote_changes(self):
        self.write("feeds/b.json","remote-b")
        self.write("feeds/today.json","remote-today")
        self.write("hz/hazards.json","remote-editorial")
        self.commit()
        self.assertEqual(restore(self.root,self.generated,daily=True),["feeds/a.json"])
        self.assertEqual(self.read("feeds/a.json"),"generated-a")
        self.assertEqual(self.read("feeds/b.json"),"remote-b")
        self.assertEqual(self.read("feeds/today.json"),"remote-today")
        self.assertEqual(self.read("hz/hazards.json"),"remote-editorial")
    def test_conflict_blocks_before_write(self):
        self.write("feeds/a.json","remote-a")
        self.commit()
        with self.assertRaises(ValueError): restore(self.root,self.generated)
        self.assertEqual(self.read("feeds/a.json"),"remote-a")
        self.assertEqual(self.read("feeds/today.json"),"base-today")
    def test_already_equal_not_conflict(self):
        self.write("feeds/a.json","generated-a")
        self.commit()
        self.assertEqual(restore(self.root,self.generated,daily=True),[])
    def test_dirty_checkout_blocks(self):
        self.write("feeds/b.json","dirty")
        with self.assertRaises(ValueError): restore(self.root,self.generated)
    def test_untracked_collision_blocks_all_writes(self):
        self.git("checkout","--detach",self.generated)
        self.write("feeds/new.json","generated-new")
        self.commit()
        generated=self.git("rev-parse","HEAD").strip()
        self.git("checkout","--detach",self.generated)
        self.write("feeds/new.json","untracked-local")
        with self.assertRaisesRegex(ValueError,"concurrent generated feed conflict"):
            restore(self.root,generated)
        self.assertEqual(self.read("feeds/new.json"),"untracked-local")

    def test_literal_brackets_do_not_restore_unrelated_file(self):
        self.write("feeds/[a].json","literal-old")
        self.commit()
        base=self.git("rev-parse","HEAD").strip()
        self.write("feeds/[a].json","literal-new")
        self.commit()
        generated=self.git("rev-parse","HEAD").strip()
        self.git("checkout","--detach",base)
        self.write("feeds/a.json","remote-a")
        self.commit()
        self.assertEqual(restore(self.root,generated),["feeds/[a].json"])
        self.assertEqual(self.read("feeds/[a].json"),"literal-new")
        self.assertEqual(self.read("feeds/a.json"),"remote-a")

    def test_unrelated_base_blocks(self):
        self.write("feeds/b.json","alternate-base")
        self.commit()
        self.write("feeds/a.json","alternate-generated")
        self.commit()
        generated=self.git("rev-parse","HEAD").strip()
        self.git("checkout","--detach",self.generated)
        with self.assertRaisesRegex(ValueError,"not an ancestor"):
            restore(self.root,generated)
        self.assertEqual(self.read("feeds/a.json"),"generated-a")

    def test_non_daily_restores_today(self):
        self.assertEqual(restore(self.root,self.generated),["feeds/a.json","feeds/today.json"])
        self.assertEqual(self.read("feeds/today.json"),"generated-today")
