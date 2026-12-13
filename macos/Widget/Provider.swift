import Foundation
import WidgetKit

struct Entry: TimelineEntry, Equatable, Sendable {
    let date: Date
    let snapshot: Snapshot
    /// Shown late enough that the list may have changed: no actions, no calm zero.
    let older: Bool
    /// A click that didn't save, or may not have.
    var feedback: Outcome?
    /// Made-up rows for the gallery: nothing in them can be pressed.
    var sample = false

    func canAct(on item: RowLayout) -> Bool {
        guard case .ready = snapshot else { return false }
        return !older && !sample && item.control == .actions
    }

    /// The line under the name, or nil when there is nothing it can safely say.
    var counts: String? {
        guard case let .ready(summary) = snapshot else { return nil }
        let working = "\(summary.working) working"
        if summary.total == 0 {
            if older { return "Refresh to check" }
            return summary.working > 0 ? working : nil
        }
        let needs = "\(summary.total) \(summary.total == 1 ? "needs" : "need") you"
        return older && summary.working == 0 ? needs : "\(needs) · \(working)"
    }

    /// The footer link, with the full count however few rows fit.
    var openAll: String {
        guard case let .ready(summary) = snapshot, summary.total > 0 else { return "Open all" }
        return "Open all (\(summary.total))"
    }

    var notice: String? {
        switch feedback {
        case .changed: return "Session changed. Refresh."
        case .uncertain: return "Couldn’t confirm. Refresh to check."
        case .saved, nil: break
        }
        switch snapshot {
        case .ready(let summary):
            if older { return "Older snapshot · Refresh" }
            return summary.total == 0 ? "Nothing needs you right now" : nil
        case .late: return "The last scan is late"
        case .unavailable: return "Sessionbell is unavailable"
        }
    }
}

struct Provider: TimelineProvider {
    /// Both the age at which a list is marked old and the wait before asking again. macOS decides the real times.
    static let refreshAfter: TimeInterval = 300

    var fetch: @Sendable () async -> Snapshot = { await WidgetClient().fetch() }
    var store = OutcomeStore()

    static func entries(for snapshot: Snapshot, now: Date) -> [Entry] {
        let current = Entry(date: now, snapshot: snapshot, older: false)
        guard case .ready = snapshot else { return [current] }
        return [current, Entry(date: now + refreshAfter, snapshot: snapshot, older: true)]
    }

    func currentEntry(isPreview: Bool, now: Date) async -> Entry {
        if isPreview { return Entry(date: now, snapshot: .ready(Self.sample(now: now)), older: false, sample: true) }
        return Entry(date: now, snapshot: await fetch(), older: false)
    }

    func timeline(now: @Sendable () -> Date = { .now }) async -> Timeline<Entry> {
        let snapshot = await fetch()
        let shown = now()
        var entries = Self.entries(for: snapshot, now: shown)
        entries[0].feedback = store.take(now: shown)
        return Timeline(entries: entries, policy: .after(shown + Self.refreshAfter))
    }

    func placeholder(in context: Context) -> Entry {
        Entry(date: .now, snapshot: .ready(Self.sample(now: .now)), older: false, sample: true)
    }

    func getSnapshot(in context: Context, completion: @escaping @Sendable (Entry) -> Void) {
        let isPreview = context.isPreview
        Task { completion(await currentEntry(isPreview: isPreview, now: .now)) }
    }

    func getTimeline(in context: Context, completion: @escaping @Sendable (Timeline<Entry>) -> Void) {
        Task { completion(await timeline()) }
    }

    /// Made-up rows for the widget gallery.
    static func sample(now: Date) -> Summary {
        let scanned = Int64((now.timeIntervalSince1970 - 120) * 1000)
        let made: [(String, Summary.Row.State, Int)] = [
            ("Website redesign", .asked, 8), ("Weekly digest", .asked, 25), ("Database migration", .stuck, 42),
            ("Export pipeline", .blocked, 60), ("Checkout polish", .blocked, 180),
        ]
        let rows = made.enumerated().map { number, row in
            Summary.Row(token: String(repeating: "\(number)", count: 64),
                        openId: String(repeating: "\(number)", count: 64), sessionId: "local_sample\(number)",
                        title: row.0, state: row.1, lastActivityAt: Double(scanned - Int64(row.2) * 60_000),
                        pinned: false, folder: nil)
        }
        return Summary(schema: 1, generatedAt: scanned, total: 6, working: 2, rows: rows)
    }
}
