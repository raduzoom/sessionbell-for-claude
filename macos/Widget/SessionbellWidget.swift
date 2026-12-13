import SwiftUI
import WidgetKit

@main
struct SessionbellWidget: Widget {
    private var name: String {
#if WIDGET_FIXTURE
        "Sessionbell Demo"
#else
        "Sessionbell"
#endif
    }

    var body: some WidgetConfiguration {
        StaticConfiguration(kind: Environment.kind, provider: Provider()) { entry in
            WidgetView(entry: entry)
                .containerBackground(.fill.tertiary, for: .widget)
                .widgetURL(URL(string: "\(Environment.scheme)://all"))
        }
        .configurationDisplayName(name)
        .description("Sessions that need you.")
        .supportedFamilies([.systemLarge])
    }
}
