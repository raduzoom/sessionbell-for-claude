import AppKit
import SwiftUI
import XCTest

final class WidgetViewTests: XCTestCase {
    private let font = NSFont.systemFont(ofSize: 13, weight: .medium)
    /// The space a large widget leaves for rows, and a shorter one.
    private let width: CGFloat = 312
    private let height: CGFloat = 230

    private func row(_ number: Int, _ title: String, folder: String? = nil, pinned: Bool = false,
                     state: Summary.Row.State = .asked) -> Summary.Row {
        Summary.Row(token: String(repeating: "\(number)", count: 64),
                    openId: String(repeating: "\(number)", count: 64), sessionId: "local_\(number)", title: title,
                    state: state, lastActivityAt: 1_794_499_520_000, pinned: pinned, folder: folder)
    }

    private func layout(_ rows: [Summary.Row], width: CGFloat? = nil, height: CGFloat? = nil) -> [RowLayout] {
        RowLayout.make(rows: rows, width: width ?? self.width, height: height ?? self.height, font: font)
    }

    private func controls(_ rows: [Summary.Row], width: CGFloat? = nil) -> [RowLayout.Control] {
        layout(rows, width: width).map(\.control)
    }

    func testDensityAndPrivacy() {
        let five = (1...5).map { row($0, ["Website redesign", "Weekly digest", "Database migration",
                                          "Export pipeline", "Checkout polish"][$0 - 1], folder: "repo-\($0)") }
        let normal = layout(five)
        XCTAssertEqual(normal.count, 5)
        XCTAssertEqual(normal.map(\.title), five.map(\.title))
        XCTAssertEqual(normal.map(\.control), Array(repeating: .actions, count: 5))
        XCTAssertEqual(normal.map(\.folder), Array(repeating: nil, count: 5), "unique rows show no folder")

        let compact = layout(five, height: 130)
        XCTAssertLessThan(compact.count, 5)
        XCTAssertGreaterThan(compact.count, 0)
        XCTAssertLessThanOrEqual(CGFloat(compact.count) * RowLayout.rowHeight(font: font), 130, "whole rows only")
        let larger = RowLayout.make(rows: five, width: width, height: height, font: .systemFont(ofSize: 20))
        XCTAssertLessThan(larger.count, 5)

        let pinned = layout([row(1, "Same", pinned: true), row(2, "Same")])
        XCTAssertEqual(pinned[0].control, .pin)
        XCTAssertEqual(pinned[1].control, .dashboard)
    }

    func testLookalikes() {
        // Identical titles are told apart by folder, or not acted on at all.
        let told = layout([row(1, "Same", folder: "alpha"), row(2, "Same", folder: "beta"), row(3, "Other", folder: "g")])
        XCTAssertEqual(told.map(\.control), [.actions, .actions, .actions])
        XCTAssertEqual(told.map(\.folder), ["alpha", "beta", nil])

        let equal = layout([row(1, "Same", folder: "alpha"), row(2, "Same", folder: "alpha"),
                            row(3, "Same", folder: "beta")])
        XCTAssertEqual(equal.map(\.control), [.dashboard, .dashboard, .actions])
        XCTAssertEqual(equal.map(\.folder), [nil, nil, "beta"])

        XCTAssertEqual(controls([row(1, "Same"), row(2, "Same")]), [.dashboard, .dashboard])
        XCTAssertEqual(controls([row(1, "Same", folder: "alpha"), row(2, "Same")]), [.dashboard, .dashboard])

        // What the server calls alike: the same first 24 code points, however they are written.
        let start = "Migrate the billing data"
        XCTAssertEqual(start.count, 24)
        XCTAssertEqual(controls([row(1, start + " to v2"), row(2, start + " to v3")]), [.dashboard, .dashboard])
        XCTAssertEqual(controls([row(1, "Weekly digest"), row(2, "Week\u{200B}ly  DIGEST")]), [.dashboard, .dashboard])
        XCTAssertEqual(controls([row(1, "Caf\u{E9} menu"), row(2, "Cafe\u{301} menu")]), [.dashboard, .dashboard])
    }

