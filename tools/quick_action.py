#!/usr/bin/python3
"""Sessionbell: a Finder Quick Action, "Open in Claude Code", that starts a new Claude Code session in a folder.

    /usr/bin/python3 -I tools/quick_action.py              install into ~/Library/Services and refresh Services
    /usr/bin/python3 -I tools/quick_action.py --remove     move it to the Trash
    /usr/bin/python3 -I tools/quick_action.py --dry-run D  only write the workflow into folder D

Right-click a folder in Finder -> Quick Actions -> Open in Claude Code. A selected file opens its folder; several
selected items open one session per folder (at most MAX_FOLDERS). It opens the same link as the page's New session
picker, claude://code/new?folder=<URL-encoded path>, so the Claude app opens its Code tab on a new session there.

Python 3.9 standard library only. The workflow is written with plistlib, so no path can break the XML.
"""
import os
import plistlib
import subprocess
import sys

NAME = "Open in Claude Code"
SERVICES = os.path.expanduser("~/Library/Services")
MAX_FOLDERS = 5  # a Select All in a big folder must not open dozens of sessions

# zsh, items as arguments. The path is URL-encoded with JavaScript's encodeURIComponent (osascript is always
# there; /usr/bin/python3 may need the Command Line Tools). Links are opened a second apart: the app handles one at a time.
SCRIPT = """# Sessionbell: one new Claude Code session per selected folder (a file: its folder).
typeset -aU dirs
for f in "$@"; do
  if [ -d "$f" ]; then dirs+=("$f"); else dirs+=("${f:h}"); fi
done
n=0
for d in "${dirs[@]}"; do
  [ $n -ge %d ] && break
  [ $n -gt 0 ] && sleep 1
  u=$(V="$d" osascript -l JavaScript -e 'ObjC.import("stdlib"); function run(){return encodeURIComponent($.getenv("V"))}')
  open "claude://code/new?folder=$u"
  n=$((n+1))
done
""" % MAX_FOLDERS

FINDER = "/System/Library/CoreServices/Finder.app"
INPUT = "com.apple.Automator.fileSystemObject"  # files and folders
NOTHING = "com.apple.Automator.nothing"


def info_plist():
    return {
        "NSServices": [{
            "NSBackgroundColorName": "background",
            "NSIconName": "NSActionTemplate",
            "NSMenuItem": {"default": NAME},
            "NSMessage": "runWorkflowAsService",
            "NSRequiredContext": {"NSApplicationIdentifier": "com.apple.finder"},
            "NSSendFileTypes": ["public.item"],
        }],
    }


def _argument(n, name, default):
    return {"default value": default, "name": name, "required": "0", "type": "0", "uuid": str(n)}


def document():
    """A one-action Automator workflow (Run Shell Script), in the shape Automator 2.10 saves."""
    strings = {"Container": "List", "Types": ["com.apple.cocoa.string"]}
    action = {
        "AMAccepts": dict(strings, Optional=True),
        "AMActionVersion": "2.0.3",
        "AMApplication": ["Automator"],
        "AMParameterProperties": {k: {} for k in
                                  ("COMMAND_STRING", "CheckedForUserDefaultShell", "inputMethod", "shell", "source")},
        "AMProvides": strings,
        "ActionBundlePath": "/System/Library/Automator/Run Shell Script.action",
        "ActionName": "Run Shell Script",
        "ActionParameters": {
            "COMMAND_STRING": SCRIPT,
            "CheckedForUserDefaultShell": True,
            "inputMethod": 1,  # as arguments
            "shell": "/bin/zsh",
            "source": "",
        },
        "BundleIdentifier": "com.apple.RunShellScript",
        "CFBundleVersion": "2.0.3",
        "CanShowSelectedItemsWhenRun": False,
        "CanShowWhenRun": True,
        "Category": ["AMCategoryUtilities"],
        "Class Name": "RunShellScriptAction",
        "InputUUID": "5E5B1A2C-7C1E-4F0B-9D1A-2B3C4D5E6F70",
        "Keywords": ["Shell", "Script", "Command", "Run", "Unix"],
        "OutputUUID": "6F6C2B3D-8D2F-4A1C-8E2B-3C4D5E6F7081",
        "UUID": "7A7D3C4E-9E3A-4B2D-9F3C-4D5E6F708192",
        "UnlocalizedApplications": ["Automator"],
        "arguments": {
            "0": _argument(0, "inputMethod", 0),
            "1": _argument(1, "CheckedForUserDefaultShell", False),
            "2": _argument(2, "source", ""),
            "3": _argument(3, "COMMAND_STRING", ""),
            "4": _argument(4, "shell", "/bin/sh"),
        },
        "conversionLabel": 0,
        "isViewVisible": 1,
        "location": "309.000000:305.000000",
        "nibPath": "/System/Library/Automator/Run Shell Script.action/Contents/Resources/Base.lproj/main.nib",
    }
    meta = {
        "applicationBundleID": "com.apple.finder",
        "applicationBundleIDsByPath": {FINDER: "com.apple.finder"},
        "applicationPath": FINDER,
        "applicationPaths": [FINDER],
        "inputTypeIdentifier": INPUT,
        "outputTypeIdentifier": NOTHING,
        "presentationMode": 11,  # context menu (Quick Actions), Services menu, Finder preview; not the Touch Bar
        "processesInput": False,
        "serviceApplicationBundleID": "com.apple.finder",
        "serviceApplicationPath": FINDER,
        "serviceInputTypeIdentifier": INPUT,
        "serviceOutputTypeIdentifier": NOTHING,
        "serviceProcessesInput": False,
        "systemImageName": "NSActionTemplate",
        "useAutomaticInputType": False,
        "workflowTypeIdentifier": "com.apple.Automator.servicesMenu",
    }
    return {
        "AMApplicationBuild": "534",
        "AMApplicationVersion": "2.10",
        "AMDocumentVersion": "2",
        "actions": [{"action": action, "isViewVisible": 1}],
        "connectors": {},
        "workflowMetaData": meta,
    }


def write_workflow(folder):
    """Write <folder>/Open in Claude Code.workflow, replacing an older copy; returns its path."""
    path = os.path.join(folder, NAME + ".workflow")
    contents = os.path.join(path, "Contents")
    os.makedirs(contents, exist_ok=True)
    for name, data in (("Info.plist", info_plist()), ("document.wflow", document())):
        with open(os.path.join(contents, name), "wb") as f:
            plistlib.dump(data, f)
    return path


def refresh_services():
    """Ask macOS to re-read ~/Library/Services, so Finder's menu shows the change without logging out."""
    subprocess.run(["/System/Library/CoreServices/pbs", "-update"], check=False)


def main(argv):
    if argv[:1] == ["--dry-run"] and len(argv) == 2:
        print(write_workflow(argv[1]))
        return 0
    if argv == ["--remove"]:
        path = os.path.join(SERVICES, NAME + ".workflow")
        if os.path.exists(path):
            subprocess.run(["/usr/bin/trash", path], check=True)
            refresh_services()
            print("Moved to the Trash: " + path)
        else:
            print("Not installed.")
        return 0
    if argv:
        print("usage: quick_action.py [--remove | --dry-run <folder>]", file=sys.stderr)
        return 2
    path = write_workflow(SERVICES)
    refresh_services()
    print("Installed: " + path)
    print("Right-click a folder in Finder -> Quick Actions -> " + NAME + ".")
    print("Not listed? System Settings -> General -> Login Items & Extensions -> Finder, and turn it on.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
