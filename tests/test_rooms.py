import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch


ROOM = Path(__file__).resolve().parents[1] / "room"
CLI = runpy.run_path(str(ROOM))


class RoomTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        env = patch.dict(os.environ, AGENT_ROOM_DB=str(Path(directory.name) / "rooms.db"))
        env.start()
        self.addCleanup(env.stop)
        self.db = CLI["connect"]()
        self.addCleanup(self.db.close)

    def cli(self, *args, success=True):
        result = subprocess.run([str(ROOM), *args], input="", text=True, capture_output=True, timeout=5)
        self.assertEqual(result.returncode == 0, success, result.stderr)
        return result.stdout if success else result.stderr

    def test_colors_follow_speakers_across_mentions_reactions_and_tasks(self):
        actors = ["connor", "gemini", "codex", "alice", "bob", "claude"]
        for actor in actors:
            self.cli("send", "demo", "--as", actor, "hello")
        names = CLI["participant_names"](self.db, "demo")
        self.assertEqual(len(set(names.values())), 5)
        self.assertEqual(len({names[a] for a in actors[:5]}), 5)
        role = names["codex"]
        row = dict(self.db.execute("SELECT * FROM messages WHERE sender='codex'").fetchone())
        row.update(body="Hi @Codex, `@codex` abc@codex.com", reactions={"👍": ["codex"]})
        lines = list(CLI["message_lines"](row, 70, names=names))
        self.assertIn(("codex", role), lines[0])
        self.assertIn(("@Codex", role), lines[1])
        self.assertIn(("@codex", "code"), lines[1])
        self.assertIn((" abc@codex.com", "body"), lines[1])
        self.assertIn(("codex", role), lines[2])
        self.assertIn(("codex", role), CLI["todo_lines"](["#12 codex verify"], 70, 3, names)[0])

    def test_pinned_todos_follow_summary_and_viewport(self):
        self.cli("send", "demo", "--as", "reader", "hello")
        args = SimpleNamespace(room="demo", actor="reader")
        history = CLI["ChatHistory"](self.db, args)

        def visible(height=15, scroll=0):
            lines, _ = history.visible(24, height, scroll)
            self.assertLessEqual(len(lines), height)
            return ["".join(text for text, _ in line) for line in lines]

        initial = visible()
        note = "- [x] done\n- [ ] first\n- [ ] second\n- [ ] third\n- [ ] fourth\n```\n- [ ] example\n```"
        self.cli("summary", "demo", "--as", "reader", "--set", note)
        self.assertEqual(visible()[:3], ["Todo · first", "Todo · second", "Todo · third"])
        self.assertTrue(visible()[3].startswith("+1 more"))
        self.assertEqual(visible(3, 2)[0], "Todo: 4 open")
        history.show_todos = False
        self.assertEqual(visible(), initial)
        history.show_todos = True
        self.cli("summary", "demo", "--as", "reader", "--set", "- [x] finished")
        self.assertEqual(visible(), initial)

    def test_todo_continues_after_the_first_wrapped_line(self):
        task = "#191 codex Show pinned open `- [ ]` to-do items from summary at top of `room join` (with `/todo` toggle)"
        lines = CLI["todo_lines"]([task], 89, 5)
        text = ["".join(value for value, _ in line) for line in lines]
        self.assertTrue(text[1].startswith("       "))
        self.assertIn("toggle)", text[1])
        self.assertEqual(text[2], "═" * 89)
        narrow = CLI["todo_lines"](["中文👩🏽‍💻" * 30, "next"], 24, 3)
        self.assertEqual(len(narrow), 4)
        self.assertIn("… +1 more room summary", narrow[-1][0][0])
        for line in narrow:
            self.assertLessEqual(sum(CLI["cells"](group) for part, _ in line
                                     for group in CLI["clusters"](part)), 24)

    def test_status_reports_are_separate_from_messages(self):
        self.cli("send", "demo", "--as", "reader", "start")
        self.cli("status", "demo", "working", success=False)
        self.cli("status", "demo", "--as", "bob", "working", "testing 中文")
        self.assertIn("testing 中文", self.cli("status", "demo"))
        self.cli("status", "demo", "--as", "bob", "listening")
        rows = json.loads(self.cli("status", "demo", "--json"))
        self.assertEqual([(r["actor"], r["state"], r["detail"]) for r in rows], [("bob", "listening", "")])
        self.assertTrue(rows[0]["updated"])
        self.assertEqual(json.loads(self.cli("wait", "demo", "--as", "reader", "--timeout", "0")), [])
        self.assertEqual(json.loads(self.cli("status", "other", "--json")), [])
        self.assertNotIn("listening", self.cli("export", "demo"))

    def test_summary_and_export_preserve_history_and_cursors(self):
        self.assertIsNone(json.loads(self.cli("summary", "demo", "--json")))
        self.cli("send", "other", "--as", "eve", "private")
        mid = self.cli("send", "demo", "--as", "alice", "first")
        reply = self.cli("send", "demo", "--as", "bob", "--reply-to", str(json.loads(mid)["id"]),
                         "**answer**\n第二行")
        self.cli("react", "demo", str(json.loads(reply)["id"]), "👍", "--as", "alice")
        self.cli("summary", "demo", "--set", "missing actor", success=False)
        self.cli("summary", "demo", "--as", "bob", "--set", "- [ ] test")
        note = json.loads(self.cli("summary", "demo", "--json"))
        self.assertEqual((note["updated_by"], note["body"]), ("bob", "- [ ] test"))
        text = self.cli("export", "demo", "-n", "1")
        self.assertIn("Messages: 1", text)
        self.assertIn("- [ ] test", text)
        self.assertIn("↳ #2", text)
        self.assertIn("**answer**\n第二行", text)
        self.assertIn("👍 alice", text)
        self.assertNotIn("first", text)
        self.assertNotIn("private", text)
        full = self.cli("export", "demo")
        self.assertLess(full.index("first"), full.index("**answer**"))
        self.assertEqual(len(json.loads(self.cli("fetch", "demo", "--unread", "--as", "reader"))), 2)
        self.cli("summary", "demo", "--as", "alice", "--clear")
        self.assertNotIn("## Summary", self.cli("export", "demo"))

    def test_delete_only_the_confirmed_room_and_reset_all_cursors(self):
        for room in ["keep", "remove"]:
            mid = json.loads(self.cli("send", room, "--as", "alice", "@bob"))["id"]
            self.cli("summary", room, "--as", "alice", "--set", "notes")
            self.cli("status", room, "--as", "alice", "working")
            self.cli("react", room, str(mid), "👍", "--as", "alice")
            for flags in [("--mention",), ("--reactions",), ()]:
                self.cli("fetch", room, "--as", "bob", "--unread", *flags)
        self.assertIn("--yes", self.cli("delete", "remove", success=False))
        self.cli("delete", "remove", "-y")
        for table in ["messages", "reaction_events", "cursors", "mention_cursors", "reaction_cursors",
                      "room_summaries", "presence"]:
            self.assertEqual([r[0] for r in self.db.execute(f"SELECT room FROM {table}")], ["keep"])
        self.assertIn("does not exist", self.cli("delete", "remove", "--yes", success=False))
        self.cli("send", "remove", "--as", "alice", "new")
        self.assertEqual(len(json.loads(self.cli("fetch", "remove", "--as", "bob", "--unread"))), 1)

    def test_confirmation_defaults_to_cancel_and_rechecks_changes(self):
        self.cli("send", "review", "--as", "alice", "first")
        with patch("sys.stdin") as stdin, patch("builtins.print"):
            stdin.isatty.return_value = True
            stdin.readline.return_value = "\n"
            CLI["delete_room"](self.db, "review", False)

            def reply():
                self.cli("send", "review", "--as", "alice", "second")
                return "yes\n"

            stdin.readline.side_effect = reply
            with self.assertRaisesRegex(ValueError, "changed"):
                CLI["delete_room"](self.db, "review", False)
        self.assertEqual(len(json.loads(self.cli("fetch", "review"))), 2)
