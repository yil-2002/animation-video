import json, os, pathlib, subprocess, sys, tempfile, unittest
HERE = pathlib.Path(__file__).parent; ROOT = HERE.parent

def run(home, *a, env=None):
    e = dict(os.environ, FACTORY_HOME=str(home), FAKE_DIR=str(home / "fake"), **(env or {}))
    return subprocess.run([sys.executable, str(ROOT / "factory.py"), *a], capture_output=True, text=True, env=e).stdout

def setup(tmp, limit_cfg=3):
    cfg = json.loads((ROOT / "config.json").read_text())
    cfg.update(gflow_bin=str(HERE / "fake_gflow.py"), default_daily_limit=limit_cfg, delay_sec=0, retry_sleep_sec=0)
    for a in cfg["accounts"]: a["project"] = ""
    (tmp / "config.json").write_text(json.dumps(cfg))
    (tmp / "p.txt").write_text("\n".join(f"prompt {i}" for i in range(1, 13)))

class T(unittest.TestCase):
    def test_model_stepdown(self):
        """Pro quota gone -> the same account continues with Nano Banana 2 (not marked exhausted)."""
        tmp = pathlib.Path(tempfile.mkdtemp()); setup(tmp)
        out = run(tmp, "run", str(tmp / "p.txt"), env={"FAKE_LIMIT": "99", "FAKE_MODEL_QUOTA": "nano-pro"})
        st = json.loads((tmp / "state.json").read_text())["accounts"]
        self.assertIn("nano-pro", st["acc1"]["models_gone"])
        self.assertFalse(st["acc1"]["exhausted"])
        self.assertIn("nano2", out)
        self.assertEqual(sum(st[a]["used"] for a in st), 9)  # still draws until the daily cap, now on nano2

    def test_all_models_gone(self):
        tmp = pathlib.Path(tmp := tempfile.mkdtemp()); setup(tmp)
        run(tmp, "run", str(tmp / "p.txt"), env={"FAKE_LIMIT": "99", "FAKE_MODEL_QUOTA": "nano-pro,nano2,nano2-lite"})
        st = json.loads((tmp / "state.json").read_text())["accounts"]
        self.assertTrue(all(st[a]["exhausted"] for a in st))

    def test_rotation_and_stop(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); setup(tmp)
        out = run(tmp, "run", "p.txt".replace("p.txt", str(tmp / "p.txt")), env={"FAKE_LIMIT": "99"})
        st = json.loads((tmp / "state.json").read_text())["accounts"]
        self.assertEqual([st[a]["used"] for a in ("acc1", "acc2", "acc3")], [3, 3, 3])  # 9 ta, keyin to'xtaydi
        self.assertIn("qolgan: 3", out)
        # qayta ishga tushirsa: bor fayllarni o'tkazib yuboradi, baribir 0 yangi
        self.assertIn("o'tkazib yuborildi: 9", run(tmp, "run", str(tmp / "p.txt"), env={"FAKE_LIMIT": "99"}))

    def test_real_quota_detected_early(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); setup(tmp, limit_cfg=50)  # config 50 deydi, haqiqiy limit 2
        out = run(tmp, "run", str(tmp / "p.txt"), env={"FAKE_LIMIT": "2"})
        s = json.loads((tmp / "state.json").read_text())
        self.assertEqual(len(list((tmp / "out").glob("*.jpg"))), 6)
        self.assertTrue(all(a["exhausted"] for a in s["accounts"].values()))
        self.assertEqual(s["observed"]["acc1"][0]["reached_after"], 2)

    def test_auth_failure_falls_over(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); setup(tmp)
        run(tmp, "run", str(tmp / "p.txt"), env={"FAKE_LIMIT": "99", "FAKE_AUTHFAIL": "acc2"})
        s = json.loads((tmp / "state.json").read_text())["accounts"]
        self.assertTrue(s["acc2"]["needs_login"]); self.assertEqual(s["acc2"]["used"], 0)
        self.assertEqual(s["acc1"]["used"] + s["acc3"]["used"], 6)

    def test_no_session_rc2_falls_over(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); setup(tmp)
        out = run(tmp, "run", str(tmp / "p.txt"), env={"FAKE_LIMIT": "99", "FAKE_NOSESSION": "acc2"})
        s = json.loads((tmp / "state.json").read_text())["accounts"]
        self.assertTrue(s["acc2"]["needs_login"]); self.assertEqual(s["acc2"]["used"], 0)
        self.assertEqual(s["acc1"]["used"] + s["acc3"]["used"], 6)
        self.assertIn("xato: 0", out)

    def test_run_clears_needs_login_keeps_observed(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); setup(tmp)
        import datetime
        acc = {"used": 0, "exhausted": False, "needs_login": True}
        obs = {"acc1": [{"date": "2026-01-01", "reached_after": 5}]}
        (tmp / "state.json").write_text(json.dumps({"date": datetime.date.today().isoformat(),
            "accounts": {p: dict(acc) for p in ("acc1", "acc2", "acc3")}, "observed": obs}))
        (tmp / "p3.txt").write_text("a\nb\nc")
        out = run(tmp, "run", str(tmp / "p3.txt"), env={"FAKE_LIMIT": "99", "FAKE_NOSESSION": "acc3"})
        s = json.loads((tmp / "state.json").read_text())
        self.assertFalse(s["accounts"]["acc1"]["needs_login"]); self.assertFalse(s["accounts"]["acc2"]["needs_login"])
        self.assertTrue(s["accounts"]["acc3"]["needs_login"])             # login yo'q -> qayta belgilandi
        self.assertEqual(s["accounts"]["acc1"]["used"] + s["accounts"]["acc2"]["used"], 3)
        self.assertEqual(s["observed"], obs)                              # observed saqlangan
        self.assertIn("Tayyor: 3", out)

    def test_upscale_2k_with_retry(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); setup(tmp)
        run(tmp, "run", str(tmp / "p.txt"), env={"FAKE_LIMIT": "99", "FAKE_UPFAIL": "2"})  # 2 marta exit 23, keyin ok
        outs = sorted((tmp / "out").glob("*.jpg"))
        self.assertEqual(len(outs), 9)
        self.assertEqual(outs[0].read_bytes(), b"2k")                     # yakuniy fayl 2K
        self.assertTrue(list((tmp / "out" / "_1k").glob("*.jpg")))        # asl 1K saqlangan

    def test_upscale_failure_keeps_1k(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); setup(tmp)
        run(tmp, "run", str(tmp / "p.txt"), env={"FAKE_LIMIT": "99", "FAKE_UPFAIL": "999"})
        first = sorted((tmp / "out").glob("*.jpg"))[0]
        self.assertEqual(first.read_bytes(), b"1k")                       # upscale yiqilsa 1K qoladi

    def test_calibrate(self):
        tmp = pathlib.Path(tempfile.mkdtemp()); setup(tmp)
        out = run(tmp, "calibrate", "acc1", "--max", "20", env={"FAKE_LIMIT": "7"})
        self.assertIn("7 ta muvaffaqiyatli", out)

if __name__ == "__main__": unittest.main()
