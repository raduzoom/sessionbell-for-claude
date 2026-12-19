# Sessionbell

See which Claude Code sessions are waiting on you. An independent tool, not affiliated with Anthropic.

If you run a lot of Claude Code sessions in the Claude desktop app, some of them stop and wait for you:
a question, a permission prompt, a finished turn to review. With ten sessions open, you click through the
sidebar to find them.

This is a small local dashboard that lists only the sessions waiting on you, says what each one wants, and
opens it in the Claude app with one click.

<!-- Images: made-up sessions only (tools/demo-fixture.json), never the live page. How to remake them:
     marketing/reddit-plan.md, "Images". -->
<p align="center">
  <img src="marketing/images/sessionbell-demo.gif" width="800"
       alt="Sessionbell: switching to a project, dismissing a session, pinning one, then opening a question in the Claude app">
</p>

## What it shows

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="marketing/images/sessionbell-wide-dark.png">
  <img src="marketing/images/sessionbell-wide-light.png" width="800"
       alt="The dashboard: sessions that need you on the left, grouped by project, with the selected session's question on the right">
</picture>

- **Needs you**: sessions that asked a question, are blocked on you, or look stuck (a turn started and went
  quiet for 30 minutes). Questions come first.
- **Working**: sessions still running, with the plan step they're on, so you know what's coming.
- **Scheduled tasks**: the latest run of each recurring task, when it needs you.
- **Stale**: sessions that have waited on you for over a week, folded away to archive or pick back up.
- **Quieter**: finished turns ready to review, and unread sessions.
- **Caught up**: finished sessions you've already read in the last week, folded away, so you can still open
  one again.
- Sessions grouped by project, using folder rules you write once.
- Snooze (1 hour, until tomorrow) and Dismiss, with Undo. A dismissed session comes back when it does
  something new.
- **Pin**: pin a session from its "More actions" menu and it keeps its place in the list, marked with a pin,
  even after you read it, until you unpin it.
