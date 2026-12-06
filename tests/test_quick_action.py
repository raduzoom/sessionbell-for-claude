"""tools/quick_action.py, dry runs only: ~/Library/Services is untouched, and `open` and `sleep` are fakes, so no
test ever opens the Claude app."""
from __future__ import annotations

import os
import plistlib
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(HERE, "tools", "quick_action.py")
NAME = "Open in Claude Code"


class QuickActionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="quick-action-test-")
        self.addCleanup(shutil.rmtree, self.tmp)
        out = os.path.join(self.tmp, "out")
        result = subprocess.run([sys.executable, "-I", TOOL, "--dry-run", out],
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.contents = os.path.join(out, NAME + ".workflow", "Contents")
        with open(os.path.join(self.contents, "Info.plist"), "rb") as f:
            self.info = plistlib.load(f)
        with open(os.path.join(self.contents, "document.wflow"), "rb") as f:
            self.doc = plistlib.load(f)

    def test_plists_pass_plutil(self):
        for name in ("Info.plist", "document.wflow"):
            r = subprocess.run(["/usr/bin/plutil", "-lint", os.path.join(self.contents, name)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_finder_service_for_files_and_folders(self):
        service = self.info["NSServices"][0]
        self.assertEqual(service["NSMenuItem"]["default"], NAME)
        self.assertEqual(service["NSRequiredContext"]["NSApplicationIdentifier"], "com.apple.finder")
        self.assertEqual(service["NSSendFileTypes"], ["public.item"])
        meta = self.doc["workflowMetaData"]
        self.assertEqual(meta["workflowTypeIdentifier"], "com.apple.Automator.servicesMenu")
        self.assertEqual(meta["serviceInputTypeIdentifier"], "com.apple.Automator.fileSystemObject")

    def run_script(self, *items):
        """Run the workflow's shell script on items, with fake open/sleep; returns the folders it opened."""
        params = self.doc["actions"][0]["action"]["ActionParameters"]
        self.assertEqual(params["inputMethod"], 1)  # items arrive as arguments
        fakes = os.path.join(self.tmp, "bin")
        os.makedirs(fakes, exist_ok=True)
        log = os.path.join(self.tmp, "opened.log")
        for name, body in (("open", 'printf "%s\\n" "$1" >> "$LOG"'), ("sleep", ":")):
            path = os.path.join(fakes, name)
            with open(path, "w") as f:
                f.write("#!/bin/sh\n" + body + "\n")
            os.chmod(path, stat.S_IRWXU)
        env = {"PATH": fakes + ":/usr/bin:/bin", "LOG": log, "HOME": self.tmp}
        r = subprocess.run([params["shell"], "-c", params["COMMAND_STRING"], "zsh"] + list(items),
                           env=env, capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        if not os.path.exists(log):
            return []
        with open(log, encoding="utf-8") as f:
            links = f.read().splitlines()
        prefix = "claude://code/new?folder="
        for link in links:
            self.assertTrue(link.startswith(prefix), link)
            self.assertNotIn("/", link[len(prefix):])  # fully encoded, like encodeURIComponent
        return [unquote(link[len(prefix):]) for link in links]

    def test_folder_with_odd_name_is_encoded(self):
        folder = os.path.join(self.tmp, "My Project & Co #1 ăîș")
        os.makedirs(folder)
        self.assertEqual(self.run_script(folder), [folder])

    def test_file_opens_its_folder_once(self):
        folder = os.path.join(self.tmp, "proj")
        os.makedirs(folder)
        for name in ("a.txt", "b.txt"):
            open(os.path.join(folder, name), "w").close()
        self.assertEqual(self.run_script(os.path.join(folder, "a.txt"), os.path.join(folder, "b.txt"), folder),
                         [folder])

    def test_at_most_five_sessions(self):
        folders = []
        for i in range(7):
            folders.append(os.path.join(self.tmp, "f%d" % i))
            os.makedirs(folders[-1])
        self.assertEqual(self.run_script(*folders), folders[:5])


if __name__ == "__main__":
    unittest.main()
