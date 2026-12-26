"""A full publish must not wipe out corrections made directly on the published site. Offline: real git, no network."""
import contextlib, hashlib, io, json, os, shutil, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, "tools"))
import keep_live_edits as K

HTML = "<html><body><h1>%s</h1><p>%s</p><script src=\"/assets/site.js?v=%s\"></script></body></html>"


class KeepLiveEdits(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.d, True)
        for v in ("base", "live", "new"):
            for i in range(120): self.put(v, "public/f/%d.txt" % i, "same")

    def put(self, v, rel, s):
        p = os.path.join(self.d, v, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w", encoding="utf-8").write(s)

    def get(self, v, rel): return open(os.path.join(self.d, v, rel), encoding="utf-8").read()

    def versions(self, rel, base, live, new): [self.put(v, rel, s) for v, s in (("base", base), ("live", live), ("new", new)) if s is not None]

    def go(self):
        a = [os.path.join(self.d, v) for v in ("base", "live", "new")]
        with contextlib.redirect_stdout(io.StringIO()): K.main(["--base", a[0], "--live", a[1], "--new", a[2]])
        return json.load(open(os.path.join(a[2], K.MEMORY), encoding="utf-8"))["files"]

    def test_untouched_pages_take_the_new_version(self):
        self.versions("public/a/index.html", HTML % ("Kenya", "old", "11111111"), HTML % ("Kenya", "old", "22222222"), HTML % ("Kenya", "new", "33333333")); self.assertEqual(self.go(), {}); self.assertIn("new", self.get("new", "public/a/index.html"))

    def test_a_correction_src_does_not_have_is_kept_and_reported(self):
        self.versions("public/a/index.html", HTML % ("Kenya", "100,000", "1"), HTML % ("Kenya", "on request", "1"), HTML % ("Kenya", "100,000", "1") + "<i>new data</i>")
        self.assertIn("public/a/index.html", self.go()); self.assertIn("on request", self.get("new", "public/a/index.html"))

    def test_a_correction_src_already_has_does_not_freeze_the_page(self):
        self.versions("public/a/index.html", HTML % ("Kenya", "100,000", "1"), HTML % ("Kenya", "on request", "1"), HTML % ("Kenya 2027", "on request", "1")); self.assertEqual(self.go(), {}); self.assertIn("2027", self.get("new", "public/a/index.html"))

    def test_text_removed_on_live_does_not_come_back(self):
        self.versions("public/a.js", "one\nwrong\ntwo", "one\ntwo", "one\nwrong\ntwo\nthree"); self.assertIn("public/a.js", self.go()); self.assertNotIn("wrong", self.get("new", "public/a.js"))

    def next_round(self, rel, live, new):
        """The publish happened: what was published becomes live (with its memory) and base; then src generates again."""
        for v in ("base", "live"): shutil.rmtree(os.path.join(self.d, v)); shutil.copytree(os.path.join(self.d, "new"), os.path.join(self.d, v))
        shutil.rmtree(os.path.join(self.d, "base", "ops")); [self.put(v, rel, t) if t is not None else os.path.exists(os.path.join(self.d, v, rel)) and os.remove(os.path.join(self.d, v, rel)) for v, t in (("live", live), ("new", new))]

    def test_a_file_taken_down_on_live_stays_down_after_a_publish_that_did_not_generate_it(self):
        rel = "public/withdrawn.html"; self.versions(rel, "old page", None, None); self.assertEqual(self.go()[rel]["why"], "taken down on live")       # src does not make it this time: remembered all the same
        self.next_round(rel, None, "old page again"); self.assertEqual(self.go()[rel]["why"], "taken down on live"); self.assertFalse(os.path.exists(os.path.join(self.d, "new", rel)))
        self.next_round(rel, None, None); self.assertIn(rel, self.go()); self.next_round(rel, None, "third time"); self.assertIn(rel, self.go()); self.assertFalse(os.path.exists(os.path.join(self.d, "new", rel)))

    def test_the_same_value_somewhere_else_is_not_the_correction(self):
        page = "<h2>A</h2><p>%s</p><h2>B</h2><p>%s</p>"; rel = "public/a/index.html"
        self.versions(rel, page % (100, 300), page % (200, 300), page % (400, 200)); self.assertIn(rel, self.go()); self.assertEqual(self.get("new", rel), page % (200, 300))
        self.versions(rel, page % (100, 300), page % (200, 300), page % (200, 500)); self.assertNotIn(rel, self.go()); self.assertEqual(self.get("new", rel), page % (200, 500))
        self.versions(rel, page % (100, 300), page % (200, 300), "<h2>A2</h2><p>200</p><h2>B</h2><p>300</p>"); self.assertNotIn(rel, self.go())      # one neighbour rewritten in src, the correction is at its place

    def test_a_remembered_correction_survives_a_change_next_to_it(self):
        rel = "public/a.txt"; self.versions(rel, "A\nwrong\nB", "A\nright\nB", "A\nwrong\nB"); self.assertIn(rel, self.go())
        self.next_round(rel, "A2\nright\nB", "A2\nwrong\nB"); self.assertIn(rel, self.go()); self.assertEqual(self.get("new", rel), "A2\nright\nB")
        self.next_round(rel, "A2\nright\nB", "A3\nright\nB"); self.assertNotIn(rel, self.go()); self.assertEqual(self.get("new", rel), "A3\nright\nB")

    def test_a_symbolic_link_stops_the_publish_and_nothing_outside_is_copied(self):
        secret = os.path.join(self.d, "outside.txt"); open(secret, "w").write("not public")
        for v in ("live", "new", "base"):
            link = os.path.join(self.d, v, "public", "a.txt"); os.symlink(secret, link)
            with self.assertRaises(SystemExit) as e: self.go()
            self.assertIn("symbolic link", str(e.exception)); os.remove(link)
        os.symlink(self.d, os.path.join(self.d, "live", "public", "dir")); self.assertRaises(SystemExit, self.go); os.remove(os.path.join(self.d, "live", "public", "dir"))
        self.assertFalse(any("not public" in open(os.path.join(d, n), errors="ignore").read() for d, _, fs in os.walk(os.path.join(self.d, "new")) for n in fs))

    def test_files_that_exist_only_on_live_and_pictures_are_kept(self):
        self.put("live", "public/extra/index.html", "x")
        for v, b in (("base", b"\x89\0a"), ("live", b"\x89\0b"), ("new", b"\x89\0a")): open(os.path.join(self.d, v, "public/p.webp"), "wb").write(b)
        kept = self.go(); self.assertEqual(sorted(kept), ["public/extra/index.html", "public/p.webp"]); self.assertEqual(open(os.path.join(self.d, "new/public/p.webp"), "rb").read(), b"\x89\0b")

    def test_a_kept_correction_is_still_protected_at_the_next_publish_until_src_has_it(self):
        self.versions("public/a/index.html", HTML % ("Kenya", "wrong", "1"), HTML % ("Kenya", "right", "1"), HTML % ("Kenya", "wrong", "1")); self.go()
        for v in ("base", "live"): shutil.rmtree(os.path.join(self.d, v)); shutil.copytree(os.path.join(self.d, "new"), os.path.join(self.d, v))      # that publish is now both the last one and what is live
        self.put("new", "public/a/index.html", HTML % ("Kenya", "wrong", "1")); self.assertIn("public/a/index.html", self.go()); self.assertIn("right", self.get("new", "public/a/index.html"))
        self.put("new", "public/a/index.html", HTML % ("Kenya 2028", "right", "1")); self.assertEqual(self.go(), {}); self.assertIn("2028", self.get("new", "public/a/index.html"))

    def test_src_can_replace_one_exact_live_version_on_purpose(self):
        self.versions("public/a/index.html", "<p>base</p>", "<p>mistake</p>", "<p>fixed</p>"); f = os.path.join(self.d, "s.json"); a = [os.path.join(self.d, v) for v in ("base", "live", "new")]
        json.dump({"public/a/index.html": {"live": hashlib.sha256(b"<p>mistake</p>").hexdigest()}}, open(f, "w")); self.assertEqual(K.decide(*a, superseded=f)[:2], ({}, {}))
        self.put("live", "public/a/index.html", "<p>edited again</p>"); self.assertIn("public/a/index.html", K.decide(*a, superseded=f)[0])

    # --- independent review of e22d892 (2026-12-26 20:09): each of these lost or revived something ---
    def publish(self):
        """The new folder becomes both the last full publish and what is live."""
        for v in ("base", "live"): shutil.rmtree(os.path.join(self.d, v)); shutil.copytree(os.path.join(self.d, "new"), os.path.join(self.d, v))

    def test_a_page_taken_down_on_live_stays_down_until_src_is_allowed_to_bring_it_back(self):
        for v in ("base", "new"): self.put(v, "public/withdrawn.html", "<p>x</p>")
        self.assertEqual(self.go()["public/withdrawn.html"]["why"], "taken down on live"); self.assertFalse(os.path.exists(os.path.join(self.d, "new/public/withdrawn.html")))
        self.publish(); self.put("new", "public/withdrawn.html", "<p>y</p>"); self.assertIn("public/withdrawn.html", self.go()); self.assertFalse(os.path.exists(os.path.join(self.d, "new/public/withdrawn.html")))
        self.put("new", "public/withdrawn.html", "<p>y</p>"); f = os.path.join(self.d, "s.json"); json.dump({"public/withdrawn.html": {"live": "absent"}}, open(f, "w")); self.assertEqual(K.decide(*[os.path.join(self.d, v) for v in ("base", "live", "new")], superseded=f)[1], {})

    def test_a_file_src_dropped_is_not_copied_back(self):
        for v in ("base", "live"): self.put(v, "functions/obsolete.js", "old")
        self.assertEqual(self.go(), {}); self.assertFalse(os.path.exists(os.path.join(self.d, "new/functions/obsolete.js")))

    def test_two_values_swapped_on_live_are_an_edit(self):
        s = "<h2>A</h2><p>%s</p><h2>B</h2><p>%s</p>"; self.versions("public/a.html", s % (100, 200), s % (200, 100), s % (100, 200)); self.assertIn("public/a.html", self.go()); self.assertEqual(self.get("new", "public/a.html"), s % (200, 100))
        self.versions("public/a.html", s % (100, 200), s % (200, 100), "<p>new</p>" + s % (200, 100)); self.assertEqual(self.go(), {})

    def test_the_same_edit_made_in_many_places_must_be_in_all_of_them(self):
        s = "<li>x</li><b>%s</b><li>y</li>"; self.versions("public/a.html", s % 1 * 3, s % 2 * 3, s % 2 * 2 + s % 1); self.assertIn("public/a.html", self.go())

    def test_a_file_added_on_live_is_not_replaced_later_by_a_different_one(self):
        self.put("live", "public/extra.html", "by hand"); self.assertIn("public/extra.html", self.go()); self.publish()
        self.put("new", "public/extra.html", "something else"); self.assertIn("public/extra.html", self.go()); self.assertEqual(self.get("new", "public/extra.html"), "by hand"); self.publish()
        self.put("new", "public/extra.html", "by hand"); self.assertEqual(self.go(), {})

    def test_an_older_correction_changed_again_on_live_follows_the_newest_one(self):
        self.versions("public/a.js", "one\nwrong\ntwo", "one\nright\ntwo", "one\nwrong\ntwo"); self.go(); self.publish(); self.put("live", "public/a.js", "one\nbest\ntwo"); self.put("new", "public/a.js", "one\nwrong\ntwo"); self.go(); self.assertIn("best", self.get("new", "public/a.js"))
        self.publish(); self.put("new", "public/a.js", "one\nbest\ntwo\nthree"); self.assertEqual(self.go(), {})

    def test_the_second_base_only_helps_and_an_untouched_page_is_never_an_edit(self):
        self.versions("public/a.html", "<p>forward</p>", "<p>forward</p>", "<p>own page</p>"); shutil.copytree(os.path.join(self.d, "base"), os.path.join(self.d, "lang")); open(os.path.join(self.d, "lang/public/a.html"), "w").write("<p>own page</p>")
        b, l, n = [[os.path.join(self.d, v) for v in ("base", "lang")]] + [os.path.join(self.d, v) for v in ("live", "new")]; self.assertEqual(K.decide(b, l, n)[:2], ({}, {})); self.put("live", "public/a.html", "<p>own page</p>"); self.put("new", "public/a.html", "<p>own page 2</p>"); self.assertEqual(K.decide(b, l, n)[:2], ({}, {}))

    def test_a_missing_version_stops_the_publish(self):
        shutil.rmtree(os.path.join(self.d, "base"))
        with self.assertRaises(SystemExit): self.go()


class Versions(unittest.TestCase):
    def git(self, *a): return subprocess.run(["git", "-C", self.repo, "-c", "user.name=t", "-c", "user.email=t@t"] + list(a), check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, text, msg):
        for top in K.ROOTS: os.makedirs(os.path.join(self.repo, top), exist_ok=True); open(os.path.join(self.repo, top, "a.txt"), "w").write(text)
        self.git("add", "-A"); self.git("commit", "-qm", msg); return self.git("rev-parse", "HEAD")

    def test_base_is_the_last_full_publish_and_live_is_the_newest_commit(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True); self.repo = os.path.join(d, "origin"); subprocess.run(["git", "init", "-q", "-b", "live", self.repo], check=True); self.git("config", "uploadpack.allowFilter", "true"); self.git("config", "uploadpack.allowAnySHA1InWant", "true")
        self.commit("0", "start"); self.commit("published", "site\n\nWMM-Publish: full"); last = self.commit("by hand", "fix by hand")
        clone = os.path.join(d, "clone"); subprocess.run(["git", "clone", "-q", "-b", "live", "file://" + self.repo, clone], check=True); out = os.path.join(d, "out")
        r = subprocess.run(["bash", os.path.join(ROOT, "tools", "live_versions.sh"), out, clone], capture_output=True, text=True); self.assertEqual((r.returncode, r.stdout.strip()), (0, last), r.stderr)
        self.assertEqual([open(os.path.join(out, v, "public/a.txt")).read() for v in ("base", "live")], ["published", "by hand"])

    def test_a_folder_with_other_files_is_never_emptied(self):
        d = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, d, True); open(os.path.join(d, "mine.txt"), "w").write("x"); subprocess.run(["git", "init", "-q", d + "/r"], check=True); subprocess.run(["git", "-C", d + "/r", "remote", "add", "origin", "file:///none"], check=True)
        r = subprocess.run(["bash", os.path.join(ROOT, "tools", "live_versions.sh"), d, d + "/r"], capture_output=True, text=True); self.assertNotEqual(r.returncode, 0); self.assertTrue(os.path.exists(os.path.join(d, "mine.txt"))); self.assertTrue(os.path.exists(d + "/r/.git"))

    def test_publish_protects_live_before_replacing_it_and_stops_if_live_moved(self):
        s = open(os.path.join(ROOT, "tools", "publish_cf.sh"), encoding="utf-8").read()
        at = [s.index(x) for x in ("tools/one_language.py cf/public", "tools/live_versions.sh", "tools/keep_live_edits.py --base", "check_country_release_parity.py", '= "$LIVE_SEEN" ]', "rm -rf public functions", "cf/ops/kept_live.json ops/kept_live.json", "git commit -qm")]
        self.assertEqual(at, sorted(at)); self.assertIn("\nWMM-Publish: full\n", s)


if __name__ == "__main__": unittest.main()
