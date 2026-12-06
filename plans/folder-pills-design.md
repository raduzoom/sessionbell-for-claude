# Folder pills over list rows: design (2026-12-02)

## What and why

Each list row gets a small pill above it with the session's folder name (e.g. `gutenberg-writer`), so you can
see where a session comes from without reading the two-letter avatar. Rows from the same folder in the same
section share one pill, so several sessions in one folder read as one group.

## Decided by the user

- The pill shows the folder name (`card.repo`), above the row.
- Rows are grouped only inside one section (Needs you, Working, Quieter, …); the same folder in two
  sections gets a pill in each.
- Same-folder rows in a section are moved together (2026-12-02). The group goes where its most urgent row
  is now; inside the group the rows keep their urgency order.
- Page only: no scanner or `status.json` change.

## Approaches

- **Page only (picked):** regroup in `view()` before `v.nav` is built, so arrow keys follow the order on
  screen, and add the pill in `listView()`. The scanner and the page and scanner hide rules stay as they are.
- Scanner sorts `status.json` (dropped): the page re-applies snoozes, dismissals and pins and reorders
  anyway, so the two sides would have to stay in step for no gain.
- CSS only (dropped): CSS can't move rows, so groups couldn't come together.

## Claude's calls (the user can change them)

- Group key: `repo` with the ` (worktree)` suffix removed, so worktrees join their folder. An empty `repo`
  gets no pill and groups with nothing.
- Applies to Needs you (main rows), Working, Stale, Quieter and Caught up. Not to scheduled rows (their own
  one-line style) or Hidden rows (their own layout).
- A folder with one row in a section still gets its pill.
- In every view, single project and All projects alike (one project covers several folders).
- Look: small grey pill with a dot in the project's avatar colour, the folder name in it; `aria-hidden`
  (the row's avatar and title already say where it is); not clickable. A pill never shows inside the
  selected-row highlight.

## Not changing

- Counts, badges, banners, Dock badge, the tab title.
- The scanner, `status.json`, `state.json`, `tests/test_page_rule.py` hide rules.

## Left to the builder

- Exact spacing and type size, within the approved design's tokens in `index.html`.
- Snapshot updates in `tools/snapshot.py` so the made-up data shows a group of two (Working already has
  two cards from one folder in some fixtures; check). Visual checks use the snapshots only, never the live
  page. Update `CLAUDE.md`/`AGENTS.md` with a short "Folder pills" section once built.
