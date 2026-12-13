import Foundation

/// What one request for the list came to.
enum Snapshot: Equatable, Sendable {
    case ready(Summary)
    /// The server answered, but its last scan is old.
    case late
    /// Anything else. Never read it as an empty list.
    case unavailable
}

/// The two writes the widget may ask for.
enum HideAction: String, Sendable { case snooze, dismiss }

/// What one of them came to. Only `saved` is a success; `uncertain` may or may not have saved.
enum Outcome: String, Equatable, Sendable { case saved, changed, uncertain }

/// Bounded requests to the one fixed server: no redirects, proxy, cache, cookies or credentials.
struct WidgetClient: Sendable {
    static let timeout: TimeInterval = 3
    static let maxBytes = 32 * 1024

    private let configuration: URLSessionConfiguration
    private let now: @Sendable () -> Date

    init(configuration: URLSessionConfiguration = WidgetClient.configuration(),
         now: @escaping @Sendable () -> Date = { .now }) {
        self.configuration = configuration
        self.now = now
    }

    static func configuration(timeout: TimeInterval = WidgetClient.timeout) -> URLSessionConfiguration {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.timeoutIntervalForRequest = timeout
        configuration.timeoutIntervalForResource = timeout       // the whole request, not each pause in it
        configuration.requestCachePolicy = .reloadIgnoringLocalAndRemoteCacheData
        configuration.urlCache = nil
        configuration.httpCookieStorage = nil
        configuration.httpShouldSetCookies = false
        configuration.urlCredentialStorage = nil
        configuration.connectionProxyDictionary = [
            "HTTPEnable": 0, "HTTPSEnable": 0, "SOCKSEnable": 0,
            "ProxyAutoConfigEnable": 0, "ProxyAutoDiscoveryEnable": 0,
        ]
        return configuration
    }

    func fetch() async -> Snapshot {
        guard let answer = await send(URLRequest(url: address("widget.json"))) else { return .unavailable }
        switch answer.status {
        case 200:
            guard let summary = try? Summary.decode(answer.body, now: now()) else { return .unavailable }
            return .ready(summary)
        case 503:
            let failure = try? JSONDecoder().decode([String: String].self, from: answer.body)
            return failure?["error"] == "late" ? .late : .unavailable
        default:
            return .unavailable
        }
    }

    /// Asks once. A lost or odd answer is never asked for again: the save may have happened.
    func submit(_ action: HideAction, token: String) async -> Outcome {
        var request = URLRequest(url: address("widget/action"))
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        // The server takes a write only when Origin is exactly the address it was reached on.
        request.setValue(Environment.baseURL.absoluteString, forHTTPHeaderField: "Origin")
        request.httpBody = try? JSONEncoder().encode(["action": action.rawValue, "token": token])
        guard let answer = await send(request) else { return .uncertain }
        if answer.status == 409 { return .changed }
        let acknowledged = try? JSONDecoder().decode([String: Bool].self, from: answer.body)
        return answer.status == 200 && acknowledged?["ok"] == true ? .saved : .uncertain
    }

    private func address(_ path: String) -> URL { Environment.baseURL.appending(path: path) }

    /// A bounded JSON answer from exactly the address asked, or nil.
    private func send(_ request: URLRequest) async -> (status: Int, body: Data)? {
        let session = URLSession(configuration: configuration)
        defer { session.invalidateAndCancel() }
        do {
            let (bytes, response) = try await session.bytes(for: request, delegate: RefuseRedirects())
            guard let response = response as? HTTPURLResponse, response.url == request.url,
                  response.mimeType == "application/json",
                  response.expectedContentLength <= Self.maxBytes else { return nil }
            var body = Data()
            for try await byte in bytes {
                guard body.count < Self.maxBytes else { return nil }
                body.append(byte)
            }
            return (response.statusCode, body)
        } catch {
            return nil
        }
    }
}

final class RefuseRedirects: NSObject, URLSessionTaskDelegate {
    func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}