    func testClipping() {
        let long = "Rework the onboarding flow for new teams"
        let cut = layout([row(1, long)])[0].title
        XCTAssertEqual(cut, "Rework the onboarding fl…", "24 code points, then the ellipsis")

        // Never half of a grapheme, and invisible joiners don't count against the 24.
        let family = "👨‍👩‍👧‍👦"
        let title = layout([row(1, "Twenty-one letters he" + family + "tail")])[0].title
        XCTAssertEqual(title, "Twenty-one letters he…")
        let joined = layout([row(1, "Zero\u{200B}width stays out of count")])[0].title
        XCTAssertEqual(joined, "Zero\u{200B}width stays out of c…")

        // Titles that only run together when the widget is narrow.
        let pair = [row(1, "Payment retries A"), row(2, "Payment retries B")]
        XCTAssertEqual(controls(pair), [.actions, .actions])
        let narrow = layout(pair, width: 160)
        XCTAssertEqual(narrow[0].title, narrow[1].title)
        XCTAssertEqual(narrow.map(\.control), [.dashboard, .dashboard])

        // Folders that are only distinct past what fits.
        let clipped = [row(1, "Same", folder: "marketing-website-one"), row(2, "Same", folder: "marketing-website-two")]
        XCTAssertEqual(controls(clipped), [.actions, .actions])
        XCTAssertEqual(controls(clipped, width: 190), [.dashboard, .dashboard])
    }

    /// A folder judged distinct must be drawn whole: if the view cut it again, two rows could read the same.
    func testShownFoldersFitTheLine() {
        let small = RowLayout.secondaryFont(font)
        let bold = NSFont.systemFont(ofSize: small.pointSize, weight: .semibold)
        func length(_ text: String, _ font: NSFont) -> CGFloat {
            ceil((text as NSString).size(withAttributes: [.font: font]).width)
        }
        // Icon, gap, the state word in semibold, gap, "· folder": what the view draws.
        let pairs = [("marketing-website-one", "marketing-website-two"), ("项目甲乙丙丁戊己庚辛壬癸", "项目甲乙丙丁戊己庚辛壬子"),
                     ("WWWWWWWWWWWWa", "WWWWWWWWWWWWb")]
        for (first, second) in pairs {
            for width in stride(from: CGFloat(150), through: 330, by: 1) {
                let rows = [row(1, "Same", folder: first, state: .blocked), row(2, "Same", folder: second, state: .blocked)]
                for item in layout(rows, width: width) {
                    guard let folder = item.folder else { continue }
                    let line = RowLayout.iconWidth + 4 + length("Blocked", bold) + 4 + length("· " + folder, small)
                    XCTAssertLessThanOrEqual(line, width - RowLayout.controlsWidth, "\(folder) at \(width)")
                }
            }
        }
    }

    /// Each section has a small heading, and the headings come out of the same height as the rows.
    func testSectionsShareTheHeightWithTheirHeadings() {
        func plain(_ prefix: String, _ count: Int) -> [Summary.Extra] {
            (0..<count).map {
                Summary.Extra(openId: String(repeating: "\($0)", count: 64), sessionId: "local_\(prefix)\($0)",
                              title: $0 == 0 ? "A made-up title far too long to show in full" : "Made-up \($0)")
            }
        }
        func shown(_ needs: Int, _ working: Int, _ finished: Int, height: CGFloat? = nil) -> [Int] {
            let sections = RowLayout.sections(rows: (0..<needs).map { row($0 + 1, "Made-up \($0)") },
                                              working: plain("w", working), finished: plain("f", finished),
                                              width: width, height: height ?? self.height, font: font)
            return [sections.needs.count, sections.working.count, sections.finished.count]
        }
        let line = RowLayout.rowHeight(font: font), head = RowLayout.headingHeight
        XCTAssertEqual(shown(1, 2, 2), [1, 2, 2], "five rows and three headings fit a large widget")
        XCTAssertEqual(shown(5, 0, 0), [5, 0, 0])
        XCTAssertEqual(shown(0, 2, 3), [0, 2, 3])
        XCTAssertEqual(shown(2, 2, 1, height: 3 * line + 2 * head), [2, 1, 0])
        XCTAssertEqual(shown(2, 2, 1, height: 2 * line + 2 * head), [2, 0, 0], "no heading without a row under it")
        XCTAssertEqual(shown(0, 1, 0, height: line), [0, 0, 0])
        let sections = RowLayout.sections(rows: [], working: plain("w", 1), finished: [], width: width,
                                          height: height, font: font)
        XCTAssertTrue(sections.working[0].title.hasSuffix("…"))
        // A pin takes room from the title beside it.
        var pinned = plain("w", 1)[0]
        pinned.pinned = true
        let beside = RowLayout.sections(rows: [], working: [pinned], finished: [], width: 150, height: height, font: font)
        let alone = RowLayout.sections(rows: [], working: plain("w", 1), finished: [], width: 150, height: height,
                                       font: font)
        XCTAssertLessThan(beside.working[0].title.count, alone.working[0].title.count)
    }

