import datetime as dt
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from run import CST, valid_quotes, valid_index, publish, git, read


class MorningTests(unittest.TestCase):
    def quote(self):
        return dict(status="ok", requested_count=120, fresh_quote_pct=60,
                    coverage_pct=70, quote_time_latest="2026-12-10T10:02:00+08:00",
                    fetched_at="2026-12-10T10:02:20+08:00")

    def test_validators(self):
        q = self.quote()
        self.assertTrue(valid_quotes(q, "2026-12-10"))
        for key, invalid in [("quote_time_latest", "2026-12-09T16:15:00+08:00"),
                             ("fetched_at", "2026-12-10T10:11:00+08:00"),
                             ("fresh_quote_pct", 59), ("coverage_pct", 69),
                             ("requested_count", 121)]:
            self.assertFalse(valid_quotes(dict(q, **{key: invalid}), "2026-12-10"))
        self.assertFalse(valid_index({"status": "ok", "date": "2026-12-09"}, "2026-12-10"))

    def test_first_publish_and_idempotence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bare = root / "origin.git"
            git("init", "--bare", bare)
            payload = {"status":"ok","date":"2026-12-10","collected_at":"2026-12-10T10:02:20+08:00","indices":{k:{"quote_time":"2026-12-10T10:02:00+08:00"} for k in ("sh000001","sz399001")}}
            for sub in ["first", "second"]:
                (root / sub).mkdir()
            self.assertEqual(publish(str(bare), "morning-feed", payload, "2026-12-10", root, root/"first"), "published")
            self.assertEqual(publish(str(bare), "morning-feed", payload, "2026-12-10", root, root/"second"), "already published")
            self.assertEqual(json.loads(git("--git-dir="+str(bare), "show", "morning-feed:data/morning_snapshot.json")), payload)
            self.assertFalse(git("--git-dir="+str(bare), "branch", "--list", "main"))

if __name__ == "__main__":
    unittest.main()
