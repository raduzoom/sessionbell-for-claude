import Foundation

/// Where this build talks, and what it is called. Fixed at compile time: nothing at run time can point a
/// production build anywhere else. Debug and FixtureRelease define `WIDGET_FIXTURE`.
///
/// In SwiftUI files, write `@SwiftUI.Environment` for the property wrapper: this name hides it.
enum Environment {
#if WIDGET_FIXTURE
    /// The fake service, `tools/widget_fixture.py`.
    static let baseURL = URL(string: "http://127.0.0.1:8793")!
    static let scheme = "sessionbell-demo"
    static let kind = "local.sessionbell.demo.widget"
#else
    static let baseURL = URL(string: "http://127.0.0.1:8790")!
    static let scheme = "sessionbell"
    static let kind = "local.sessionbell.host.widget"
#endif
}
