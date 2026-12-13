import XCTest

final class RouterTests: XCTestCase {
    private let token = String(repeating: "2", count: 64)          // row 2's link id
    private let actionToken = String(repeating: "b", count: 64)     // and its buttons' token

    private func row(_ number: Int, _ id: String, title: String = "Same title") -> Summary.Row {
        Summary.Row(token: String(repeating: ["a", "b", "c", "d"][number], count: 64),
                    openId: String(repeating: "\(number)", count: 64), sessionId: id, title: title, state: .asked,
                    lastActivityAt: 1_794_499_520_000, pinned: false, folder: nil)
    }

    private func ready(_ rows: [Summary.Row]) -> Snapshot {
        .ready(Summary(schema: 1, generatedAt: 1_794_500_000_000, total: rows.count, working: 0, rows: rows))
    }

    private func destination(_ text: String, _ snapshot: Snapshot) async -> Router.Destination {
        await Router.destination(for: URL(string: text)!, fetch: { snapshot })
    }

    func testOpenByLinkId() async {
        // The rows have moved and share a title since the click: only the link id counts.
        let reordered = ready([row(3, "local_a"), row(1, "local_b"), row(2, "local_c")])
        let destination = await destination("sessionbell-demo://row/\(token)", reordered)
        XCTAssertEqual(destination, .session("local_c"))
        var opened: [String] = []
        let done = Router.open(destination) { url in
            opened.append(url.absoluteString)
            return true
        }
        XCTAssertTrue(done)
        XCTAssertEqual(opened, ["claude://claude.ai/epitaxy/local_c"])
    }

    /// Saves elsewhere change every action token; the link drawn before them still opens its session.
    func testLinkOutlivesNewActionTokens() async {
        let drawn = row(2, "local_c")
        let later = Summary.Row(token: String(repeating: "f", count: 64), openId: drawn.openId, sessionId: "local_c",
                                title: "Renamed", state: .stuck, lastActivityAt: 1_794_499_999_000, pinned: false,
                                folder: nil)
        let destination = await destination("sessionbell-demo://\(drawn.route)", ready([later]))
        XCTAssertEqual(destination, .session("local_c"))
    }

    func testOpenAWorkingRow() async {
        let busy = Summary.Extra(openId: String(repeating: "9", count: 64), sessionId: "local_w", title: "Made-up")
        var summary = Summary(schema: 1, generatedAt: 1_794_500_000_000, total: 0, working: 1, rows: [])
        summary.workingRows = [busy]
        let destination = await destination("sessionbell-demo://\(busy.route)", .ready(summary))
        XCTAssertEqual(destination, .session("local_w"))
        summary.finishedRows = [Summary.Extra(openId: String(repeating: "8", count: 64), sessionId: "local_f",
                                              title: "Made-up")]
        let finished = await self.destination("sessionbell-demo://\(summary.finishedRows[0].route)", .ready(summary))
        XCTAssertEqual(finished, .session("local_f"))
    }

    /// "Open all" goes to the installed web app when there is one; a session link never does.
    func testDashboardInItsWebApp() {
        let installed = URL(fileURLWithPath: "/made-up/Sessionbell.app")
        var asked: [String] = []
        func locate(_ id: String) -> URL? {
            asked.append(id)
            return installed
        }
        XCTAssertEqual(Router.webApp(for: .dashboard, locate: locate), installed)
        XCTAssertEqual(asked, ["com.google.Chrome.app.iboagkmlcmmfaeilbkogjlpleldijjba"])
        XCTAssertNil(Router.webApp(for: .session("local_c"), locate: locate))
        XCTAssertNil(Router.webApp(for: .help, locate: locate))
        XCTAssertNil(Router.webApp(for: .dashboard, locate: { _ in nil }), "not installed: the browser")
    }

    func testDashboard() async {
        let destination = await destination("sessionbell-demo://all", .unavailable)
        XCTAssertEqual(destination, .dashboard)
        var opened: [String] = []
        _ = Router.open(destination) { url in
            opened.append(url.absoluteString)
            return true
        }
        XCTAssertEqual(opened, ["http://127.0.0.1:8793/#project=all&sub=all"])
    }

    func testRefusals() async {
        let good = ready([row(2, "local_c")])
        let cases: [(String, String, Snapshot)] = [
            ("unavailable", "sessionbell-demo://row/\(token)", .unavailable),
            ("late", "sessionbell-demo://row/\(token)", .late),
            ("vanished", "sessionbell-demo://row/\(token)", ready([row(1, "local_a")])),
            ("duplicate", "sessionbell-demo://row/\(token)", ready([row(2, "local_a"), row(2, "local_b")])),
            ("an action token", "sessionbell-demo://row/\(actionToken)", good),
            ("short token", "sessionbell-demo://row/abc", good),
            ("no token", "sessionbell-demo://row/", good),
            ("position", "sessionbell-demo://row/1", good),
            ("wrong scheme", "sessionbell://row/\(token)", good),
            ("extra path", "sessionbell-demo://row/\(token)/x", good),
            ("trailing slash", "sessionbell-demo://row/\(token)/", good),
            ("query", "sessionbell-demo://row/\(token)?x=1", good),
            ("fragment", "sessionbell-demo://row/\(token)#x", good),
            ("credentials", "sessionbell-demo://user:pass@row/\(token)", good),
            ("port", "sessionbell-demo://row:80/\(token)", good),
            ("nested url", "sessionbell-demo://row/https%3A%2F%2Fexample.com", good),
            ("encoded token", "sessionbell-demo://row/%32" + token.dropFirst(), good),
            ("all with a query", "sessionbell-demo://all?url=https://example.com", good),
            ("unknown route", "sessionbell-demo://open/local_c", good),
            ("web link", "https://example.com/row/\(token)", good),
        ]
        var opened: [URL] = []
        for (name, text, snapshot) in cases {
            let destination = await destination(text, snapshot)
            XCTAssertEqual(destination, .help, name)
            XCTAssertFalse(Router.open(destination) { opened.append($0); return true }, name)
        }
        XCTAssertTrue(opened.isEmpty)
    }

    /// A link that isn't a row's never causes a request.
    func testNoRequestForBadLinks() async {
        for text in ["sessionbell-demo://all", "sessionbell-demo://row/abc", "sessionbell://row/\(token)"] {
            _ = await Router.destination(for: URL(string: text)!) {
                XCTFail("fetched for \(text)")
                return .unavailable
            }
        }
    }

    func testOpenerFailure() {
        XCTAssertFalse(Router.open(.session("local_c")) { _ in false })
    }
}
