import os, subprocess, tempfile, unittest, hashlib

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
VG, LC = os.path.join(ROOT, "tools", "vault_guard.sh"), os.path.join(ROOT, "tools", "leak_check.sh")


def sh(*a, env=None, cwd=None):
    return subprocess.run(["bash", *a], capture_output=True, text=True, env={**os.environ, **(env or {})}, cwd=cwd)


def git(cwd, *a):
    subprocess.run(["git", "-C", cwd, "-c", "user.email=t@t", "-c", "user.name=t", *a], check=True, capture_output=True)


class VaultGuard(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.remote = os.path.join(self.d, "remote.git")
        subprocess.run(["git", "init", "-q", "--bare", self.remote], check=True)
        w = os.path.join(self.d, "w"); os.makedirs(os.path.join(w, "m"))
        git(self.d, "init", "-q", "-b", "data", w); open(os.path.join(w, "m", "vault.json"), "w").write('{"v":1}\n')
        git(w, "add", "."); git(w, "commit", "-qm", "v"); git(w, "push", "-q", self.remote, "data")
        self.site = os.path.join(self.d, "site"); os.makedirs(os.path.join(self.site, "private"))
        subprocess.run(["git", "clone", "-q", "-b", "data", self.remote, os.path.join(self.site, "data_branch")], check=True)
        self.sha = hashlib.sha256(b'{"v":1}\n').hexdigest()

    def test_match_passes(self):
        open(os.path.join(self.site, "private", ".vault_sha"), "w").write(self.sha)
        r = sh(VG, self.site); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_mismatch_missing_file_and_fetch_failure_stop(self):
        open(os.path.join(self.site, "private", ".vault_sha"), "w").write("0" * 64)
        self.assertIn("STOP", sh(VG, self.site).stdout)
        open(os.path.join(self.site, "private", ".vault_sha"), "w").write(self.sha)
        os.remove(os.path.join(self.site, "data_branch", "m", "vault.json"))
        self.assertIn("vault.json missing", sh(VG, self.site).stdout)
        git(os.path.join(self.site, "data_branch"), "checkout", "-q", "--", ".")
        git(os.path.join(self.site, "data_branch"), "remote", "set-url", "origin", os.path.join(self.d, "nope.git"))
        r = sh(VG, self.site); self.assertNotEqual(r.returncode, 0); self.assertIn("could not fetch", r.stdout)


class LeakCheck(unittest.TestCase):
    def test_secret_private_file_and_ci_without_key(self):
        d = tempfile.mkdtemp(); pub = os.path.join(d, "public"); os.makedirs(pub)
        open(os.path.join(pub, "a.html"), "w").write("hello")
        self.assertEqual(sh(LC, pub, env={"WMM_LEAK_KEY": "S3CRET-xyz", "CI": "true"}).returncode, 0)
        open(os.path.join(pub, "b.js"), "w").write("var k='S3CRET-xyz'")
        r = sh(LC, pub, env={"WMM_LEAK_KEY": "S3CRET-xyz", "CI": "true"}); self.assertNotEqual(r.returncode, 0)
        self.assertNotIn("S3CRET", r.stdout + r.stderr)
        os.remove(os.path.join(pub, "b.js")); open(os.path.join(pub, "master.key"), "w").write("x")
        self.assertNotEqual(sh(LC, pub, env={"WMM_LEAK_KEY": "S3CRET-xyz", "CI": "true"}).returncode, 0)
        os.remove(os.path.join(pub, "master.key"))
        env = {k: v for k, v in os.environ.items() if k != "WMM_LEAK_KEY"}; env["CI"] = "true"
        self.assertNotEqual(subprocess.run(["bash", LC, pub], capture_output=True, text=True, env=env).returncode, 0)


class LeakCheckV2(unittest.TestCase):
    E = {"WMM_LEAK_KEY": "S3CRET-xyz", "CI": "true"}

    def _pub(self):
        d = tempfile.mkdtemp(); pub = os.path.join(d, "public"); os.makedirs(pub)
        open(os.path.join(pub, "a.html"), "w").write("hello"); return d, pub

    def test_read_error_is_not_treated_as_clean(self):
        d, pub = self._pub(); shim = os.path.join(d, "bin"); os.makedirs(shim)
        g = os.path.join(shim, "grep"); open(g, "w").write("#!/bin/sh\nexit 2\n"); os.chmod(g, 0o755)
        r = sh(LC, pub, env={**self.E, "PATH": shim + ":" + os.environ["PATH"]}, cwd=d)
        self.assertNotEqual(r.returncode, 0); self.assertIn("read error", r.stdout)

    def test_symlink_and_staged_diff(self):
        d, pub = self._pub()
        os.symlink("/etc/hostname", os.path.join(pub, "l"))
        self.assertIn("symlink", sh(LC, pub, env=self.E, cwd=d).stdout)
        os.remove(os.path.join(pub, "l"))
        git(d, "init", "-q"); open(os.path.join(d, "x.txt"), "w").write("S3CRET-xyz"); git(d, "add", "x.txt")
        r = sh(LC, pub, env=self.E, cwd=d); self.assertIn("staged diff", r.stdout); self.assertNotIn("S3CRET", r.stdout + r.stderr)
        git(d, "rm", "-q", "--cached", "x.txt")
        self.assertEqual(sh(LC, pub, env=self.E, cwd=d).returncode, 0)


if __name__ == "__main__":
    unittest.main()
