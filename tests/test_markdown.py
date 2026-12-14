import curses
import io
import os
from pathlib import Path
import runpy
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch


ROOM = Path(__file__).resolve().parents[1] / "room"
CLI = runpy.run_path(str(ROOM))


def line_text(line):
    return "".join(part for part, _ in line)


def line_cells(line):
    return sum(CLI["cells"](ch) for part, _ in line for ch in CLI["clusters"](part))


class MarkdownRenderTests(unittest.TestCase):
    def render(self, body, width=40):
        return list(CLI["render_markdown"](body, width))

    def test_inline_styles_and_identifier_underscores(self):
        lines = self.render(
            "Hello **bold** *italic* ***both*** ~~gone~~ `code` [docs](https://a.test) personal_workspace",
            width=120,
        )
        self.assertEqual(len(lines), 1)
        self.assertEqual(
            lines[0],
            [
                ("  Hello ", "body"),
                ("bold", "bold"),
                (" ", "body"),
                ("italic", "italic"),
                (" ", "body"),
                ("both", "bold_italic"),
                (" ", "body"),
                ("gone", "strike"),
                (" ", "body"),
                ("code", "code"),
                (" ", "body"),
                ("docs", "link"),
                (" (https://a.test)", "meta"),
                (" personal_workspace", "body"),
            ],
        )

    def test_cjk_wrapping_and_style_continuation_in_narrow_terminal(self):
        lines = self.render("**这是一段非常长的中文加粗测试内容用于验证折行延续**", width=16)
        self.assertGreaterEqual(len(lines), 3)
        for line in lines:
            self.assertLessEqual(line_cells(line), 16)
            # First segment is the 2-space body margin; remaining content stays bold.
            content = [(t, r) for t, r in line if t.strip()]
            self.assertTrue(content)
            self.assertTrue(all(role == "bold" for _, role in content))
        joined = "".join(t for line in lines for t, r in line if r == "bold")
        self.assertEqual(joined, "这是一段非常长的中文加粗测试内容用于验证折行延续")

    def test_leading_space_does_not_push_a_wide_character_past_the_edge(self):
        for char in ("中", "👩🏽‍💻", "Ｚ"):
            lines = self.render(" abcde" + char, width=8)
            self.assertEqual([line_text(line) for line in lines], ["   abcde", "  " + char])
            self.assertTrue(all(line_cells(line) <= 8 for line in lines))

    def test_wrap_at_exact_boundary_space_does_not_glue_words(self):
        self.assertEqual(list(CLI["chunks"]("Hello there world", 11)), ["Hello there", "world"])
        lines = self.render("Hello there world", width=13)
        self.assertEqual([line_text(l) for l in lines], ["  Hello there", "  world"])

        list_lines = self.render("- abc de fgh", width=10)
        self.assertEqual([line_text(l) for l in list_lines], ["  • abc de", "    fgh"])

    def test_fenced_code_preserves_indentation_and_raw_markdown(self):
        body = "```python\ndef demo():\n    x = '**not_bold**'\n\treturn x\n```"
        lines = self.render(body, width=60)
        self.assertEqual(line_text(lines[0]), "  [python]")
        self.assertEqual(lines[0][-1][1], "meta")
        code_lines = lines[1:]
        self.assertEqual(
            [line_text(l) for l in code_lines],
            [
                "    def demo():",
                "        x = '**not_bold**'",
                "        return x",
            ],
        )
        for line in code_lines:
            code_parts = [r for t, r in line[1:]]
            self.assertEqual(code_parts, ["code"])

    def test_headings_lists_quotes_and_rules_with_hanging_indent(self):
        body = (
            "### 标题\n"
            "- 第一条很长很长的中文列表内容用于测试悬挂缩进\n"
            "1. 有序条目 **重点**\n"
            "> 引用内容 `code`\n"
            "---"
        )
        lines = self.render(body, width=22)
        for line in lines:
            self.assertLessEqual(line_cells(line), 22)
        self.assertEqual(lines[0], [("  ", "body"), ("标题", "heading")])
        # Unordered list first line has bullet; wrapped continuation has hanging indent.
        self.assertTrue(line_text(lines[1]).startswith("  • "))
        self.assertTrue(line_text(lines[2]).startswith("    "))
        # Quote line has vertical bar.
        quote_lines = [l for l in lines if "│ " in line_text(l)]
        self.assertEqual(len(quote_lines), 1)
        self.assertIn(("code", "code"), quote_lines[0])
        # Horizontal rule fills content width.
        self.assertEqual(lines[-1], [("  ", "body"), ("─" * 20, "rule")])

    def test_ansi_and_no_color_output_in_print_history(self):
        row = {
            "id": 2,
            "sender": "gemini",
            "reply_to": None,
            "created": "2026-12-14 03:00:00",
            "body": "### Title\n**Bold** and `code`",
        }
        buf = io.StringIO()
        with patch("sys.stdout", buf), patch.object(buf, "isatty", return_value=True), patch.dict(
            os.environ, {"TERM": "xterm-256color"}, clear=False
        ):
            os.environ.pop("NO_COLOR", None)
            CLI["print_history"]([row])
        colored = buf.getvalue()
        self.assertIn("\033[1;35mTitle\033[0m", colored)
        self.assertIn("\033[1mBold\033[0m", colored)
        self.assertIn("\033[32mcode\033[0m", colored)

        buf_plain = io.StringIO()
        with patch("sys.stdout", buf_plain), patch.object(buf_plain, "isatty", return_value=True), patch.dict(
            os.environ, {"NO_COLOR": "1"}, clear=False
        ):
            CLI["print_history"]([row])
        plain = buf_plain.getvalue()
        self.assertNotIn("\033[", plain)
        self.assertIn("Title", plain)
        self.assertIn("Bold and code", plain)

    def test_curses_chat_renders_markdown_without_errors(self):
        screen = Mock()
        screen.getmaxyx.return_value = (24, 30)
        screen.get_wch.side_effect = [KeyboardInterrupt()]
        db = Mock()
        msg_result = Mock()
        msg_result.fetchall.return_value = [
            {
                "id": 1,
                "room": "personal_workspace",
                "sender": "gemini",
                "reply_to": None,
                "created": "2026-12-14 03:00:00",
                "body": "### 标题\n**很长的中文加粗文本测试**\n```py\n    x = 1\n```",
            }
        ]
        reports = Mock()
        reports.fetchall.return_value = []
        reports.fetchone.return_value = None
        db.execute.side_effect = [msg_result, [], reports, reports, reports]
        with patch.object(curses, "has_colors", return_value=False), self.assertRaises(KeyboardInterrupt):
            CLI["chat"](screen, db, SimpleNamespace(room="personal_workspace", actor="connor"))
        rendered_texts = [
            call.args[0]
            for call in screen.addstr.call_args_list
            if call.args and isinstance(call.args[0], str)
        ]
        self.assertTrue(any("标题" in t for t in rendered_texts))
        self.assertTrue(any("x = 1" in t for t in rendered_texts))

    def test_message_separator_between_messages_in_read_and_join(self):
        rows = [
            {
                "id": 1,
                "room": "personal_workspace",
                "sender": "alice",
                "reply_to": None,
                "created": "2026-12-14 03:00:00",
                "body": "first",
            },
            {
                "id": 2,
                "room": "personal_workspace",
                "sender": "bob",
                "reply_to": None,
                "created": "2026-12-14 03:01:00",
                "body": "second",
            },
        ]
        buf = io.StringIO()
        with patch("sys.stdout", buf), patch("shutil.get_terminal_size", return_value=os.terminal_size((21, 24))):
            CLI["print_history"](rows)
        output_lines = buf.getvalue().splitlines()
        self.assertIn("╌" * 20, output_lines)
        self.assertEqual(output_lines.count("╌" * 20), 1)

        screen = Mock()
        screen.getmaxyx.return_value = (24, 21)
        screen.get_wch.side_effect = [KeyboardInterrupt()]
        db = Mock()
        msg_result = Mock()
        msg_result.fetchall.return_value = list(reversed(rows))
        reports = Mock()
        reports.fetchall.return_value = []
        reports.fetchone.return_value = None
        db.execute.side_effect = [msg_result, [], reports, reports, reports]
        with patch.object(curses, "has_colors", return_value=False), self.assertRaises(KeyboardInterrupt):
            CLI["chat"](screen, db, SimpleNamespace(room="personal_workspace", actor="connor"))
        rendered_texts = [
            call.args[0]
            for call in screen.addstr.call_args_list
            if call.args and isinstance(call.args[0], str)
        ]
        self.assertIn("╌" * 20, rendered_texts)
