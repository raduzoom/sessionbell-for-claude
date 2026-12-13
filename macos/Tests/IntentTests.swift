import XCTest

/// What a press of the clock or × sends, what it is told, and which rows may be pressed at all.
final class IntentTests: XCTestCase {
    private let token = String(repeating: "a", count: 64)
    private let now = Date(timeIntervalSince1970: 1_794_500_001)
    private let json = ["Content-Type": "application/json; charset=utf-8"]

    private func client(_ reply: Stub.Reply, timeout: TimeInterval = 3) -> WidgetClient {
        Stub.set(reply)
        let configuration = WidgetClient.configuration(timeout: timeout)
        configuration.protocolClasses = [Stub.self]
        return WidgetClient(configuration: configuration)
    }

    private func store() throws -> OutcomeStore {
        let name = "IntentTests-\(UUID().uuidString)"
        let defaults = try XCTUnwrap(UserDefaults(suiteName: name))
        addTeardownBlock { UserDefaults.standard.removePersistentDomain(forName: name) }
        return OutcomeStore(defaults: defaults)
    }

    func testSubmission() async throws {
        let ok = Data(#"{"ok": true}"#.utf8)
        let saved = await client(.response(200, json, ok)).submit(.snooze, token: token)
        let (request, data) = try XCTUnwrap(Stub.sent.first)
        let body = try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: String])
        XCTAssertEqual(body.keys.sorted(), ["action", "token"])
        XCTAssertEqual(body, ["action": "snooze", "token": token])
        XCTAssertEqual(request.httpMethod, "POST")
        XCTAssertEqual(request.url?.absoluteString, "http://127.0.0.1:8793/widget/action")
        let origin = request.value(forHTTPHeaderField: "Origin")
        XCTAssertEqual(origin, "http://127.0.0.1:8793")
        XCTAssertEqual(request.value(forHTTPHeaderField: "Content-Type"), "application/json")

        let changed = await client(.response(409, json, Data(#"{"error":"changed"}"#.utf8))).submit(.dismiss, token: token)
        let timedOut = await client(.silence, timeout: 0.3).submit(.dismiss, token: token)
        let malformed = await client(.response(200, json, Data("{".utf8))).submit(.dismiss, token: token)
        let outcomes = [saved, changed, timedOut, malformed]
        XCTAssertEqual(outcomes, [.saved, .changed, .uncertain, .uncertain])

        // A lost answer is never asked for again: the save may have happened.
        let lost = await client(.failure(URLError(.networkConnectionLost))).submit(.dismiss, token: token)
        let postCount = Stub.sent.count
        XCTAssertEqual(postCount, 1)
        XCTAssertEqual(lost, .uncertain)

        let doubtful: [(String, Stub.Reply)] = [
            ("not ok", .response(200, json, Data(#"{"ok": false}"#.utf8))),
            ("not JSON", .response(200, ["Content-Type": "text/html"], ok)),
            ("oversized", .response(200, json, ok + Data(repeating: 32, count: 32 * 1024))),
            ("unavailable", .response(503, json, Data(#"{"error":"unavailable"}"#.utf8))),
            ("refused", .response(403, json, ok)),
            ("redirect", .redirect(URL(string: "http://127.0.0.1:8793/elsewhere")!)),
        ]
        for (name, reply) in doubtful {
            let outcome = await client(reply).submit(.snooze, token: token)
            XCTAssertEqual(outcome, .uncertain, name)
            XCTAssertEqual(Stub.sent.count, 1, name)
        }
    }

    func testFeedbackIsReadOnce() async throws {
        let store = try store()
        XCTAssertNil(store.take(now: now))
        await HideAction.dismiss.perform(token, client: client(.response(409, json, Data())), store: store)
        XCTAssertEqual(store.take(now: .now), .changed)
        XCTAssertNil(store.take(now: .now), "consumed")

        store.record(.uncertain, now: now)
        XCTAssertNil(store.take(now: now.addingTimeInterval(61)), "stale feedback is dropped")
        store.record(.uncertain, now: now)
        store.record(.saved, now: now)
        XCTAssertNil(store.take(now: now), "a later success leaves nothing to report")
        XCTAssertNil(store.defaults.object(forKey: OutcomeStore.key))
    }

    func testProviderShowsFeedback() async throws {
        let store = try store()
        let now = Date.now
        let summary = Provider.sample(now: now)
        let provider = Provider(fetch: { .ready(summary) }, store: store)

        store.record(.changed, now: now)
        _ = await provider.currentEntry(isPreview: false, now: now)
        _ = await provider.currentEntry(isPreview: true, now: now)
        let told = await provider.timeline(now: { now }).entries
        XCTAssertEqual(told.map(\.notice), ["Session changed. Refresh.", "Older snapshot · Refresh"])
        XCTAssertEqual(told[0].snapshot, .ready(summary), "no row is removed on our own say-so")
        let again = await provider.timeline(now: { now }).entries
        XCTAssertNil(again[0].notice)

        store.record(.uncertain, now: now)
        let failed = await Provider(fetch: { .unavailable }, store: store).timeline(now: { now }).entries
        XCTAssertEqual(failed[0].notice, "Couldn’t confirm. Refresh to check.")
        XCTAssertNil(failed[0].counts)
    }

    func testOnlySafeRowsCanBePressed() async {
        func item(_ control: RowLayout.Control) -> RowLayout {
            RowLayout(row: Provider.sample(now: now).rows[0], title: "Made-up", folder: nil, control: control)
        }
        let summary = Provider.sample(now: now)
        let current = Entry(date: now, snapshot: .ready(summary), older: false)
        XCTAssertTrue(current.canAct(on: item(.actions)))
        XCTAssertFalse(current.canAct(on: item(.pin)))
        XCTAssertFalse(current.canAct(on: item(.dashboard)))
        XCTAssertFalse(Entry(date: now, snapshot: .ready(summary), older: true).canAct(on: item(.actions)))
        // The made-up rows of the gallery have made-up tokens: nothing to press.
        let preview = await Provider(fetch: { .unavailable }).currentEntry(isPreview: true, now: now)
        XCTAssertFalse(preview.canAct(on: item(.actions)))
    }
}
