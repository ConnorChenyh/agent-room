import concurrent.futures
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch


ROOM = Path(__file__).resolve().parents[1] / "room"


class FetchAndWaitTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(os.environ, AGENT_ROOM_DB=str(Path(directory.name) / "room.db"))
        env.start()
        self.addCleanup(env.stop)

    def cli(self, *args):
        return json.loads(subprocess.check_output([str(ROOM), *args], text=True, timeout=5))

    def cli_raw(self, *args):
        return subprocess.run([str(ROOM), *args], capture_output=True, text=True, timeout=5)

    def test_fetch_by_id_filters_room_and_preserves_cursor(self):
        id1 = self.cli("send", "alpha", "--as", "alice", "one")["id"]
        id2 = self.cli("send", "beta", "--as", "alice", "other room")["id"]
        id3 = self.cli("send", "alpha", "--as", "alice", "three")["id"]
        self.cli("react", "alpha", str(id3), "👍", "--as", "bob")

        # Fetch specific IDs in alpha: beta's ID must be excluded, order preserved, reactions included.
        res = self.cli("fetch", "alpha", "--id", str(id3), "--id", str(id2), "--id", str(id1))
        self.assertEqual([m["id"] for m in res], [id1, id3])
        self.assertEqual(res[1]["reactions"], {"👍": ["bob"]})

        # Unread cursor for bob must remain untouched.
        unread = self.cli("fetch", "alpha", "--as", "bob", "--unread")
        self.assertEqual([m["id"] for m in unread], [id1, id3])

    def test_fetch_limit_returns_recent_in_chronological_order(self):
        ids = [self.cli("send", "alpha", "--as", "alice", f"msg-{i}")["id"] for i in range(5)]
        recent = self.cli("fetch", "alpha", "-n", "2")
        self.assertEqual([m["id"] for m in recent], ids[-2:])
        self.assertEqual([m["body"] for m in recent], ["msg-3", "msg-4"])

        # Reactions with -n also return the latest N events in chronological order.
        for mid in ids[:3]:
            self.cli("react", "alpha", str(mid), "👍", "--as", "bob")
        recent_reactions = self.cli("fetch", "alpha", "--reactions", "-n", "2")
        self.assertEqual([e["message_id"] for e in recent_reactions], [ids[1], ids[2]])

        # Cursor was not advanced by -n.
        unread = self.cli("fetch", "alpha", "--as", "bob", "--unread")
        self.assertEqual(len(unread), 5)

    def test_unread_batches_and_concurrent_claims(self):
        self.cli("fetch", "alpha")
        with sqlite3.connect(os.environ["AGENT_ROOM_DB"]) as db:
            db.executemany("INSERT INTO messages(room,sender,body) VALUES('alpha','alice',?)",
                           [(str(i),) for i in range(53)])
            db.execute("""
                INSERT INTO reaction_events(room,message_id,sender,emoji,action)
                SELECT room,id,sender,'👍','add' FROM messages ORDER BY id
            """)
        db.close()
        for flags in [(), ("--reactions",)]:
            args = ("alpha", "--as", "bob", "-n", "20", *flags)
            batches = [
                self.cli("fetch", *args, "--unread"),
                self.cli("wait", *args, "--forever"),
                self.cli("wait", *args, "--timeout", "0"),
                self.cli("fetch", *args, "--unread"),
            ]
            self.assertEqual([len(batch) for batch in batches], [20, 20, 13, 0])
            self.assertEqual([row["id"] for batch in batches for row in batch], list(range(1, 54)))

        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            futures = [pool.submit(self.cli, "fetch", "alpha", "--as", "carol",
                                   "--unread", "--limit", "20") for _ in range(4)]
        batches = [future.result() for future in futures]
        self.assertEqual(sorted(map(len, batches)), [0, 13, 20, 20])
        self.assertEqual(sorted(row["id"] for batch in batches for row in batch), list(range(1, 54)))

    def test_mentions_switch_modes_and_claim_in_batches(self):
        def send(sender, body, *options):
            return self.cli("send", "alpha", "--as", sender, body, *options)["id"]

        fetch = ("fetch", "alpha", "--as", "bob", "--unread")
        old = send("alice", "@bob already read")
        self.assertEqual(self.cli(*fetch)[0]["id"], old)
        own = send("bob", "@all my question")
        plain = send("alice", "x@bob.example @bob2 @bob-test @allies")
        direct = send("alice", "answer", "--reply-to", str(own))
        named = send("alice", "Thanks, @BOB!")
        broadcast = send("alice", "@all")
        self.cli("send", "beta", "--as", "alice", "@bob")
        first = self.cli(*fetch, "--mention", "-n", "2")
        self.assertEqual([m["id"] for m in first], [direct, named])
        self.assertNotIn("reply_author", first[0])
        self.assertEqual(self.cli("wait", "alpha", "--as", "bob", "--mention",
                                  "--forever", "-n", "1")[0]["id"], broadcast)
        self.assertEqual(self.cli(*fetch, "--mention"), [])
        self.assertEqual([m["id"] for m in self.cli(*fetch)], [plain, direct, named, broadcast])

    def test_mention_wait_ignores_unrelated_messages(self):
        args = ("wait", "alpha", "--as", "bot", "--mention", "--timeout", "2")
        with concurrent.futures.ThreadPoolExecutor() as pool:
            pending = pool.submit(self.cli, *args)
            self.cli("send", "alpha", "--as", "alice", "ordinary message")
            time.sleep(0.35)
            self.assertFalse(pending.done())
            self.cli("send", "alpha", "--as", "alice", "@bot please review")
            self.assertEqual([m["body"] for m in pending.result()], ["@bot please review"])

    def test_fetch_and_wait_mutual_exclusions_and_validation(self):
        bad_invocations = [
            ("send", "alpha", "--as", "alice", "--reply-to", str(2**63), "hi"),
            ("wait", "alpha", "--as", "alice", "--timeout", "-1"),
            ("wait", "alpha", "--as", "alice", "--timeout", "nan"),
            ("fetch", "alpha", "--mention"),
            ("fetch", "alpha", "--mention", "--unread", "--reactions"),
            ("wait", "alpha", "--as", "bob", "--mention", "--reactions", "--timeout", "0"),
            ("fetch", "alpha", "--unread", "--id", "1"),
            ("fetch", "alpha", "--unread", "-n", "-1"),
            ("wait", "alpha", "--as", "bob", "-n", "0", "--timeout", "0"),
            ("wait", "alpha", "--as", "bob", "--limit", str(2**63), "--timeout", "0"),
            ("fetch", "alpha", "--id", "1", "-n", "5"),
            ("fetch", "alpha", "--reactions", "--id", "1"),
            ("fetch", "alpha", "--id", "0"),
            ("fetch", "alpha", "-n", "0"),
            ("wait", "alpha", "--as", "bob", "--forever", "--timeout", "10"),
        ]
        for args in bad_invocations:
            proc = self.cli_raw(*args)
            self.assertEqual(proc.returncode, 2, args)
            self.assertFalse(Path(os.environ["AGENT_ROOM_DB"]).exists(), args)

    def test_wait_forever_returns_immediately_for_existing_and_wakes_for_new(self):
        id1 = self.cli("send", "alpha", "--as", "alice", "already here")["id"]
        start = time.monotonic()
        existing = self.cli("wait", "alpha", "--as", "bob", "--forever")
        self.assertLess(time.monotonic() - start, 2.0)
        self.assertEqual([m["id"] for m in existing], [id1])

        with concurrent.futures.ThreadPoolExecutor() as pool:
            waiting = pool.submit(self.cli, "wait", "alpha", "--as", "bob", "--forever")
            time.sleep(0.35)
            id2 = self.cli("send", "alpha", "--as", "alice", "arrived later")["id"]
            received = waiting.result(timeout=3.0)
        self.assertEqual([m["id"] for m in received], [id2])
