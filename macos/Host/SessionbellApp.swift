import AppKit
import SwiftUI
import WidgetKit

/// The small app that carries the widget and follows its links. It has no login item and nothing to keep running.
@main
struct SessionbellApp: App {
    init() {
        // Opening the app asks for a fresh list once.
        WidgetCenter.shared.reloadTimelines(ofKind: Environment.kind)
    }

    var body: some Scene {
        Window("Sessionbell", id: "main") { HostView() }
            .windowResizability(.contentSize)
    }
}

/// Setup help, and what to do when a link can't be followed. Not a second dashboard.
struct HostView: View {
    @SwiftUI.Environment(\.dismissWindow) private var dismissWindow
    @State private var message = "To add the widget, open Notification Center, choose Edit Widgets and search for Sessionbell."

    var body: some View {
        VStack(spacing: 16) {
            Text(message)
                .multilineTextAlignment(.center)
                .textSelection(.enabled)
            Button("Open all") { _ = follow(.dashboard) }
        }
        .padding(24)
        .frame(width: 420)
        // The same for a link that starts the app and one that arrives while it runs.
        .onOpenURL { url in
            Task {
                let destination = await Router.destination(for: url, fetch: { await WidgetClient().fetch() })
                if !follow(destination) {
                    message = "That session couldn't be opened. It may have changed: refresh the widget, "
                        + "or open the dashboard."
                }
            }
        }
    }

    private func follow(_ destination: Router.Destination) -> Bool {
        Router.open(destination) { url in
#if WIDGET_FIXTURE
            // The demo and test builds open nothing: they say what would have opened.
            message = "Would open \(url.absoluteString)"
            return true
#else
            if let app = Router.webApp(for: destination,
                                       locate: { NSWorkspace.shared.urlForApplication(withBundleIdentifier: $0) }) {
                NSWorkspace.shared.open([url], withApplicationAt: app, configuration: .init()) { _, error in
                    if error != nil { NSWorkspace.shared.open(url) }        // still the dashboard, in a tab
                }
            } else {
                guard NSWorkspace.shared.open(url) else { return false }
            }
            dismissWindow(id: "main")               // the window is for help, not for every click
            return true
#endif
        }
    }
}
