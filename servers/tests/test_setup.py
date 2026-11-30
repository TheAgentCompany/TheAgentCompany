import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SETUP_SCRIPT = Path(__file__).resolve().parents[1] / "setup.sh"
DOCKER_STUB = """#!/bin/sh
printf '%s\\n' "$*" >> "$DOCKER_LOG"
case "$1" in
    pull) [ "$2" != "$FAIL_IMAGE" ] || exit 42 ;;
    container) [ "$EXISTING_CONTAINER" = yes ] || exit 1 ;;
    stop|rm)
        [ "$EXISTING_CONTAINER" = yes ] || exit 1
        [ "$1" != "$FAIL_COMMAND" ] || exit 43 ;;
    run) [ "$FAIL_COMMAND" != run ] || exit 44 ;;
esac
"""


class SetupTests(unittest.TestCase):
    def run_setup(self, *, existing=False, fail_image="", fail_command=""):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            log = path / "docker.log"
            for name, script in {
                "docker": DOCKER_STUB,
                "curl": '#!/bin/sh\nprintf 200\n',
                "sleep": '#!/bin/sh\nexit 0\n',
            }.items():
                executable = path / name
                executable.write_text(script)
                executable.chmod(0o755)
            result = subprocess.run(
                ["sh", str(SETUP_SCRIPT)],
                env={
                    **os.environ,
                    "PATH": f"{path}{os.pathsep}{os.environ['PATH']}",
                    "DOCKER_LOG": str(log),
                    "EXISTING_CONTAINER": "yes" if existing else "no",
                    "FAIL_IMAGE": fail_image,
                    "FAIL_COMMAND": fail_command,
                },
                capture_output=True,
                text=True,
                timeout=10,
            )
            return result, log.read_text().splitlines()

    def test_pull_failure_stops_before_replacing_existing_container(self):
        result, calls = self.run_setup(
            existing=True,
            fail_image="ghcr.io/theagentcompany/servers-owncloud:1.0.0",
        )
        self.assertEqual(result.returncode, 42)
        self.assertFalse(any(c.startswith(("stop ", "rm ", "run ")) for c in calls))
        self.assertNotIn("Starting health checks", result.stdout)

    def test_run_failure_stops_before_health_checks(self):
        result, _ = self.run_setup(fail_command="run")
        self.assertEqual(result.returncode, 44)
        self.assertNotIn("Waiting for service launching", result.stdout)

    def test_cleanup_failure_stops_before_run(self):
        for command in ("stop", "rm"):
            with self.subTest(command=command):
                result, calls = self.run_setup(existing=True, fail_command=command)
                self.assertEqual(result.returncode, 43)
                self.assertFalse(any(c.startswith("run ") for c in calls))

    def test_fresh_install_skips_cleanup(self):
        result, calls = self.run_setup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("stop api-server", calls)
        self.assertNotIn("rm api-server", calls)
        self.assertIn("Setup Finished!", result.stdout)

    def test_reinstall_replaces_existing_container(self):
        result, calls = self.run_setup(existing=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        run_index = next(i for i, c in enumerate(calls) if c.startswith("run "))
        self.assertLess(calls.index("stop api-server"), calls.index("rm api-server"))
        self.assertLess(calls.index("rm api-server"), run_index)
        self.assertIn("Setup Finished!", result.stdout)


if __name__ == "__main__":
    unittest.main()
