"""Regression checks for authentication opt-out in the generation hook."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from cookiecutter.main import cookiecutter
from cookiecutter.hooks import create_env_with_context


ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / "hooks" / "post_gen_project.py"

# Exercise the rendered hook against a real generated tree, without installing
# packages, creating a database, or configuring Git for the generated project.
RUN_HOOK = """
import runpy
import sys
from unittest.mock import patch

sys.path.insert(0, ".")
import bootstrap

with patch.object(bootstrap, "activate_frontend"), \
     patch.object(bootstrap.Command, "__call__", return_value=False):
    hook = runpy.run_path(sys.argv[1])
    hook["main"]([])
"""


class PostGenerationAuthenticationTests(unittest.TestCase):
    def generate_and_run(self, authentication):
        with tempfile.TemporaryDirectory() as tmp:
            temp = Path(tmp)
            config = temp / "cookiecutter.json"
            config.write_text(json.dumps({
                "cookiecutters_dir": str(temp / "templates"),
                "replay_dir": str(temp / "replay"),
            }))
            project = Path(cookiecutter(
                str(ROOT),
                no_input=True,
                accept_hooks=False,
                output_dir=str(temp),
                config_file=str(config),
                extra_context={"basic_authentication": authentication},
            ))
            replay = temp / "replay" / (ROOT.name + ".json")
            context = json.loads(replay.read_text())
            rendered = temp / "post_gen_project.py"
            rendered.write_text(
                create_env_with_context(context).from_string(
                    HOOK.read_text(encoding="utf-8")
                ).render(**context),
                encoding="utf-8",
            )
            user_app = project / "backend" / "user"
            fixtures = project / "backend" / "conftest.py"
            self.assertTrue(user_app.is_dir())
            self.assertTrue(fixtures.is_file())
            result = subprocess.run(
                [sys.executable, "-c", RUN_HOOK, str(rendered)],
                cwd=project,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue((project / "backend" / "manage.py").is_file())
            return user_app.exists(), fixtures.exists()

    def test_disabling_authentication_removes_user_app_and_fixtures(self):
        self.assertEqual(self.generate_and_run("No, thank you."), (False, False))

    def test_enabling_authentication_preserves_user_app_and_fixtures(self):
        self.assertEqual(self.generate_and_run("Yes, please!"), (True, True))


if __name__ == "__main__":
    unittest.main()
