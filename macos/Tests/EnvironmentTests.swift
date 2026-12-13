import XCTest

final class EnvironmentTests: XCTestCase {
    /// The fixture build must never reach the real dashboard or claim the real app's links.
    func test_fixtureIsolation() {
        XCTAssertEqual(Environment.baseURL.port, 8793)
        XCTAssertEqual(Environment.scheme, "sessionbell-demo")
        XCTAssertEqual(Environment.kind, "local.sessionbell.demo.widget")
    }
}
