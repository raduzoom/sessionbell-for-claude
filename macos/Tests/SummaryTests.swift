import XCTest

/// The wire form of GET /widget.json, and the client that fetches it.
final class SummaryTests: XCTestCase {
    /// A moment just after the fixture's scan.
    private let now = Date(timeIntervalSince1970: 1_794_500_001)

    private func sample() throws -> Data {
        let url = try XCTUnwrap(Bundle(for: SummaryTests.self).url(forResource: "summary", withExtension: "json"))
        return try Data(contentsOf: url)
    }

    /// The sample with one thing changed.
    private func altered(_ change: (inout [String: Any], inout [[String: Any]]) -> Void) throws -> Data {
        var root = try XCTUnwrap(JSONSerialization.jsonObject(with: sample()) as? [String: Any])
        var rows = try XCTUnwrap(root["rows"] as? [[String: Any]])
        change(&root, &rows)
        root["rows"] = rows
        return try JSONSerialization.data(withJSONObject: root)
    }

    func testProjection() throws {
        let summary = try Summary.decode(sample(), now: now)
        XCTAssertEqual(summary.rows.count, 5)
        XCTAssertEqual(summary.total, 6)
        XCTAssertEqual(summary.working, 2)
        XCTAssertEqual(summary.generatedAt, 1_794_500_000_000)
        XCTAssertEqual(summary.rows.map(\.sessionId), ["local_a", "local_b", "local_c", "local_d", "local_e"])
        XCTAssertEqual(summary.rows.map(\.state), [.asked, .asked, .stuck, .blocked, .blocked])
        XCTAssertNil(summary.rows[0].folder)
        XCTAssertEqual(summary.workingRows, [], "six need you: no free place")
        XCTAssertEqual(summary.finishedRows, [])

        // Three need you, two are working: both get a row.
        let busy = try altered { root, rows in
            root["total"] = 3
            rows.removeLast(2)
            root["workingRows"] = [Self.working(1, "local_w1"), Self.working(2, "local_w2")]
        }
        XCTAssertEqual(try Summary.decode(busy, now: now).workingRows.map(\.sessionId), ["local_w1", "local_w2"])

        let done = try altered { root, rows in
            root["total"] = 1
            root["working"] = 0
            rows.removeLast(4)
            root["finishedRows"] = [Self.working(1, "local_f1")]
        }
        XCTAssertEqual(try Summary.decode(done, now: now).finishedRows.map(\.sessionId), ["local_f1"])

        // What the server may send, at its limits.
        let edges = try altered { _, rows in
            rows[0]["title"] = String(repeating: "a", count: 160)
            rows[0]["folder"] = String(repeating: "f", count: 24)
            rows[0]["lastActivityAt"] = 1_794_499_999_999.5
        }
        let edge = try Summary.decode(edges, now: now).rows[0]
        XCTAssertEqual(edge.folder?.count, 24)
        XCTAssertEqual(edge.lastActivityAt, 1_794_499_999_999.5)
        let empty = try altered { root, rows in
            root["total"] = 0
            root["working"] = 0
            rows = []
        }
        XCTAssertEqual(try Summary.decode(empty, now: now).rows, [])
    }

    private static func working(_ number: Int, _ id: String, title: String = "Made-up") -> [String: Any] {
        ["openId": String(repeating: "\(number)", count: 64), "sessionId": id, "title": title, "pinned": false]
    }

    /// The same care for the working rows.
    func testRefusesDoubtfulWorkingRows() throws {
        let good = Self.working(1, "local_w1")
        let cases: [(String, Int, [[String: Any]]?)] = [
            ("missing", 3, nil),
            ("too few for the free places", 3, [good]),
            ("more than the free places", 4, [good, Self.working(2, "local_w2")]),
            ("twice the same", 3, [good, good]),
            ("a needs-you id", 3, [good, Self.working(2, "local_a")]),
            ("short link id", 3, [good, ["openId": "abc", "sessionId": "local_w2", "title": "Made-up"]]),
            ("bad id", 3, [good, Self.working(2, "w2")]),
            ("empty title", 3, [good, Self.working(2, "local_w2", title: "")]),
            ("long title", 3, [good, Self.working(2, "local_w2", title: String(repeating: "a", count: 161))]),
        ]
        for (name, total, working) in cases {
            let data = try altered { root, rows in
                root["total"] = total
                rows.removeLast(5 - total)
                root["workingRows"] = working
            }
            XCTAssertThrowsError(try Summary.decode(data, now: now), name)
        }
    }