- A macOS banner when a session asks something new, and a count in the tab title and Dock badge.
- An optional reply box that sends a short answer to the session without switching apps. It's **off by
  default**; see [Replying from the dashboard](#replying-from-the-dashboard).

<img src="marketing/images/sessionbell-banner.png" width="520"
     alt="A macOS notification from Sessionbell: Fix dark mode on the settings screen">

The banner above is a mock-up. A real one shows Script Editor's icon, because macOS attributes it to
`osascript`.

## Privacy

- Everything runs on your Mac. The server listens on `127.0.0.1` only and refuses requests from other sites
  (Host, Origin and content-type checks on every write).
- No AI model is called and nothing is uploaded. Session titles and text never leave the machine.
- It only reads the Claude app's files. It never writes to `~/Library/Application Support/Claude/`.
- Python 3 standard library only, and the page is a single HTML file with no build step and no third-party
  scripts.

## Requirements

- macOS with the Claude desktop app, using sessions in its Code tab.
- `/usr/bin/python3` (Python 3.9 or newer, which comes with the Xcode command line tools).
- Chrome or Safari, if you want to install it as an app.

## Install

```bash
git clone https://github.com/raduzoom/sessionbell-for-claude.git
```

```bash
cd sessionbell-for-claude && ./install.sh
```

`install.sh` adds two LaunchAgents that start at login and stay on: the scanner, which checks every 10
seconds and re-reads only files that changed, and the server. Then open <http://127.0.0.1:8790>.

To check that both agents are running (each line shows a process id and a last exit status of `0`):

```bash
launchctl list | grep sessionbell
```

`install.sh` is safe to run again. Run it after you change `scanEverySeconds`, and once after updating from
a version older than 2026-12-19 (the scanner used to start anew every 10 seconds). After you update the
code, restart the server so it loads the new version (the scanner reloads by itself):

```bash
launchctl kickstart -k gui/$(id -u)/local.sessionbell.server
```

To install it as an app, open that address in Chrome and click the Install icon in the address bar, or in
Safari choose File → Add to Dock. Use `127.0.0.1`, not `localhost`.

To remove it, run `./uninstall.sh`. It stops both agents and moves their files to the Trash. Your settings
and `data/` stay where they are.

## Notification Center widget (optional)

A large widget with the first five sessions that need you. Each title opens its session, and each row has a
Snooze (one hour) and a Dismiss (until there's new activity) button. When fewer than five need you, sessions
still working fill the rest (title only), then up to three finished ones. The dashboard works without it.

It needs the dashboard installed as above, macOS 27 and Xcode to build it. If your dashboard was already
running before you got the widget's code, restart its server first (`launchctl kickstart`, under Install), or
the widget says it's unavailable.

Build it:

```bash
xcodebuild -project macos/Sessionbell.xcodeproj -scheme Sessionbell -configuration Release -destination 'platform=macOS' -derivedDataPath "$HOME/Library/Developer/SessionbellBuild" build
```

Unregister the build's own copy, so macOS only sees the installed one:

```bash
pluginkit -r "$HOME/Library/Developer/SessionbellBuild/Build/Products/Release/Sessionbell.app"/Contents/PlugIns/SessionbellWidget.appex && /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -u "$HOME/Library/Developer/SessionbellBuild/Build/Products/Release/Sessionbell.app"
```

Install and open it (if `~/Applications/Sessionbell.app` already exists, quit it and move it to the Trash first):

```bash
mkdir -p "$HOME/Applications" && ditto "$HOME/Library/Developer/SessionbellBuild/Build/Products/Release/Sessionbell.app" "$HOME/Applications/Sessionbell.app" && open "$HOME/Applications/Sessionbell.app"
```

Check that macOS lists one copy, the one in `~/Applications`:

```bash
pluginkit -m -A -D -v -i local.sessionbell.host.widget
```

Then open Notification Center (click the date in the menu bar), choose **Edit Widgets**, search for
Sessionbell and add the large widget. The app doesn't need to stay open.

If the widget says it's unavailable, restart the dashboard server, then press the widget's refresh button:

```bash
launchctl kickstart -k gui/$(id -u)/local.sessionbell.server
```

**Using it**

- Press a title to open the session, or **Open all** for the dashboard (in its installed Chrome app, if you
  have it). If it says the session couldn't be
  opened, it has left the list since the widget loaded it (or the dashboard isn't answering): press the
  widget's refresh button, or use **Open all**.
- The list refreshes when macOS decides to. After five minutes it says it's old and hides the buttons; press
  the refresh button.
- "Session changed. Refresh." means the row changed, or another button was just pressed: wait for the list to
  reload. "Couldn't confirm. Refresh to check." means no clear answer came back.
- A pinned session shows a pin and can't be hidden from the widget. Two sessions that look alike show their
  folder, and when even that doesn't tell them apart, an arrow that opens the dashboard.
- To bring back a session you hid, open the dashboard, go to **Hidden** and press **Show again**.

**Privacy.** The widget shows session titles, so anyone who sees your screen or a screen share can read them
wherever you put it: in Notification Center or on the desktop. It talks only to `127.0.0.1:8790` on your Mac.

**Remove it.** Right-click the widget and choose Remove Widget, quit the Sessionbell app and move
`~/Applications/Sessionbell.app` to the Trash. The dashboard, its login agents and your saved choices stay.
To add it again, repeat the steps above.

## Start a session from Finder

An optional Finder Quick Action: right-click a folder → Quick Actions → **Open in Claude Code**, and the
Claude app opens a new Code session in that folder. A selected file opens its folder; several selected
folders open one session each (up to 5). It doesn't need the server running.

```bash
/usr/bin/python3 -I tools/quick_action.py
```

It goes in `~/Library/Services`. If it isn't in the menu, turn it on in System Settings → General → Login
Items & Extensions → Finder. To remove it:

```bash
/usr/bin/python3 -I tools/quick_action.py --remove
```

## Group sessions by project

Edit `projects.json` to name your projects and say which folders belong to each:

```json
{
  "projects": [
    {"id": "work", "name": "Work", "children": [{"id": "work/api", "name": "API"}]},
    {"id": "side", "name": "Side projects", "children": []},
    {"id": "other", "name": "Other", "children": []}
  ],
  "default": "other",
  "rules": [
    {"folder": "~/code/api", "project": "work", "subproject": "work/api"},
    {"folder": "~/code/blog", "project": "side", "subproject": null}
  ]
}
```

A session goes to the project whose folder contains its working folder. Anything else goes to `default`. To
see which folders have no rule yet, run this in your own terminal (it prints session titles):

```bash
python3 scanner.py --print
```

## Settings

`config.json`:

| Key | Default | What it does |
|---|---|---|
| `scanEverySeconds` | `10` | How often the scanner checks (5–120). Run `./install.sh` again after changing it. |
| `pageRefreshSeconds` | `5` | How often the page re-reads the list (2–300). Reload the page. |
| `replyEnabled` | `false` | Shows the reply box. See below. Reload the page. |

To change a setting on your Mac only, put it in `config.local.json` next to `config.json`, for example
`{"replyEnabled": true}`. Its keys win over `config.json`, and git ignores it, so an update never resets it.

## Replying from the dashboard

The Claude app has no API for sending a message, so the reply box works by remote-controlling the app:

1. The server opens the session through its `claude://` link and waits until the Claude app shows it.
2. It turns on the app's accessibility view (Claude is an Electron app, so macOS can't see its message box
   otherwise) and waits for the message box to have focus.
3. It types only when Claude is the frontmost app and the focused element is a text box. It pastes your
   reply and presses Return.
4. It puts your clipboard back, switches the accessibility view back off, and returns you to the app you
   were using.

Your text is passed to `osascript` as an argument, never written into the script. Only sessions currently
on the dashboard can receive a reply, it sends one reply at a time, and replies are limited to 4,000
characters.

Because it controls another app, it's off until you turn it on:

1. Create `config.local.json` next to `config.json` containing `{"replyEnabled": true}`, and reload the page.
2. The first time you send, macOS asks for two permissions for `python3`: **Accessibility** (called
   "Device Control and Data Access" on newer macOS) and **Automation → System Events**. If one is missing,
   the dashboard shows where to turn it on.

Set it back to `false` to turn it off. The server checks the setting on every send, so the change works
without a restart.

## Limits

- It reads the Claude app's internal session files, which are undocumented. A Claude update can change them
  and break the dashboard until it's fixed. When the format looks wrong, the page shows a red banner instead
  of reporting zero.
- It works on macOS only, for the desktop app's Code tab, on one Mac.
- Working out what a session is doing is a best guess from its files. "Stuck" means a turn went quiet for 30
  minutes, which can also be a very slow tool.

## Development

```bash
python3 -B -m unittest
```

```bash
python3 -I tools/snapshot.py
```

The tests use made-up data and never open a session or type into the app. `tools/snapshot.py` builds pages
from made-up data in `design/page-check/build/` for design checks and screenshots.

`data/` (status, snooze state, logs) holds real session titles. It's git-ignored: never commit it or share
screenshots of the live page.

## License

MIT. See [LICENSE](LICENSE).
