import curses
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch


ROOM = Path(__file__).resolve().parents[1] / "room"
CLI = runpy.run_path(str(ROOM))


class ChatInputWrapTests(unittest.TestCase):
    def test_reply_command_requires_a_complete_command_name(self):
        self.assertEqual(CLI["parse_chat_input"]("/replying later"), ("/replying later", None))
        self.assertEqual(CLI["parse_chat_input"]("/r #42 hello"), ("hello", 42))

    def test_paste_alt_enter_and_multiline_commands(self):
        screen = Mock()
        screen.getmaxyx.return_value = (16, 32)
        screen.get_wch.side_effect = [
            *"\x1b[200~第一行\r\n/exit\r第三行\x1b[201~", "\n",
            *"one\x1b\rtwo\n",
            *"/ml\nfirst\nsecond\n/send\n",
            *"/ml\nignore\n/cancel\n",
            *"/exit\n",
        ]
        send = Mock()
        db = Mock()
        db.execute.return_value.fetchall.return_value = []
        db.execute.return_value.fetchone.return_value = None
        args = SimpleNamespace(room="review", actor="reader")
        with patch.dict(CLI["chat"].__globals__, send=send), patch.object(
            curses, "has_colors", return_value=False
        ), patch.object(curses, "ACS_HLINE", ord("-"), create=True):
            CLI["chat"](screen, db, args)
        self.assertEqual([call.args[2] for call in send.call_args_list],
                         ["第一行\n/exit\n第三行", "one\ntwo", "first\nsecond"])

    def test_explicit_newlines_and_soft_wrapping(self):
        text = "中文\n\n12345"
        lines, row, col = CLI["layout_draft"](text, len(text), 4)
        self.assertEqual(lines, ["中文", "", "1234", "5"])
        self.assertEqual((row, col), (3, 1))
        self.assertEqual(CLI["layout_draft"](text, 3, 4)[1:], (1, 0))

    def test_bracketed_paste_disabled_after_interrupt(self):
        with patch.dict(CLI["terminal_chat"].__globals__, chat=Mock(side_effect=KeyboardInterrupt)), \
                patch.object(curses, "nonl"), patch.object(curses, "nl"), \
                patch("builtins.print") as output, self.assertRaises(KeyboardInterrupt):
            CLI["terminal_chat"](Mock(), Mock(), Mock())
        self.assertEqual([call.args[0] for call in output.call_args_list],
                         ["\x1b[?2004h", "\x1b[?2004l"])

    def test_queued_scroll_prefers_latest_direction_and_preserves_input(self):
        screen = Mock()
        screen.get_wch.side_effect = [curses.KEY_UP, curses.KEY_DOWN, curses.KEY_DOWN, "中"]
        self.assertEqual(CLI["scroll_burst"](screen, curses.KEY_UP), (curses.KEY_DOWN, 2, "中"))
        screen.get_wch.side_effect = [curses.KEY_UP, curses.error()]
        self.assertEqual(CLI["scroll_burst"](screen, curses.KEY_UP), (curses.KEY_UP, 2, None))
        screen.timeout.assert_called_with(200)

    def test_history_refreshes_after_external_writes_and_resize(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, AGENT_ROOM_DB=str(Path(directory) / "room.db")
        ):
            reader = CLI["connect"]()
            writer = CLI["connect"]()
            self.addCleanup(reader.close)
            self.addCleanup(writer.close)
            actor = SimpleNamespace(room="review", actor="alice")
            history = CLI["ChatHistory"](reader, actor)

            def visible(width):
                lines, _ = history.visible(width, 30, 0)
                return ["".join(text for text, _ in line) for line in lines]

            self.assertEqual(visible(50), [])
            mid = CLI["send"](writer, actor, "**中文**" * 8)
            wide = visible(50)
            self.assertIn("  " + "中文" * 8, wide)
            self.assertGreater(len(visible(18)), len(wide))
            CLI["react"](writer, actor, mid, "👍", False)
            self.assertIn("  👍  alice", visible(50))
            CLI["react"](writer, actor, mid, "👍", True)
            self.assertEqual(visible(50), wide)

    def test_typing_and_scrolling_reuse_visible_markdown(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            os.environ, AGENT_ROOM_DB=str(Path(directory) / "room.db")
        ):
            db = CLI["connect"]()
            self.addCleanup(db.close)
            with db:
                db.executemany("INSERT INTO messages(room,sender,body) VALUES ('review','alice',?)",
                               [(f"**{i}**\n" + "中文正文\n" * 20,) for i in range(200)])
            screen = Mock()
            screen.getmaxyx.return_value = (16, 60)
            screen.get_wch.side_effect = ["a", curses.KEY_UP, curses.error(), curses.KEY_DOWN, curses.error(), curses.error(),
                                          "中", KeyboardInterrupt()]
            render = Mock(wraps=CLI["render_markdown"])
            with patch.dict(CLI["chat"].__globals__, render_markdown=render), patch.object(
                curses, "has_colors", return_value=False
            ), patch.object(curses, "ACS_HLINE", ord("-"), create=True), self.assertRaises(KeyboardInterrupt):
                CLI["chat"](screen, db, SimpleNamespace(room="review", actor="reader"))
            self.assertEqual(render.call_count, 1)
            self.assertEqual(screen.refresh.call_count, 5)
            # Typing alone leaves the divider intact. Each scroll changes the adjacent row.
            self.assertEqual(screen.redrawln.call_count, 3)
            screen.redrawln.assert_called_with(13, 1)

    def test_history_stays_put_until_return_to_latest(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        with patch.dict(os.environ, AGENT_ROOM_DB=str(Path(directory.name) / "room.db")):
            db = CLI["connect"]()
        self.addCleanup(db.close)
        reader = SimpleNamespace(room="review", actor="reader")
        writer = SimpleNamespace(room="review", actor="writer")
        for i in range(10):
            CLI["send"](db, writer, f"old-{i}")

        screen = Mock()
        screen.getmaxyx.return_value = (12, 18)
        frames = []
        def keys():
            for key in ["中"] * 8 + [curses.KEY_UP, curses.KEY_RESIZE, "\x1b",
                                     curses.KEY_UP, curses.KEY_DOWN, curses.KEY_UP, "\n"]:
                screen.addstr.reset_mock()
                yield key
                draws = [call.args for call in screen.addstr.call_args_list]
                frames.append(([args[0] for args in draws if len(args) == 2], draws[-1][2]))
                if len(frames) == 9:
                    CLI["send"](db, writer, "new-1")
                    CLI["send"](db, writer, "new-2")
            raise KeyboardInterrupt

        events = keys()

        def read_key():
            if screen.timeout.call_args.args != (200,):
                raise curses.error()
            return next(events)

        screen.get_wch.side_effect = read_key
        with patch.object(curses, "has_colors", return_value=False), patch.object(
            curses, "ACS_HLINE", ord("-"), create=True
        ), self.assertRaises(KeyboardInterrupt):
            CLI["chat"](screen, db, reader)
        self.assertEqual(frames[8][0], frames[9][0])
        self.assertIn("2 new", frames[9][1])
        self.assertIn("Esc", frames[9][1])
        for frame in [frames[10], frames[12], frames[14]]:
            self.assertIn("/exit", frame[1])
        self.assertIn("  new-2", frames[10][0])
        self.assertEqual(db.execute("SELECT body FROM messages ORDER BY id DESC LIMIT 1").fetchone()[0],
                         "中" * 8)

    def test_layout_draft_wraps_cjk_and_tracks_cursor(self):
        # width 10 -> 5 CJK chars per line
        text = "这是一段需要自动换行的中文输"
        lines, row, col = CLI["layout_draft"](text, len(text), 10)
        self.assertEqual(lines, ["这是一段需", "要自动换行", "的中文输"])
        self.assertEqual((row, col), (2, 8))

        # Exact full line wraps cursor cleanly onto the next line at col 0.
        exact = "一二三四五"
        lines2, row2, col2 = CLI["layout_draft"](exact, len(exact), 10)
        self.assertEqual(lines2, ["一二三四五", ""])
        self.assertEqual((row2, col2), (1, 0))

        # Cursor in the middle of wrapped text tracks the right row and cell column.
        lines3, row3, col3 = CLI["layout_draft"](text, 7, 10)
        self.assertEqual((row3, col3), (1, 4))

        # Wide ZWJ emoji wraps cleanly without splitting when 1 cell remains.
        emoji = "👩🏽‍💻"
        emoji_text = "abcd" + emoji + "!"
        lines4, row4, col4 = CLI["layout_draft"](emoji_text, 4, 5)
        self.assertEqual(lines4, ["abcd", emoji + "!"])
        self.assertEqual((row4, col4), (1, 0))
        _, row5, col5 = CLI["layout_draft"](emoji_text, 4 + len(emoji), 5)
        self.assertEqual((row5, col5), (1, 2))

    def test_chat_renders_multiline_wrapped_input_box(self):
        screen = Mock()
        screen.getmaxyx.return_value = (16, 20)
        long_text = "一二三四五六七八九十甲乙"
        screen.get_wch.side_effect = [*long_text, KeyboardInterrupt()]
        db = Mock()
        msg_result = Mock()
        msg_result.fetchall.return_value = []
        msg_result.fetchone.return_value = None
        db.execute.return_value = msg_result
        with patch.object(CLI["curses"], "has_colors", return_value=False), patch.object(
            CLI["curses"], "ACS_HLINE", ord("-"), create=True
        ), self.assertRaises(KeyboardInterrupt):
            CLI["chat"](screen, db, SimpleNamespace(room="personal_workspace", actor="connor"))

        # On the final draw, input should occupy 2 wrapped rows above the hint bar (row 15).
        input_draws = [
            (call.args[0], call.args[2])
            for call in screen.addstr.call_args_list
            if len(call.args) >= 3 and isinstance(call.args[2], str) and (
                call.args[2].startswith("› ") or call.args[2].startswith("  ")
            )
        ]
        self.assertTrue(any(y == 13 and text.startswith("› 一二三四五六七八") for y, text in input_draws))
        self.assertTrue(any(y == 14 and text.startswith("  九十甲乙") for y, text in input_draws))
        self.assertEqual(screen.move.call_args_list[-1].args, (14, 10))
        hint_draws = [
            call.args[2]
            for call in screen.addstr.call_args_list
            if len(call.args) >= 3 and call.args[0] == 15 and isinstance(call.args[2], str)
        ]
        self.assertTrue(any("/exit quit" in text for text in hint_draws))

        # Verify /exit quit stays visible at minimum usable terminal width (18).
        narrow = Mock()
        narrow.getmaxyx.return_value = (8, 18)
        narrow.get_wch.side_effect = [KeyboardInterrupt()]
        with patch.object(CLI["curses"], "has_colors", return_value=False), patch.object(
            CLI["curses"], "ACS_HLINE", ord("-"), create=True
        ), self.assertRaises(KeyboardInterrupt):
            CLI["chat"](narrow, db, SimpleNamespace(room="personal_workspace", actor="connor"))
        narrow_hints = [
            call.args[2]
            for call in narrow.addstr.call_args_list
            if len(call.args) >= 3 and call.args[0] == 7 and isinstance(call.args[2], str)
        ]
        self.assertTrue(any("/exit quit" in text for text in narrow_hints))