    func testRefusesDoubtfulFinishedRows() throws {
        func rows(_ numbers: ClosedRange<Int>) -> [[String: Any]] { numbers.map { Self.working($0, "local_f\($0)") } }
        let cases: [(String, Int, [[String: Any]]?)] = [
            ("missing", 1, nil),
            ("more than three", 0, rows(1...4)),
            ("more than the free places", 4, rows(1...2)),
            ("a needs-you id", 3, [Self.working(1, "local_a")]),
            ("empty title", 3, [Self.working(1, "local_f1", title: "")]),
            ("no pin field", 3, [Self.working(1, "local_f1").filter { $0.key != "pinned" }]),
        ]
        for (name, total, finished) in cases {
            let data = try altered { root, needs in
                root["total"] = total
                root["working"] = 0
                needs.removeLast(5 - total)
                root["finishedRows"] = finished
            }
            XCTAssertThrowsError(try Summary.decode(data, now: now), name)
        }
    }

    func testRefusesDoubtfulData() throws {
        let cases: [(String, (inout [String: Any], inout [[String: Any]]) -> Void)] = [
            ("schema", { root, _ in root["schema"] = 2 }),
            ("duplicate token", { _, rows in rows[1]["token"] = rows[0]["token"] }),
            ("duplicate link id", { _, rows in rows[1]["openId"] = rows[0]["openId"] }),
            ("short link id", { _, rows in rows[0]["openId"] = "abc" }),
            ("no link id", { _, rows in rows[0]["openId"] = nil }),
            ("duplicate id", { _, rows in rows[1]["sessionId"] = rows[0]["sessionId"] }),
            ("short token", { _, rows in rows[0]["token"] = "abc" }),
            ("uppercase token", { _, rows in rows[0]["token"] = String(repeating: "A", count: 64) }),
            ("id without prefix", { _, rows in rows[0]["sessionId"] = "a" }),
            ("id with a path", { _, rows in rows[0]["sessionId"] = "local_a/../b" }),
            ("id too long", { _, rows in rows[0]["sessionId"] = "local_" + String(repeating: "a", count: 81) }),
            ("total below the rows", { root, _ in root["total"] = 4 }),
            ("too few rows", { _, rows in rows.removeLast() }),
            ("six rows", { _, rows in
                var extra = rows[0]
                extra["token"] = String(repeating: "0", count: 64)
                extra["sessionId"] = "local_z"
                rows.append(extra)
            }),
            ("negative working", { root, _ in root["working"] = -1 }),
            ("scan in the future", { root, _ in root["generatedAt"] = 1_794_500_002_000 }),
            ("no scan time", { root, _ in root["generatedAt"] = 0 }),
            ("activity in the future", { _, rows in rows[0]["lastActivityAt"] = 1_794_500_002_000 }),
            ("no activity time", { _, rows in rows[0]["lastActivityAt"] = 0 }),
            ("title too long", { _, rows in rows[0]["title"] = String(repeating: "a", count: 161) }),
            ("empty title", { _, rows in rows[0]["title"] = "" }),
            ("folder too long", { _, rows in rows[0]["folder"] = String(repeating: "f", count: 25) }),
            ("folder is a path", { _, rows in rows[0]["folder"] = "a/b" }),
            ("unknown state", { _, rows in rows[0]["state"] = "working" }),
            ("missing pin", { _, rows in rows[0]["pinned"] = nil }),
        ]
        for (name, change) in cases {
            let invalid = try altered(change)
            XCTAssertThrowsError(try Summary.decode(invalid, now: now), name)
        }
        XCTAssertThrowsError(try Summary.decode(Data("[]".utf8), now: now))
        XCTAssertThrowsError(try Summary.decode(Data(), now: now))
    }

    func testSessionSettings() {
        let configuration = WidgetClient.configuration()
        XCTAssertEqual(configuration.timeoutIntervalForRequest, 3)
        XCTAssertEqual(configuration.timeoutIntervalForResource, 3)
        XCTAssertNil(configuration.urlCache)
        XCTAssertNil(configuration.httpCookieStorage)
        XCTAssertNil(configuration.urlCredentialStorage)
        XCTAssertFalse(configuration.httpShouldSetCookies)
        let proxies = configuration.connectionProxyDictionary as? [String: Int]
        for key in ["HTTPEnable", "HTTPSEnable", "SOCKSEnable", "ProxyAutoConfigEnable", "ProxyAutoDiscoveryEnable"] {
            XCTAssertEqual(proxies?[key], 0, key)
        }
    }

