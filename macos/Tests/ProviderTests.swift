import WidgetKit
import XCTest

final class ProviderTests: XCTestCase {
    private let now = Date(timeIntervalSince1970: 1_794_500_001)

    private func summary(total: Int = 6, working: Int = 2) -> Summary {
        let rows = (0..<min(total, 5)).map { number in
            Summary.Row(token: String(repeating: "\(number)", count: 64),
                    openId: String(repeating: "\(number)", count: 64), sessionId: "local_\(number)",
                        title: "Made-up \(number)", state: .asked, lastActivityAt: 1_794_499_000_000,
                        pinned: false, folder: nil)
        }
        return Summary(schema: 1, generatedAt: 1_794_500_000_000, total: total, working: working, rows: rows)
    }

    func testAge() {
        let entries = Provider.entries(for: .ready(summary()), now: now)
        XCTAssertEqual(entries.map(\.older), [false, true])
        XCTAssertEqual(entries[0].date, now)
        XCTAssertEqual(entries[1].date.timeIntervalSince(now), 300)
        XCTAssertEqual(entries[1].snapshot, .ready(summary()))
        for failed in [Snapshot.late, .unavailable] {
            let single = Provider.entries(for: failed, now: now)
            XCTAssertEqual(single.map(\.snapshot), [failed])
            XCTAssertEqual(single.map(\.older), [false])
        }
    }

    func testCopy() {
        func words(_ snapshot: Snapshot, older: Bool = false) -> [String?] {
            let entry = Entry(date: now, snapshot: snapshot, older: older)
            return [entry.counts, entry.notice]
        }
        XCTAssertEqual(words(.ready(summary())), ["6 need you · 2 working", nil])
        XCTAssertEqual(words(.ready(summary(total: 1, working: 0))), ["1 needs you · 0 working", nil])
        XCTAssertEqual(words(.ready(summary(total: 0))), ["2 working", "Nothing needs you right now"])
        XCTAssertEqual(words(.ready(summary(total: 0, working: 0))), [nil, "Nothing needs you right now"])
        // An old snapshot never says a calm zero.
        XCTAssertEqual(words(.ready(summary()), older: true), ["6 need you · 2 working", "Older snapshot · Refresh"])
        XCTAssertEqual(words(.ready(summary(working: 0)), older: true), ["6 need you", "Older snapshot · Refresh"])
        XCTAssertEqual(words(.ready(summary(total: 0)), older: true), ["Refresh to check", "Older snapshot · Refresh"])
        // Neither does a failure.
        XCTAssertEqual(words(.late), [nil, "The last scan is late"])
        XCTAssertEqual(words(.unavailable), [nil, "Sessionbell is unavailable"])
    }

    func testFetching() async {
        let calls = Counter()
        let summary = summary()
        let provider = Provider(fetch: {
            await calls.add()
            return .ready(summary)
        })

        let preview = await provider.currentEntry(isPreview: true, now: now)
        var count = await calls.value
        XCTAssertEqual(count, 0, "a gallery preview must not touch the network")
        guard case let .ready(sample) = preview.snapshot else { return XCTFail("preview has no sample") }
        XCTAssertEqual(sample.rows.count, 5)
        XCTAssertEqual(sample.generatedAt, Int64((now.timeIntervalSince1970 - 120) * 1000))

        let current = await provider.currentEntry(isPreview: false, now: now)
        count = await calls.value
        XCTAssertEqual(count, 1)
        XCTAssertEqual(current.snapshot, .ready(summary))

        let timeline = await provider.timeline(now: { [now] in now })
        count = await calls.value
        XCTAssertEqual(count, 2, "one fetch per timeline")
        XCTAssertEqual(timeline.entries.map(\.older), [false, true])
        XCTAssertEqual(timeline.policy, .after(now.addingTimeInterval(300)))

        let failed = await Provider(fetch: { .unavailable }).timeline(now: { [now] in now })
        XCTAssertEqual(failed.entries.count, 1)
        XCTAssertEqual(failed.policy, .after(now.addingTimeInterval(300)))
    }
}

private actor Counter {
    private(set) var value = 0
    func add() { value += 1 }
}
