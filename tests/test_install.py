import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


INSTALLER = Path(__file__).resolve().parents[1] / "install.py"


class InstallerTests(unittest.TestCase):
    def test_reinstall_and_uninstall_preserve_shell_settings(self):
        for shell, files in [("zsh", [".zshrc"]), ("bash", [".bashrc", ".profile"])]:
            with self.subTest(shell=shell), tempfile.TemporaryDirectory() as directory:
                base = Path(directory)
                profiles = [base / name for name in files]
                original = b"# user settings\nexport EDITOR=vi"
                for path in profiles:
                    path.write_bytes(original)
                installer = runpy.run_path(str(INSTALLER))
                config = installer["install"].__globals__
                env_file = base / ".config/agent-room/env.sh"
                with patch.dict(config, HOME_DIR=base, ENV_FILE=env_file), patch.dict(
                    os.environ, SHELL=shell, ZDOTDIR=directory
                ), patch("builtins.print"):
                    installer["install"]()
                    installer["install"]()
                    for path in profiles:
                        self.assertEqual(path.read_bytes().count(b"# Agent Room"), 1)
                    installer["uninstall"]()
                    self.assertFalse(env_file.exists())
                    for path in profiles:
                        self.assertEqual(path.read_bytes(), original)
                    for link in installer["target_links"]():
                        self.assertFalse(link.is_symlink())