    func testTransport() async throws {
        let fixtureURL = URL(string: "http://127.0.0.1:8793/widget.json")!
        let good = try sample()
        let expected = try Summary.decode(good, now: now)
        let json = ["Content-Type": "application/json; charset=utf-8"]
        func snapshot(_ reply: Stub.Reply, timeout: TimeInterval = 3) async -> Snapshot {
            Stub.set(reply)
            let configuration = WidgetClient.configuration(timeout: timeout)
            configuration.protocolClasses = [Stub.self]
            let now = now
            return await WidgetClient(configuration: configuration, now: { now }).fetch()
        }

        let ready = await snapshot(.response(200, json, good))
        XCTAssertEqual(ready, .ready(expected))
        XCTAssertEqual(Stub.requested, [fixtureURL])

        let redirected = await snapshot(.redirect(URL(string: "http://127.0.0.1:8793/elsewhere")!))
        XCTAssertEqual(redirected, .unavailable)
        XCTAssertEqual(Stub.requested, [fixtureURL])

        let late = await snapshot(.response(503, json, Data(#"{"error":"late"}"#.utf8)))
        XCTAssertEqual(late, .late)

        let big = good + Data(repeating: UInt8(ascii: " "), count: 32 * 1024)
        let cases: [(String, Stub.Reply)] = [
            ("server unavailable", .response(503, json, Data(#"{"error":"unavailable"}"#.utf8))),
            ("503 without a code", .response(503, json, Data())),
            ("late on another status", .response(500, json, Data(#"{"error":"late"}"#.utf8))),
            ("not JSON", .response(200, ["Content-Type": "text/html"], good)),
            ("oversized", .response(200, json, big)),
            ("malformed", .response(200, json, Data("{".utf8))),
            ("refused", .failure(URLError(.cannotConnectToHost))),
        ]
        for (name, reply) in cases {
            let result = await snapshot(reply)
            XCTAssertEqual(result, .unavailable, name)
        }

        let started = Date()
        let hung = await snapshot(.silence, timeout: 0.3)
        XCTAssertEqual(hung, .unavailable)
        XCTAssertLessThan(Date().timeIntervalSince(started), 2)
    }
}

/// Answers the client's requests without a network.
final class Stub: URLProtocol {
    enum Reply: Sendable {
        case response(Int, [String: String], Data)
        case redirect(URL)
        case failure(URLError)
        case silence
    }

    private static let lock = NSLock()
    nonisolated(unsafe) private static var reply = Reply.silence
    nonisolated(unsafe) private static var urls: [URL] = []

    nonisolated(unsafe) private static var bodies: [Data] = []
    nonisolated(unsafe) private static var requests: [URLRequest] = []

    static var requested: [URL] { lock.withLock { urls } }
    static var sent: [(request: URLRequest, body: Data)] { lock.withLock { Array(zip(requests, bodies)) } }

    static func set(_ new: Reply) {
        lock.withLock {
            reply = new
            urls = []
            requests = []
            bodies = []
        }
    }

    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }
    override func stopLoading() {}

    override func startLoading() {
        // URLSession hands a POST's body to a protocol as a stream.
        var body = Data()
        if let stream = request.httpBodyStream {
            stream.open()
            var buffer = [UInt8](repeating: 0, count: 1024)
            while case let read = stream.read(&buffer, maxLength: buffer.count), read > 0 { body.append(buffer, count: read) }
            stream.close()
        }
        let reply = Self.lock.withLock {
            Self.urls.append(request.url!)
            Self.requests.append(request)
            Self.bodies.append(body)
            return Self.reply
        }
        switch reply {
        case let .response(status, headers, data):
            let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: nil,
                                           headerFields: headers)!
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocol(self, didLoad: data)
            client?.urlProtocolDidFinishLoading(self)
        case let .redirect(target):
            let response = HTTPURLResponse(url: request.url!, statusCode: 302, httpVersion: nil,
                                           headerFields: ["Location": target.absoluteString])!
            client?.urlProtocol(self, wasRedirectedTo: URLRequest(url: target), redirectResponse: response)
            client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
            client?.urlProtocolDidFinishLoading(self)
        case let .failure(error):
            client?.urlProtocol(self, didFailWithError: error)
        case .silence:
            break
        }
    }
}