    func testWording() {
        let now = Date(timeIntervalSince1970: 1_794_500_000)
        XCTAssertEqual(RowLayout.age(since: 1_794_499_520_000, now: now), "8m")
        XCTAssertEqual(RowLayout.age(since: 1_794_496_400_000, now: now), "1h")
        XCTAssertEqual(RowLayout.age(since: 1_794_300_000_000, now: now), "2d")
        XCTAssertEqual(RowLayout.age(since: 1_794_500_000_500, now: now), "0m")
        func openAll(_ snapshot: Snapshot) -> String { Entry(date: now, snapshot: snapshot, older: false).openAll }
        var summary = Provider.sample(now: now)
        XCTAssertEqual(openAll(.ready(summary)), "Open all (6)", "the full count, however few rows fit")
        summary = Summary(schema: 1, generatedAt: summary.generatedAt, total: 0, working: 0, rows: [])
        XCTAssertEqual(openAll(.ready(summary)), "Open all")
        XCTAssertEqual(openAll(.late), "Open all")
        XCTAssertEqual(openAll(.unavailable), "Open all")
    }

    /// Draws every state with made-up rows. With RENDER_DIR set, the pictures are kept for a look.
    @MainActor
    func testRenders() throws {
        let now = Date()
        let sample = Provider.sample(now: now)
        var mixed = sample.rows
        mixed[0] = Summary.Row(token: mixed[0].token, openId: mixed[0].openId, sessionId: mixed[0].sessionId,
                               title: "Rework the onboarding flow for new teams", state: .asked,
                               lastActivityAt: mixed[0].lastActivityAt, pinned: true, folder: nil)
        mixed[1] = row(1, "Weekly digest", folder: "newsletter")
        mixed[2] = row(2, "Weekly digest", folder: "intranet", state: .stuck)
        mixed[3] = row(3, "Export pipeline", state: .blocked)
        mixed[4] = row(4, "Export pipeline", state: .blocked)
        func summary(_ rows: [Summary.Row], total: Int, working: Int) -> Summary {
            Summary(schema: 1, generatedAt: sample.generatedAt, total: total, working: working, rows: rows)
        }
        var some = summary(Array(sample.rows.prefix(3)), total: 3, working: 2)
        some.workingRows = [("1", "Release notes"), ("2", "Search indexing")].map {
            Summary.Extra(openId: String(repeating: $0.0, count: 64), sessionId: "local_w\($0.0)", title: $0.1)
        }
        var done = summary([], total: 0, working: 2)
        done.workingRows = some.workingRows
        done.finishedRows = [("3", "Invoice export"), ("4", "Settings screen"), ("5", "Error messages")].map {
            Summary.Extra(openId: String(repeating: $0.0, count: 64), sessionId: "local_f\($0.0)", title: $0.1)
        }
        var pins = done
        pins.workingRows[1].pinned = true
        pins.finishedRows[0].pinned = true
        let states: [(String, Entry)] = [
            ("pinned", Entry(date: now, snapshot: .ready(pins), older: false)),
            ("finished", Entry(date: now, snapshot: .ready(done), older: false)),
            ("working", Entry(date: now, snapshot: .ready(some), older: false)),
            ("busy", Entry(date: now, snapshot: .ready(sample), older: false)),
            ("lookalikes", Entry(date: now, snapshot: .ready(summary(mixed, total: 7, working: 0)), older: false)),
            ("older", Entry(date: now, snapshot: .ready(sample), older: true)),
            ("empty", Entry(date: now, snapshot: .ready(summary([], total: 0, working: 2)), older: false)),
            ("empty-older", Entry(date: now, snapshot: .ready(summary([], total: 0, working: 0)), older: true)),
            ("late", Entry(date: now, snapshot: .late, older: false)),
            ("unavailable", Entry(date: now, snapshot: .unavailable, older: false)),
        ]
        let folder = ProcessInfo.processInfo.environment["RENDER_DIR"].map { URL(fileURLWithPath: $0) }
        for (name, entry) in states {
            for (mode, appearance) in [("light", NSAppearance.Name.aqua), ("dark", .darkAqua)] {
                let view = NSHostingView(rootView: WidgetView(entry: entry).padding(16)
                    .frame(width: 344, height: 360)
                    .background(Color(nsColor: .windowBackgroundColor)))
                view.appearance = NSAppearance(named: appearance)
                view.frame = NSRect(x: 0, y: 0, width: 344, height: 360)
                let window = NSWindow(contentRect: view.frame, styleMask: .borderless, backing: .buffered, defer: false)
                window.contentView = view
                view.layoutSubtreeIfNeeded()
                RunLoop.main.run(until: Date(timeIntervalSinceNow: 0.05))
                let picture = try XCTUnwrap(view.bitmapImageRepForCachingDisplay(in: view.bounds))
                view.cacheDisplay(in: view.bounds, to: picture)
                let png = try XCTUnwrap(picture.representation(using: .png, properties: [:]))
                if let folder { try png.write(to: folder.appending(path: "\(name)-\(mode).png")) }
            }
        }
    }
}
