import AppIntents
import Foundation

/// Finishing the intent is the refresh: the system then asks the provider for a new timeline.
struct RefreshIntent: AppIntent {
    static let title: LocalizedStringResource = "Refresh"
    static let isDiscoverable = false

    func perform() async throws -> some IntentResult { .result() }
}

struct SnoozeIntent: AppIntent {
    static let title: LocalizedStringResource = "Snooze for one hour"
    static let isDiscoverable = false

    @Parameter(title: "Token") var token: String

    init() {}
    init(token: String) { self.token = token }

    func perform() async throws -> some IntentResult {
        await HideAction.snooze.perform(token)
        return .result()
    }
}

struct DismissIntent: AppIntent {
    static let title: LocalizedStringResource = "Dismiss until new activity"
    static let isDiscoverable = false

    @Parameter(title: "Token") var token: String

    init() {}
    init(token: String) { self.token = token }

    func perform() async throws -> some IntentResult {
        await HideAction.dismiss.perform(token)
        return .result()
    }
}

extension HideAction {
    /// Waits for the answer, so the reload that follows the intent already sees what was saved.
    func perform(_ token: String, client: WidgetClient = WidgetClient(), store: OutcomeStore = OutcomeStore()) async {
        store.record(await client.submit(self, token: token), now: .now)
    }
}

/// A failure to mention on the next list: a code and a time, nothing about which row. Kept by the extension.
/// (`UserDefaults` is safe to use from any thread; it only lacks the mark.)
struct OutcomeStore: @unchecked Sendable {
    static let key = "actionOutcome"
    static let lifetime: TimeInterval = 60

    var defaults: UserDefaults = .standard

    func record(_ outcome: Outcome, now: Date) {
        guard outcome != .saved else { return defaults.removeObject(forKey: Self.key) }
        defaults.set(["code": outcome.rawValue, "at": now.timeIntervalSince1970], forKey: Self.key)
    }

    /// The recent failure, once.
    func take(now: Date) -> Outcome? {
        let kept = defaults.dictionary(forKey: Self.key)
        defaults.removeObject(forKey: Self.key)
        guard let code = kept?["code"] as? String, let at = kept?["at"] as? Double,
              (0...Self.lifetime).contains(now.timeIntervalSince1970 - at) else { return nil }
        return Outcome(rawValue: code)
    }
}
