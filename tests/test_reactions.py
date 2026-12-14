import concurrent.futures
from contextlib import closing
import curses
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch


ROOM = Path(__file__).resolve().parents[1] / "room"
CLI = runpy.run_path(str(ROOM))


class ReactionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(os.environ, AGENT_ROOM_DB=str(Path(directory.name) / "old.db"))
        env.start()
        self.addCleanup(env.stop)
        # Start with an existing message and an already-advanced legacy cursor.
        with closing(sqlite3.connect(os.environ["AGENT_ROOM_DB"])) as db:
            db.executescript("""
                CREATE TABLE messages (id INTEGER PRIMARY KEY, room TEXT, sender TEXT,
                    body TEXT, reply_to INTEGER, created TEXT DEFAULT CURRENT_TIMESTAMP);
                CREATE TABLE cursors (room TEXT, actor TEXT, last_id INTEGER, PRIMARY KEY(room, actor));
                INSERT INTO messages(room,sender,body) VALUES ('review','alice','Ready?');
                INSERT INTO cursors VALUES ('review','bot',1);
            """)

    def cli(self, *args):
        return json.loads(subprocess.check_output([str(ROOM), *args], text=True))

    def test_concurrent_changes_and_separate_cursors(self):
        add = ("react", "review", "1", "👍", "--as", "alice")
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            changes = list(pool.map(lambda _: self.cli(*add)["changed"], range(4)))
        self.assertEqual(changes.count(True), 1)
        self.cli("react", "review", "1", "👍", "--as", "bot")
        self.assertEqual(self.cli("fetch", "review")[0]["reactions"], {"👍": ["alice", "bot"]})
        self.assertTrue(self.cli(*add, "--remove")["changed"])
        self.assertFalse(self.cli(*add, "--remove")["changed"])
        self.assertEqual(self.cli("fetch", "review")[0]["reactions"], {"👍": ["bot"]})
        self.assertEqual(self.cli("fetch", "review", "--as", "bot", "--unread"), [])
        wait = ("wait", "review", "--as", "bot", "--reactions")
        events = self.cli(*wait, "--timeout", "0")
        self.assertEqual([(e["action"], e["sender"], e["message_id"]) for e in events],
                         [("add", "alice", 1), ("remove", "alice", 1)])
        self.assertEqual(self.cli(*wait, "--timeout", "0"), [])
        with concurrent.futures.ThreadPoolExecutor() as pool:
            waiting = pool.submit(self.cli, *wait, "--timeout", "3")
            self.cli(*add)
            self.assertEqual([e["action"] for e in waiting.result()], ["add"])
        for room, emoji in [("another", "👍"), ("review", "👍👍")]:
            result = subprocess.run([str(ROOM), "react", room, "1", emoji, "--as", "bot"],
                                    capture_output=True)
            self.assertNotEqual(result.returncode, 0)

    def test_terminal_commands_and_emoji_editing(self):
        screen = Mock()
        screen.getmaxyx.return_value = (24, 80)
        emoji = "👩🏽‍💻"
        keys = [*"/react 1 ", *emoji, "\n", *"/unreact 1 ", *emoji, "\n",
                "X", *emoji, "!", curses.KEY_LEFT, curses.KEY_BACKSPACE, "\n", KeyboardInterrupt()]
        screen.get_wch.side_effect = keys
        db = CLI["connect"]()
        self.addCleanup(db.close)
        self.addCleanup(patch.stopall)
        patch.object(curses, "ACS_HLINE", ord("-"), create=True).start()
        with patch.object(curses, "has_colors", return_value=False), self.assertRaises(KeyboardInterrupt):
            CLI["chat"](screen, db, SimpleNamespace(room="review", actor="bot"))
        events = self.cli("fetch", "review", "--reactions")
        self.assertEqual([(e["action"], e["emoji"]) for e in events], [("add", emoji), ("remove", emoji)])
        self.assertEqual(self.cli("fetch", "review")[-1]["body"], "X!")
        self.assertTrue(any(call.args[0] == "  " + emoji + "  bot" for call in screen.addstr.call_args_list))
        for group in (emoji, "🇭🇰", "❤️", "1️⃣"):
            self.assertEqual(list(CLI["chunks"]("ab" + group, 3)), ["ab", group])
