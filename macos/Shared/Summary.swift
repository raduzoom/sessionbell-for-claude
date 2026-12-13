import Foundation

/// The body of GET /widget.json, as server.py's `widget_summary` writes it.
struct Summary: Decodable, Equatable, Sendable {
    let schema: Int
    /// When the scanner produced this, in epoch milliseconds.
    let generatedAt: Int64
    let total: Int
    let working: Int
    let rows: [Row]
    /// Working sessions in the places `rows` leaves free.
    var workingRows: [Extra] = []
    /// Quieter and Caught up sessions in the places still free.
    var finishedRows: [Extra] = []

    /// A row with a title to open and nothing to act on.
    struct Extra: Decodable, Equatable, Sendable {
        let openId: String
        let sessionId: String
        let title: String
        var pinned = false

        var route: String { "row/\(openId)" }
    }

    struct Row: Decodable, Equatable, Sendable {
        enum State: String, Decodable, Sendable { case asked, stuck, blocked }

        /// Names this exact card for the buttons; any save makes it stale.
        let token: String
        /// Names the session for its title link; saves leave it alone.
        let openId: String
        let sessionId: String
        let title: String
        let state: State
        /// Epoch milliseconds, fraction included.
        let lastActivityAt: Double
        let pinned: Bool
        /// Sent only when two titles look alike.
        let folder: String?
    }

    /// The limits below are the server's.
    static let maxRows = 5
    static let maxFinished = 3

    var extras: [Extra] { workingRows + finishedRows }
    static let maxTitle = 160
    static let maxFolder = 24

    struct Doubtful: Error {}

    /// Throws on anything the server can't have meant: a doubtful answer is never shown as a list.
    static func decode(_ data: Data, now: Date) throws -> Summary {
        let summary = try JSONDecoder().decode(Summary.self, from: data)
        guard summary.isSound(at: now.timeIntervalSince1970 * 1000) else { throw Doubtful() }
        return summary
    }

    private func isSound(at now: Double) -> Bool {
        schema == 1 && generatedAt > 0 && Double(generatedAt) <= now && working >= 0
            && total >= 0 && rows.count == min(Self.maxRows, total)
            && workingRows.count == min(Self.maxRows - rows.count, working)
            && Set(rows.map(\.token)).count == rows.count
            && finishedRows.count <= min(Self.maxFinished, Self.maxRows - rows.count - workingRows.count)
            && Set(rows.map(\.openId) + extras.map(\.openId)).count == rows.count + extras.count
            && Set(rows.map(\.sessionId) + extras.map(\.sessionId)).count == rows.count + extras.count
            && rows.allSatisfy { $0.isSound(at: now) } && extras.allSatisfy(\.isSound)
    }
}

extension Summary {
    fileprivate static func isSessionId(_ text: String) -> Bool {
        text.wholeMatch(of: /local_[A-Za-z0-9_-]{1,80}/) != nil
    }

    fileprivate static func isTitle(_ text: String) -> Bool {
        !text.isEmpty && text.unicodeScalars.count <= maxTitle
    }
}

extension Summary.Extra {
    fileprivate var isSound: Bool {
        Summary.Row.isToken(openId) && Summary.isSessionId(sessionId) && Summary.isTitle(title)
    }
}

extension Summary.Row {
    /// The path of this row's title link, after the app's scheme.
    var route: String { "row/\(openId)" }

    static func isToken(_ text: String) -> Bool {
        text.utf8.count == 64 && text.utf8.allSatisfy { "0123456789abcdef".utf8.contains($0) }
    }

    fileprivate func isSound(at now: Double) -> Bool {
        Self.isToken(token) && Self.isToken(openId) && Summary.isSessionId(sessionId) && Summary.isTitle(title)
            && lastActivityAt > 0 && lastActivityAt <= now
            && folder.map { !$0.isEmpty && $0.unicodeScalars.count <= Summary.maxFolder
                && !$0.contains("/") && !$0.contains("\\") } ?? true
    }
}
