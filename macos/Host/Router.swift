import Foundation

/// Turns a widget link into one of three places. A link only ever names a row by its link id: nothing in it is
/// opened, and nothing is found by position or title.
enum Router {
    enum Destination: Equatable, Sendable {
        case session(String)
        case dashboard
        case help
    }

    static func destination(for url: URL, fetch: @Sendable () async -> Snapshot) async -> Destination {
        // Whole-string matches: a query, fragment, user, port or extra path all fail.
        let address = url.absoluteString
        if address == "\(Environment.scheme)://all" { return .dashboard }
        let prefix = "\(Environment.scheme)://row/"
        guard address.hasPrefix(prefix) else { return .help }
        let openId = String(address.dropFirst(prefix.count))
        guard Summary.Row.isToken(openId), case let .ready(summary) = await fetch() else { return .help }
        let matches = summary.rows.filter { $0.openId == openId }.map(\.sessionId)
            + summary.extras.filter { $0.openId == openId }.map(\.sessionId)
        return matches.count == 1 ? .session(matches[0]) : .help
    }

    /// The dashboard installed as a Chrome app. Chrome derives this id from the app's own address, so it is the
    /// same on every Mac.
    static let webAppID = "com.google.Chrome.app.iboagkmlcmmfaeilbkogjlpleldijjba"

    /// The app to open a destination in, or nil for the default handler.
    static func webApp(for destination: Destination, locate: (String) -> URL?) -> URL? {
        destination == .dashboard ? locate(webAppID) : nil
    }

    /// False when nothing was opened.
    static func open(_ destination: Destination, using opener: (URL) -> Bool) -> Bool {
        let address: String
        switch destination {
        case .session(let id): address = "claude://claude.ai/epitaxy/\(id)"        // server.py's LINK_PREFIX
        case .dashboard: address = "\(Environment.baseURL.absoluteString)/#project=all&sub=all"
        case .help: return false
        }
        guard let url = URL(string: address) else { return false }
        return opener(url)
    }
}
