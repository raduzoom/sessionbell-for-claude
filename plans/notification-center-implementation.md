# Sessionbell Notification Center Widget Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver layout B as one large macOS widget with up to five clickable sessions, manual refresh, one-hour Snooze and Dismiss until new activity.

**Architecture:** A sandboxed SwiftUI host routes links and embeds a WidgetKit extension. The extension requests a limited snapshot from Sessionbell's Python server and submits checked actions through App Intents. The current scanner stays the only scanner and the server stays the only state writer.

**Tech Stack:** Swift, SwiftUI, WidgetKit, App Intents, Foundation, XCTest, Xcode 27, Python 3.9+ standard library, existing Node parity tests.

**Spec:** [Approved design and roadmap](./notification-center-widget.md) · [Layout B on the right](./notification-center-layouts.png) · 12 December 2026.

**Status — Phases 1–3 done, Checkpoint 3 passed (2026-12-13).** The user confirmed the plan by asking to implement it. Tasks 1–7 are built; the last step of Tasks 6 and 7 stays open for the appearance, accessibility, sleep and delayed-refresh checks not yet reported. Phase 4 done, Checkpoint 4 passed (2026-12-13). Phase 5: installed; the review's title-link finding is fixed; Checkpoint 5 passed (2026-12-13). Automatic refresh, sleep and wake, reinstall and outage checks in Task 10 stay unverified. Use native execution with a fresh review after each phase. Stop at each phase checkpoint for the user's check. Evidence and rulings: the Phase records in the [design](./notification-center-widget.md#phase-1-record-2026-12-13).

## Global Constraints

- macOS only, local use on this Mac. Observed macOS 27.2 and Xcode 27.0. No distribution or remote services.
- Public name **Sessionbell**. Follow [AGENTS.md](../AGENTS.md) §§ Public name, Rules, Scanner, Server and page, Running at login, Pinned, Folder pills, Reply bar and Installed app. No Git commands, branch, commits or pushes.
- Production stays on `127.0.0.1:8790`. Keep Python 3.9 support under `/usr/bin/python3 -I`, one static page, no new dashboard dependencies. No changes to scan frequency, page polling, status/state schemas, service worker, notifications or login jobs.
- Agents never inspect live titles, data files, logs or transcripts. Live checks use counts or HTTP headers only. Never screenshot the live dashboard, widget or personal notifications. No test opens a real session, posts a real action or sends a reply.
- Keep generated output outside Dropbox. If a build creates a folder inside Dropbox, mark it ignored immediately and again after recreation. Use `trash` for removal. Follow `~/.codex/AGENTS.md` §§ Always, Rules and Read first.
- This approved addition extends [handoff §§4, 8, 15–16](../handoff/handoff.html) with a native client for two actions. Only the server writes saved choices. Never write into the desktop app's files.
- One widget size, five normal rows. No duplicate scanner, background watcher, menu bar app, in-widget replies, filters, Pin or inline Undo. Recovery uses Hidden → Show again.

## Review Focus

1. A question changes without a new timestamp, or a stale click arrives after restore. The old token must fail without writing. Tasks 4 and 8.
2. A pin or a second tap races the write, or the state file becomes unreadable. Preserve saved choices and never unpin. Tasks 3 and 8.
3. Scheduled overflow, restored cards, folder grouping and pinned working sessions must yield the dashboard's exact order and totals. Task 3.
4. Long titles look identical, a folder label clips, or a row moves before launch. Open by identity and keep ambiguous hide actions unavailable. Tasks 6 and 7.
5. Sleep, a delayed timeline, a missing server or a lost acknowledgement must never look like a verified empty list or a successful write. Tasks 5, 9 and 10.

---

## Execution conventions and decisions

**Read first.** [The design's sources and project rules](./notification-center-widget.md#sources-and-project-rules) apply to all tasks. Recheck [roadmap §§ Global constraints and Every phase](./roadmap.md) and [handoff §§3–10, 12–16](../handoff/handoff.html). The implementation choices below fill in the design's “Left to the builder” items.

**Targets.** Set a macOS 27.0 deployment target for this Mac. Use a single shared `Sessionbell` scheme with Debug, FixtureRelease (optimized, fixture-only) and Release (production). Debug and FixtureRelease compile with `WIDGET_FIXTURE`, distinct identity from Release, and a recording opener. The installed widget and host must agree on their identity and URL scheme. Build the fixture first. A locally valid team and signature are feasibility checks, never hard-code credentials.

**Isolation.** Reserve `127.0.0.1:8793` for the synthetic widget service only, pinned in the future fixture script and recorded in AGENTS.md before launch. This leaves 8791 and 8792 available for their existing uses. If occupied, identify the conflict and do not replace the listener. Test servers inside unit tests bind ephemeral loopback ports. No runtime override can point a production build elsewhere.

**Verification commands.** Run from the project root. These set names for the steps below. Run the exact command under each name. For focused XCTest runs append the indicated `-only-testing:` option to **Mac tests**. Register every new file in its target, and check the named tests actually executed. A skipped parity test, build failure or zero discovered tests never counts as a pass.

| Name | Single-line command | Required outcome |
| --- | --- | --- |
| Python | `python3 -B -m unittest` | OK |
| System Python | `/usr/bin/python3 -B -m unittest` | OK |
| Mac tests | `xcodebuild -project macos/Sessionbell.xcodeproj -scheme Sessionbell -configuration Debug -destination 'platform=macOS' -derivedDataPath "$HOME/Library/Developer/SessionbellBuild" test` | TEST SUCCEEDED with the requested test names |
| Demo build | `xcodebuild -project macos/Sessionbell.xcodeproj -scheme Sessionbell -configuration FixtureRelease -destination 'platform=macOS' -derivedDataPath "$HOME/Library/Developer/SessionbellBuild" build` | BUILD SUCCEEDED |
| Release | `xcodebuild -project macos/Sessionbell.xcodeproj -scheme Sessionbell -configuration Release -destination 'platform=macOS' -derivedDataPath "$HOME/Library/Developer/SessionbellBuild" build` | BUILD SUCCEEDED |
| Fixture | `/usr/bin/python3 -I -B tools/widget_fixture.py` | Only the fixture host and port are printed. Stop the owned process after checking. |

**Review rule.** For every task below run its focused check twice, before and after the change. First see the specific missing behavior or missing new interface, then the named assertions passing. An unrelated error is a blocker to diagnose. Each phase ends with all relevant suites, a fresh review against the five risks, one fix pass and a rerun. Record measured evidence, deviations with reasons, deferred items and phase status in the design. Keep the spec current. Never advance on an assumed user check.

## Security

- **Tasks 1–2 and 5** — sandbox both targets. Allow outgoing connections only, use fixed loopback endpoints, reject redirects, disallow proxy forwarding, disk caches, cookies and credential storage. No broad transport exception, App Group, Full Disk Access, Accessibility, Automation or external service. Verify actual entitlements and network behavior.
- **Tasks 3–4 and 8** — bounded responses, minimal projection, no raw error strings. No CORS. Keep Host, matching Origin, JSON content type, size limits and no-store headers. Browser protections do not authenticate native software on the same Mac. Revision tokens protect against stale targets within the existing trusted-local-process model.
- **Tasks 6–10** — render plain text, mark sensitive fields, never log bodies, titles, IDs, tokens, links or paths. No full paths, questions or transcripts in the payload. No shared snapshot file. Never use a URL to request a write. Recheck before local adoption.
- Additional protections from the approved design include token checks at execution, refusing malformed saved state, redaction and no automatic write retries. No accounts, secrets in source, uploads, database, external AI, MCP runtime, third-party packages or public hosting. Other checklist groups do not apply. See `~/Dropbox/Configs/claude/.claude/guides/security-guidelines.md` §§ In every plan and App checklist.

## File map

Paths under `macos/` below are relative to that new directory. All native sources are new. No deployable app code exists yet.

| Files | Responsibility |
| --- | --- |
| `Sessionbell.xcodeproj/project.pbxproj`, `Sessionbell.xcodeproj/xcshareddata/xcschemes/Sessionbell.xcscheme`, `Host/Info.plist`, `Widget/Info.plist`, `Host/Host.entitlements`, `Widget/Widget.entitlements` | Targets, build isolation, URL scheme, signing, embedding |
| `Host/SessionbellApp.swift`, `Host/Router.swift` | Setup and failure view, validated navigation |
| `Shared/Environment.swift`, `Shared/Summary.swift`, `Shared/WidgetClient.swift` | Compile-time endpoints, wire types, bounded requests |
| `Widget/SessionbellWidget.swift`, `Widget/Provider.swift`, `Widget/WidgetView.swift`, `Widget/Intents.swift` | Widget entry point, timeline, layout, actions |
| `Tests/{Environment,Summary,Provider,WidgetView,Router,Intent}Tests.swift` | Hostless XCTest target `SessionbellTests`. Compile testable files directly, excluding both app entry points. Inject clients, time, openers and isolated defaults. |
| Project root `tools/widget_fixture.py`, `tests/fixtures/widget/{busy,empty,summary}.json`, `tests/test_widget_fixture.py` | New isolated service, input cases and expected wire sample |
| Project root `server.py`, new `tests/test_widget.py`, existing `tests/test_page_rule.py`, `tests/test_state.py` | Guarded summary, actions, parity and regressions |
| Project root `AGENTS.md`, `README.md`, `plans/notification-center-widget.md` | Test port, setup, operation, status and rulings |

## Phase 1 — Prove the native path

### Task 1 · Isolated service and rollback baseline

**Files** — Create the fixture script, three JSON files and fixture test listed above. Update `AGENTS.md` § Server and page.

**Interfaces** — `make_fixture(port: int = 8793) -> http.server.ThreadingHTTPServer` binds loopback. Only unit tests pass 0 for an ephemeral port. The CLI has no port option. `busy.json` and `empty.json` hold synthetic `status`, `state` and `now` in milliseconds. `summary.json` is the busy v1 response from Task 4 with deterministic fake tokens. Set the test clock to 1794500000000. Use six visible sessions in order `local_a` through `local_f`, the last scheduled, two working and one extra hidden. Use the mockup titles. Rebase all dates once at service startup. Advance only generatedAt for subsequent simulated scans so unchanged activity, snoozes and tokens survive refresh.

- [x] Before edits record Python, System Python and `node --version`. Keep a private one-time backup using `(umask 077; d=$(mktemp -d "$HOME/Library/SessionbellRollback.XXXXXXXX") && cp server.py "$d/server.py" && cmp server.py "$d/server.py" && printf '%s\n' "$d")`. Record the resulting directory locally. Do not copy data or configuration.
- [x] Write `FixtureTests.test_isolated` in `tests/test_widget_fixture.py`. Check `self.assertEqual((host, default_port, total), ("127.0.0.1", 8793, 6))` using the configured default and an ephemeral test listener, `self.assertEqual((bad_origin, valid_dummy), (403, 200))` and `self.assertEqual(real_calls, [])`. Deny filesystem access to the project data directory in this test.
- [x] Run `/usr/bin/python3 -B -m unittest -v tests.test_widget_fixture`. Expect missing fixture first.
- [x] Implement the script with synthetic GET and guarded dummy POST on the exact Task 4 and 8 paths. Return only inert results, use memory for fake changes, suppress request logs, refuse startup if the port is occupied. No launch of any app or scanner. Record 8793 in AGENTS.md before starting it.
- [x] Repeat the fixture suite. Expect OK. Start Fixture, request twice and verify advancing scan times and no contact with 8790.

### Task 2 · Signed host, gallery and interaction feasibility

**Files** — Create project metadata, plists, entitlements, `Shared/Environment.swift`, both entry points, `Widget/Intents.swift`, `Tests/EnvironmentTests.swift`. Initially use a temporary fixture-only view in the widget entry point.

**Interfaces** — `Environment.baseURL: URL`, `Environment.scheme: String`, `Environment.kind: String`. Production uses `http://127.0.0.1:8790`, `sessionbell`, `local.sessionbell.host.widget`. Fixture uses 8793, `sessionbell-demo` and `local.sessionbell.demo.widget`. Host bundle IDs are the widget IDs without the final `.widget`. Name the products `Sessionbell.app` and `SessionbellWidget.appex`. Build a companion with no login item.

- [x] Create only the minimal signed project/test structure and add `EnvironmentTests.test_fixtureIsolation` with `XCTAssertEqual(Environment.baseURL.port, 8793)`, `XCTAssertEqual(Environment.scheme, "sessionbell-demo")` and `XCTAssertEqual(Environment.kind, "local.sessionbell.demo.widget")`.
- [x] Run Mac tests with `-only-testing:SessionbellTests/EnvironmentTests`. Expect missing Environment.
- [x] Implement the configuration and sandbox. Embed the extension. Use `.systemLarge`, a single widget URL, distinct links for each of five synthetic rows and separate intent buttons. The demo host shows only the fictional row index. Reuse the two action intent names from Task 9 for this probe and compile their dummy implementations only in the fixture configuration. Remove these stubs when Task 5 replaces the probe. Verify native GET and POST with the exact required Origin, including while the host is quit. Keep the production view inert during this check.
- [x] Repeat the focused test and Demo build. Start Fixture if stopped. Launch the demo using `open "$HOME/Library/Developer/SessionbellBuild/Build/Products/FixtureRelease/Sessionbell.app"`. Verify gallery registration and that the running copy is the expected build.
- [x] Check all five links, ten buttons and refresh individually. Expect no neighboring action, no host launch on a button, and a new fixture timestamp on refresh. Record any signing, sandbox or layout limitation before proceeding.

**Checkpoint 1** — Demonstrate the fixture in Notification Center. If five rows, separate hit targets or loopback access fail, resolve feasibility before modifying production code. Apply the review rule and pause.

## Phase 2 — Build the server summary

### Task 3 · State overlay and ordering

**Files** — Modify `server.py` near `_expected_shape` and `read_state`. Create `tests/test_widget.py`. Extend `tests/test_page_rule.py` using its existing `run_page` harness. Keep new Python functions in `server.py` so isolated launch needs no new imports from the project.

**Interfaces** — `widget_inputs(root: str, now: int) -> tuple[dict, dict]` returns validated status and current state. `widget_visible(status: dict, state: dict, now: int) -> tuple[list[dict], int]` returns all eligible cards with effective section/pin plus visible working count. Raise `WidgetError(code: str, http_status: int)` with a safe code on failure.

- [x] Add `ProjectionTests.test_overlay`: `self.assertEqual((len(cards), working), (6, 2))`, `self.assertEqual([c["sessionId"] for c in cards[:5]], ["local_a","local_b","local_c","local_d","local_e"])`. For expired snooze, working dismissal, dashboard restore, pin overriding hide, archived absence and scheduled-only cases assert the corresponding exact list and counts.
- [x] Add `ProjectionTests.test_bad_inputs` with `self.assertEqual(error.code, expected)` for unreadable status, scanner error, invalid schema, duplicate ID, inconsistent count, nonfinite or future time, corrupt existing state, unreadable state and bad entries. Assert `self.assertEqual(state["hidden"], {})` only for valid empty or absent state. Pin the age boundary at 180000 ms accepted and 180001 ms late.
- [x] Add `PageRuleTests.test_widget_matches_page`. Freeze Date.now, run `applyState`, then `groupByFolder(out.main).concat(out.scheduled)`. Assert `self.assertEqual((ids[:5], len(ids), working), page_result)` with matching tuple types. Cover 0, 1, 5, 6+, tied times, worktrees, identical folder names across projects and restored hidden cards. Compare hide outcomes with `scanner.hidden_by` and pin outcomes with `scanner.pinned_ids`.
- [x] Run `python3 -B -m unittest -v tests.test_widget.ProjectionTests tests.test_page_rule.PageRuleTests.test_widget_matches_page`. Expect missing projection functions.
- [x] Implement strict widget-only reads. Accept state v1 with optional pins, distinguish missing from corrupted, and preserve the browser's forgiving reader. Reject wrong types, malformed relevant sections, invalid local IDs, nonpositive activity, future scan or activity, null/invalid counts and count disagreements before any overlay. Accept legacy missing working data as empty when consistent. Missing input and scan errors use 503 `unavailable`, late scans 503 `late`.
- [x] Rebuild main, scheduled and working including their hidden entries. Use current state pins, the page's eight-day snooze bound and exact dismissal comparison. Stable sort each section by state rank then descending activity. Apply page grouping by project and trimmed folder without worktree suffix to main only, append scheduled and count working separately. Never reclassify sessions.
- [x] Repeat focused tests and System Python. Expect OK with Node parity executed.

### Task 4 · Minimal response, version tokens and GET

**Files** — Modify `server.py` at `make_server`, `Handler.do_GET` and the existing locked state write. Extend `tests/test_widget.py`, `tests/test_state.py` and `tools/widget_fixture.py`.

**Interfaces** — `widget_summary(httpd: Server, now: int) -> dict` runs under the caller's state lock and projects `widget_inputs` followed by `widget_visible`. Factor the projection as `widget_rows(httpd: Server, cards: list[dict]) -> list[dict]` so Task 8 can use the same validated inputs without a second file read. `widget_token(key: bytes, revision: int, card: dict) -> str` returns lowercase HMAC-SHA256 hex. `save_choices(httpd: Server, state: dict, now: int) -> dict` prunes, writes atomically, advances the in-memory revision only after success and returns the saved state. Keep browser responses unchanged.

Wire contract for GET `/widget.json`:

| HTTP | Exact body shape |
| --- | --- |
| 200 | `schema: 1`, `generatedAt: Int64` epoch ms, `total: Int`, `working: Int`, `rows: [Row]` with exactly min(5, total) entries |
| Row | `token: String` (64 hex), `openId: String` (64 hex, unchanged by saves and restarts; title links only), `sessionId: String` full match `local_[A-Za-z0-9_-]{1,80}`, `title: String`, `state: asked / stuck / blocked`, `lastActivityAt: Double` epoch ms, `pinned: Bool`, optional `folder: String` only for lookalikes. Beside `rows`, `workingRows`: up to `5 - rows.count` of `openId`, `sessionId`, `title` (added 2026-12-13); then `finishedRows`, the same fields, up to 3 of what is still free, pinned first; both lists also carry `pinned` |
| 503 | `{"error":"late"}` or `{"error":"unavailable"}`, no rows or counts |

- [x] Write `SummaryTests.test_wire`. Assert `self.assertEqual(payload_without_tokens, fixture_without_tokens)`, `self.assertEqual(headers["cache-control"], "no-store")`, `self.assertEqual((foreign_host, missing_status), (403, 503))`. Test all field allowlists and absence of private sentinel text from needs, link, doing, folders, project and error. Test a lone surrogate, controls and 161 characters. Only the safe title survives.
- [x] Write `SummaryTests.test_lookalikes` with `self.assertEqual(labels, ["alpha", "beta", None])` for two matching prefixes and a unique title. Repeat with equal basenames, missing names, worktree suffix and path-like input. Write `StateTests.test_widget_revision` with `self.assertEqual(revision_after_failure, before)` and `self.assertEqual(revision_after_success, before + 1)`.
- [x] Write `SummaryTests.test_revision_scope`. Assert `self.assertEqual(original, later_scan)` with only generatedAt changed and `self.assertNotEqual(original, changed)` separately for question-only change, activity, title, state, folder, pin, section, successful state write and a restarted server.
- [x] Run `python3 -B -m unittest -v tests.test_widget.SummaryTests tests.test_state.StateTests.test_widget_revision`. Expect missing route or revision.
- [x] Initialize a 32-byte random key and revision zero per server. Bind the digest to the ordered JSON array of revision, sessionId, exact lastActivityAt, state, original title, needs, section, project, repo and effective pin. Use compact ASCII-escaped JSON and the standard library. Route successful browser saves through `save_choices` under the existing lock.
- [x] Project only the first five. Normalize visible title to NFC, replace lone surrogates, collapse control/whitespace, use “Untitled session” if empty and cap at 160 Unicode scalars. Compare first 24 normalized scalars, case-insensitively, across those five. Send a sanitized basename up to 24 scalars only on collision. Drop paths, missing or unsafe labels. Use identical truncation in Swift and fall back when space further reduces distinctness. Return JSON through the existing guarded handler. Redact widget request targets in the error logging path, including malformed queries. Add `self.assertNotIn(sentinel, captured_log)` to the HTTP test.
- [x] Move Fixture to the real handler with an explicit temporary root outside Dropbox and the same synthetic inputs. Load the project's server by absolute path in isolated mode, use the same loopback port policy and replace `reply_sender` with a failing fake. Copy the static dashboard shell into the temporary root, omit local config and keep replies disabled. Advance only generatedAt, without resetting saved choices. Until Task 8, handle dummy mutations via a fixture-only subclass and never expose that stub at the production origin. Use only the shared Playwright browser for this synthetic dashboard, following `~/Dropbox/Configs/claude/.claude/guides/playwright-browser.md` § One shared server for every session. Repeat focused tests, fixture tests, Python and System Python. Verify `/usr/bin/python3 -I -B server.py --help` prints usage.

**Checkpoint 2** — Show synthetic side-by-side IDs and counts across both Python runtimes and Node. Confirm no skipped parity tests, private fields or browser changes. Apply the review rule and pause.

## Phase 3 — Deliver the usable list

### Task 5 · Decode, refresh and age the snapshot

**Files** — Create `Shared/{Summary,WidgetClient}.swift`, `Widget/Provider.swift`, `Tests/{Summary,Provider}Tests.swift`. Update `Widget/{SessionbellWidget,Intents}.swift` and target membership. Bundle only the synthetic summary in the tests.

**Interfaces** — `Summary` and `Row` are Decodable, Equatable and Sendable with the Task 4 names. `Summary.decode(_ data: Data, now: Date) throws -> Summary`. `WidgetClient.fetch() async -> Snapshot` yields `.ready(Summary)`, `.late` or `.unavailable`. `Provider.entries(for snapshot: Snapshot, now: Date) -> [Entry]` returns dated entries with snapshot and `older: Bool`. Use a StaticConfiguration TimelineProvider and `RefreshIntent.perform() async throws -> some IntentResult`.

- [x] Write `SummaryTests.testProjection` with `XCTAssertEqual(summary.rows.count, 5)`, `XCTAssertEqual(summary.total, 6)` and `XCTAssertThrowsError(try Summary.decode(invalid, now: now))` for bad schema, duplicate token/ID, invalid local ID, counts, time, oversized fields and unknown state. Keep the client tests in `SummaryTests.swift` and use an injected transport for `testTransport`. Assert `XCTAssertEqual(requestedURLs, [fixtureURL])` on a redirect and unavailable for non-JSON, oversized, malformed and timeout responses.
- [x] Write `ProviderTests.testAge` with `XCTAssertEqual(entries.map(\.older), [false, true])`, `XCTAssertEqual(entries[1].date.timeIntervalSince(now), 300)`. Assert late versus unavailable and a single error entry, only one fetch per timeline, no network for previews, and correct empty/older copy from the design.
- [x] Run Mac tests with `-only-testing:SessionbellTests/SummaryTests -only-testing:SessionbellTests/ProviderTests`. Expect missing Summary and Provider.
- [x] Implement an ephemeral, redirect-denying URLSession. Require fixed scheme, host, port and path. Bound the total request to 3 seconds and response to 32 KiB during reading. Preserve fractional milliseconds. Validate row and count consistency. Handle 503 late explicitly, all other failures as unavailable. Never decode a failed request into an empty array.
- [x] Use fictional gallery entries, dynamic dates, a second older entry at +300 seconds on success and a requested reload from +300 seconds on all timelines. Hide mutations in older entries. Keep Refresh and Open all. Refresh completes an intent and lets the system request a new timeline. Avoid an extra fetch or reload loop. Request one kind-specific reload on host launch. Repeat both focused tests. Expect pass.

### Task 6 · Compact layout and safe action placement

**Files** — Create `Widget/WidgetView.swift`, `Tests/WidgetViewTests.swift`. Replace the Phase 1 fixture view in `Widget/SessionbellWidget.swift`.

**Interfaces** — `WidgetView(entry: Entry)`, `RowLayout.make(rows: [Row], width: CGFloat, height: CGFloat, font: NSFont) -> [RowLayout]` with title, secondary label and `control` of `.actions`, `.pin` or `.dashboard`. Reserve the final action slots during this phase but disable writes until Task 9.

- [x] Write `WidgetViewTests.testDensityAndPrivacy` with `XCTAssertEqual(normal.count, 5)`, `XCTAssertLessThan(compact.count, 5)`, `XCTAssertEqual(pinned.control, .pin)`, `XCTAssertEqual(ambiguous.control, .dashboard)`. Test identical titles, equal and absent basenames, long prefixes, composed Unicode, a clipped folder and two names that collide only at narrower width. Confirm unique rows omit folder text and the full count survives clipping.
- [x] Run Mac tests with `-only-testing:SessionbellTests/WidgetViewTests`. Expect missing layout.
- [x] Implement B using actual widget content bounds, system type and measured, grapheme-safe truncation. Limit normal display to 24 scalars before the ellipsis. Use whole rows only. Keep the two-line title/status Link separate from both buttons. When displayed titles match, replace time with distinct fitting folder labels, preserve time in VoiceOver, otherwise route actions to the dashboard. Pin always wins. Support reduced transparency, tint and privacy redaction. Include semantic text and icon with each state.
- [ ] Repeat focused tests and Demo build. Check the right-hand reference on the actual Mac. Measure 4.5:1 body contrast, 3:1 large/icon contrast, separate 28–32 pt controls and five rows at standard size. Check light, dark, tint, Increase Contrast, larger text, VoiceOver and keyboard navigation. Capture only isolated synthetic renders.

### Task 7 · Validated open and dashboard fallback

**Files** — Create `Host/Router.swift` and `Tests/RouterTests.swift`. Update `Host/SessionbellApp.swift` and `Widget/WidgetView.swift`.

**Interfaces** — `Router.destination(for url: URL, fetch: () async -> Snapshot) async -> Destination` yields `.session(String)`, `.dashboard` or `.help`. `Router.open(_ destination: Destination, using opener: (URL) -> Bool) -> Bool` builds fixed destinations. Use the environment scheme with `://row/<openId>` (was `<token>` until 2026-12-13) or `://all`.

- [x] Write `RouterTests.testOpenByToken` with `XCTAssertEqual(destination, .session("local_c"))` after reordering and `XCTAssertEqual(opened, ["claude://claude.ai/epitaxy/local_c"])`. Assert `XCTAssertTrue(opened.isEmpty)` for unavailable, vanished, duplicate, malformed, wrong-scheme, extra query, fragment, credentials and nested-URL cases. Check the exact dashboard URL in the spec.
- [x] Run Mac tests with `-only-testing:SessionbellTests/RouterTests`. Expect missing router.
- [x] Handle cold and warm URLs identically. Validate the entire route before use. Re-fetch rows for a row link and require a unique current token. Never use position or title. Give each title its own Link, even for lookalikes. Header and footer open All projects via the exact hash. On failure show help with Open all. Replace all real opening in fixture and test builds with a recorder.
- [ ] Repeat focused tests, Mac tests and Demo build. Verify the fixture from the gallery with the host closed and open, sleep/wake, delayed refresh, offline and recovery. Confirm the dashboard hash takes precedence over a saved filter using only a synthetic dashboard.

**Checkpoint 3** — The list is usable without writes. Check date labels, all five destinations, errors, empty state and manual refresh against synthetic fixtures. Apply the review rule and pause.

## Phase 4 — Enable guarded actions

### Task 8 · One state transaction per accepted action

**Files** — Modify `server.py` at `Handler.do_POST` and the Task 4 helpers. Extend `tests/test_widget.py`, `tests/test_state.py`, `tools/widget_fixture.py` and `tests/test_widget_fixture.py`.

**Interfaces** — `widget_action(httpd: Server, body: dict) -> dict` acquires `state_lock` once. `POST /widget/action` accepts exactly `{"action":"snooze","token":"…"}` or the same shape with `dismiss`. Use the 64-hex Task 4 token. No other fields. Success is 200 `{"ok":true}`. Wrong shape 400, invalidated target 409, storage or scan failure 503. Preserve existing HTTP guard codes.

- [x] Write `ActionTests.test_round_trip` with `self.assertEqual(until, now + 3600000)`, `self.assertEqual(saved_last, 1794499999999.5)`, `self.assertEqual(next_ids[-1], "local_f")`. Use a separate fractional fixture for the dismissal comparison and hide a visible row of the busy fixture for promotion. Check expiry exactly at until, return after any newer activity, hidden across unchanged activity and immediate restore on dashboard Show again before the next scan.
- [x] Write `ActionTests.test_stale_and_concurrent`. Run two threads against the same token using a barrier. Assert `self.assertEqual(sorted(codes), [200, 409])`, `self.assertEqual(write_count, 1)`. For changed question only, activity, newly pinned, restored, hidden, removed, restarted server and stale scan assert `self.assertEqual(after_bytes, before_bytes)` and 409 or 503 as specified. Simulate a disk failure and ensure no revision change or false success.
- [x] Write `ActionTests.test_http_guards`. Assert `self.assertEqual(codes, [403,403,403,415,411,413,405,400])` for foreign Host, absent Origin, wrong Origin, wrong content type, absent length, 2049 bytes, OPTIONS and malformed JSON. Assert 400 for extra members, repeated keys, wrong token format, unpin, restore and reply. Assert no opener or reply calls. Add `StateTests.test_browser_save_invalidates_widget` with `self.assertEqual(stale_post, 409)` after a pin or restore.
- [x] Run `/usr/bin/python3 -B -m unittest -v tests.test_widget.ActionTests tests.test_state.StateTests.test_browser_save_invalidates_widget`. Expect missing POST route.
- [x] Extend the existing guarded POST dispatch. Validate the widget action only after the current Host, exact Origin, JSON and 2048-byte checks. Reject query-bearing writes. Under the shared lock read time, scan and saved state once, reproject the first five and compare tokens with `hmac.compare_digest`. Require a unique visible unpinned match. Reject unresolved server-known lookalikes. Check this by sending a valid token for two indistinguishable labels and asserting 409 with unchanged state. Never accept timestamps or IDs from the caller.
- [x] Use server time plus 3600000 ms for snooze or the matched card's original fractional activity for dismiss. Call existing `apply_action` then `save_choices` with that same validated state and time. Return success only after persistence. Return generic failures without logging request content. Preserve existing `/state` and `/reply` behavior.
- [x] Retire the fixture-only dummy mutation path. Use the real handler with temporary synthetic data and fake sender. Update the fixture test to obtain a synthetic token before a valid action. Repeat focused tests and both Python suites including reply, notification, state and PWA regressions.

### Task 9 · Wire the clock and × buttons

**Files** — Modify `Shared/WidgetClient.swift`, `Widget/{WidgetView,Intents,Provider}.swift`. Create `Tests/IntentTests.swift`.

**Interfaces** — `enum HideAction: String` has snooze and dismiss. `WidgetClient.submit(_ action: HideAction, token: String) async -> Outcome` returns `.saved`, `.changed` or `.uncertain`. `SnoozeIntent` and `DismissIntent` each implement `perform() async throws -> some IntentResult` in the extension. The only parameter is the opaque token. Do not expose them as general-purpose shortcuts.

- [x] Write `IntentTests.testSubmission`. Assert `XCTAssertEqual(body.keys.sorted(), ["action", "token"])`, `XCTAssertEqual(origin, "http://127.0.0.1:8793")` for the demo, and `XCTAssertEqual(postCount, 1)` after a lost response. Assert `XCTAssertEqual(outcomes, [.saved, .changed, .uncertain, .uncertain])` for valid acknowledgement, 409, timeout and malformed success body. Pinned, ambiguous and older entries get no destructive button.
- [x] Run Mac tests with `-only-testing:SessionbellTests/IntentTests`. Expect missing submission interface.
- [x] Send once to the fixed action endpoint, matching the exact configured Origin and JSON guards. Await completion. Store only a short-lived extension-local outcome code for the next provider load, consume once and clear. No persistent row identifiers. Follow the design's failure copy. Never remove a row optimistically. The provider re-fetches after the intent finishes. A failed refresh remains unavailable even after a successful write.
- [x] Repeat focused and full Mac tests. Run Demo build with Fixture. Check both actions with the host quit, rapid repeated clicks, stale responses, failed save, sixth-row promotion, dashboard restore and expiry. Verify only the intended session changes and the next successful loads agree.

**Checkpoint 4** — Demonstrate safe state transitions using fakes. A pin cannot be cleared, stale actions cannot dismiss a changed row and the widget never calls the reply API. Apply the review rule and pause.

## Phase 5 — Local acceptance and rollback

### Task 10 · Verify the optimized build and document ownership

**Files** — Update `README.md`, `AGENTS.md` and the approved design's phase record. Use all prior suites and the two optimized configurations. No change to `install.sh` or `uninstall.sh`.

**Interfaces** — FixtureRelease for synthetic checks, Release for optional local installation, current launchd server `local.sessionbell.server` for production. No additional job.

- [x] Record a baseline checklist before installation. Run Python, System Python, Mac tests, Demo build and Release. Record exact test counts, skips and failures. Require every named test and the Node comparison to run. Confirm Release uses 8790 and a real opener, and no demo URL scheme, test hook or fixture package is active.
- [x] Run `codesign --verify --deep --strict --verbose=2 "$HOME/Library/Developer/SessionbellBuild/Build/Products/Release/Sessionbell.app"` and `codesign --verify --strict --verbose=2 "$HOME/Library/Developer/SessionbellBuild/Build/Products/Release/Sessionbell.app/Contents/PlugIns/SessionbellWidget.appex"`. Expect exit 0. Inspect both signed entitlements. Locate duplicate copies with `mdfind "kMDItemCFBundleIdentifier == 'local.sessionbell.host'"`. Check the actual running copy. Never overwrite another installation without resolving the conflict.
- [ ] Outside Xcode run the optimized fixture through manual and automatic refresh, host exit, server outage, sleep/wake, reinstall and recovery. Record wall-clock observations and distinguish requested from observed reloads. If no automatic refresh was observed, record it as unverified. Check timestamps keep advancing, a delayed zero becomes “Refresh to check”, and the older entry retains Open all and Refresh. No timing guarantee.
- [ ] Document verified steps to add, use, recover, remove and re-add the widget, supported OS, label collisions, screen-sharing exposure and hidden-session recovery. Include verified names of system controls. Preserve the existing setup for people using only the dashboard. Document the optional Swift exception and the fixture port in AGENTS.md.
- [ ] After local adoption is authorized, stop Fixture, run `launchctl kickstart -k gui/$(id -u)/local.sessionbell.server` once and check `curl --silent --show-error --fail --output /dev/null --write-out '%{http_code}' http://127.0.0.1:8790/health` returns 200. No second production server. For the approved local install, use `~/Applications/Sessionbell.app`. Copy only after checking no existing destination or competing installed copy. Launch via `open "$HOME/Applications/Sessionbell.app"` and keep build products outside Dropbox. Confirm the host and extension are the intended copy. The user adds the widget and checks a real destination, one action and Show again. Agent checks are limited to counts, headers and the synthetic suites.
- [ ] Rehearse rollback with fixtures. Remove the widget, quit the host and move only the optional app copy to Trash when requested. Existing agents, scanner and saved choices stay in place. For full server rollback compare the Phase 1 backup with current source, reverse only widget-owned changes, rerun both Python suites and restart the existing server. Verify health again.
- [ ] Apply the review rule. Record the user's result, security recheck, actual intervals, deviations and remaining unverified checks. Mark each phase complete only when its exit conditions have evidence.

**Checkpoint 5** — The user confirms Notification Center behavior and independent dashboard operation. Leave the optional widget removable with no dependency on a continuously running host.

## References for execution

- [Approved sources and project rules](./notification-center-widget.md#sources-and-project-rules) give exact guide paths and sections. `~/.agents/skills/superpowers/writing-plans/SKILL.md` §§ Plan Document Header, Task Structure and Self-Review guide this document. The shared AGENTS rules override commit steps, plan location and execution handoff.
- Phases 1 and 5 use `../general-app-knowledge/docs/macos-sandbox-protected-folders.md` §§ Two separate locks and Several copies, `macos-notarization.md` § Verify before publishing, and `macos-app-ui-labels.md` § Do this instead. Verify signatures locally. No notarization upload.
- Phase 3 uses `../general-app-knowledge/docs/design-creation-workflow.md` §§ 2–5, `designing-a-new-app.md` § The order, `macos-ui-automation-and-claude-desktop.md` § The Claude desktop app from outside, and `~/Dropbox/Configs/claude/.claude/guides/ui-design.md` §§ 1–6, 8. Keep layout B, native sizing and the existing link.
- All phases use `../general-video-knowledge-base/docs/big-project-workflow.md` §§ 1, 3–5 and `app-development-lessons.md` §§ macOS app shell, Capture and import, Xcode, XcodeGen and tests. Verify target membership, test isolation and measured results. Follow `~/Dropbox/Configs/claude/.claude/guides/coding-guidelines.md` §§ 1–4.
- Platform references for Tasks 2, 5, 7 and 9 include [Apple's widget extension guide](https://developer.apple.com/documentation/widgetkit/creating-a-widget-extension), [network requests](https://developer.apple.com/documentation/widgetkit/making-network-requests-in-a-widget-extension), [refresh budgets](https://developer.apple.com/documentation/widgetkit/keeping-a-widget-up-to-date/) and [interaction handling](https://developer.apple.com/documentation/widgetkit/adding-interactivity-to-widgets-and-live-activities).
