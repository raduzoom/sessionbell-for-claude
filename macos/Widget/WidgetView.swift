import AppIntents
import AppKit
import SwiftUI
import WidgetKit

/// What one row shows and may do, worked out before drawing so that no two rows can be confused.
struct RowLayout: Equatable {
    enum Control: Equatable { case actions, pin, dashboard }

    let row: Summary.Row
    let title: String
    /// Shown in place of the waiting time, only to tell like titles apart.
    let folder: String?
    let control: Control

    /// The server's lookalike limit: the title is never longer than this before the ellipsis.
    static let titleLimit = 24
    static let controlSize: CGFloat = 28
    /// The state icon's place on the second line.
    static let iconWidth: CGFloat = 14
    /// Between the parts of the second line.
    static let gap: CGFloat = 4
    /// Two controls, the gap between them and the gap before them.
    static let controlsWidth: CGFloat = 2 * controlSize + 6 + 8

    static func secondaryFont(_ font: NSFont) -> NSFont { .systemFont(ofSize: font.pointSize - 2) }

    /// Two lines or the controls, whichever is taller, with its divider.
    static func rowHeight(font: NSFont) -> CGFloat {
        let lines = [font, secondaryFont(font)].map { ceil($0.ascender - $0.descender + $0.leading) }
        return max(controlSize, lines[0] + 1 + lines[1]) + 7
    }

    static func make(rows: [Summary.Row], width: CGFloat, height: CGFloat, font: NSFont) -> [RowLayout] {
        let textWidth = width - controlsWidth
        let titles = rows.map { clip($0.title, font: font, width: textWidth) }
        // Alike as the server sees them, or alike as they end up on screen.
        let stored = rows.map { String(String.UnicodeScalarView(comparable($0.title).unicodeScalars.prefix(titleLimit))) }
        let shown = titles.map(comparable)
        var group = Array(rows.indices)
        for a in rows.indices {
            for b in rows.indices where b > a && (stored[a] == stored[b] || shown[a] == shown[b]) {
                let (old, new) = (group[b], group[a])
                group = group.map { $0 == old ? new : $0 }
            }
        }

        // What is left of the second line after what comes before the folder: the icon, a gap, the longest state
        // word in semibold, a gap and the dot. One width for every row, so like folders are cut alike.
        let small = secondaryFont(font)
        let bold = NSFont.systemFont(ofSize: small.pointSize, weight: .semibold)
        let word = [Summary.Row.State.asked, .stuck, .blocked].map { measure(Status($0).label, bold) }.max() ?? 0
        let folderWidth = textWidth - iconWidth - gap - word - gap - measure("· ", small)
        var folders = [String?](repeating: nil, count: rows.count)
        var unsure = [Bool](repeating: false, count: rows.count)
        for members in Dictionary(grouping: rows.indices, by: { group[$0] }).values where members.count > 1 {
            let labels = members.map { rows[$0].folder.map { clip($0, font: small, width: folderWidth) } }
            // A missing folder could be any of the others, so then none of the group is certain.
            let complete = !labels.contains(nil)
            let keys = labels.map { comparable($0 ?? "") }
            for (place, index) in members.enumerated() {
                let distinct = complete && labels[place] != "…" && keys.filter { $0 == keys[place] }.count == 1
                folders[index] = distinct ? labels[place] : nil
                unsure[index] = !distinct
            }
        }

        let fitting = max(0, Int(height / rowHeight(font: font)))
        return rows.indices.prefix(fitting).map { index in
            RowLayout(row: rows[index], title: titles[index], folder: folders[index],
                      control: rows[index].pinned ? .pin : unsure[index] ? .dashboard : .actions)
        }
    }

    /// A working or finished session's row: its title opens it, and there is nothing to press.
    struct Extra: Equatable {
        let row: Summary.Extra
        let title: String
    }

    /// A section's small heading.
    static let headingHeight: CGFloat = 15

    struct Sections {
        let needs: [RowLayout]
        let working: [Extra]
        let finished: [Extra]
    }

    /// The three sections, top down, in one height. A section's heading is only there with a row under it.
    static func sections(rows: [Summary.Row], working: [Summary.Extra], finished: [Summary.Extra],
                         width: CGFloat, height: CGFloat, font: NSFont) -> Sections {
        let line = rowHeight(font: font)
        var left = height
        func take(_ count: Int) { if count > 0 { left -= headingHeight + CGFloat(count) * line } }
        func extras(_ rows: [Summary.Extra]) -> [Extra] {
            let fitting = max(0, Int((left - headingHeight) / line))
            let shown = rows.prefix(fitting).map {
                Extra(row: $0, title: clip($0.title, font: font, width: $0.pinned ? width - controlSize - 8 : width))
            }
            take(shown.count)
            return shown
        }
        let needs = make(rows: rows, width: width, height: left - headingHeight, font: font)
        take(needs.count)
        let busy = extras(working)
        return Sections(needs: needs, working: busy, finished: extras(finished))
    }

    /// The page's `ago`.
    static func age(since milliseconds: Double, now: Date) -> String {
        let minutes = max(0, Int((now.timeIntervalSince1970 - milliseconds / 1000) / 60))
        if minutes < 60 { return "\(minutes)m" }
        return minutes < 24 * 60 ? "\(minutes / 60)h" : "\(minutes / (24 * 60))d"
    }

    /// At most `titleLimit` visible code points and no wider than `width`, cut between graphemes.
    private static func clip(_ text: String, font: NSFont, width: CGFloat) -> String {
        var cut = ""
        var count = 0
        for character in text {
            count += character.unicodeScalars.count { $0.properties.generalCategory != .format }
            if count > titleLimit { break }
            cut.append(character)
        }
        var shown = cut == text ? text : ellipsized(cut)
        while measure(shown, font) > width && !cut.isEmpty {
            cut.removeLast()
            shown = ellipsized(cut)
        }
        return shown
    }

    private static func ellipsized(_ text: String) -> String {
        text.trimmingCharacters(in: .whitespaces) + "…"
    }

    private static func measure(_ text: String, _ font: NSFont) -> CGFloat {
        ceil((text as NSString).size(withAttributes: [.font: font]).width)
    }

    /// Text as it reads: no invisible characters, single spaces, any case.
    private static func comparable(_ text: String) -> String {
        let visible = text.unicodeScalars.filter { $0.properties.generalCategory != .format }
        return String(String.UnicodeScalarView(visible))
            .split(whereSeparator: \.isWhitespace).joined(separator: " ")
            .folding(options: .caseInsensitive, locale: nil)
    }
}

struct WidgetView: View {
    let entry: Entry

    @SwiftUI.Environment(\.colorScheme) private var scheme
    @SwiftUI.Environment(\.widgetRenderingMode) private var renderingMode

    private static let titleFont = NSFont.systemFont(ofSize: NSFont.systemFontSize, weight: .medium)

    private var summary: Summary? {
        if case let .ready(summary) = entry.snapshot { return summary }
        return nil
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 5) {
            header
            if let counts = entry.counts {
                Text(counts).font(.subheadline.weight(.semibold))
            }
            if let notice = entry.notice {
                Text(notice).font(.subheadline).foregroundStyle(quiet)
            }
            Divider()
            list
            Divider()
            footer
        }
    }

    private var header: some View {
        HStack(spacing: 6) {
            Link(destination: link("all")) {
                HStack(spacing: 6) {
                    Image(systemName: "bell").foregroundStyle(ink(0x17784F, 0x3FB37E)).widgetAccentable()
                    Text("Sessionbell").font(.headline).foregroundStyle(Color.primary)
                }
            }
            Spacer()
            Button(intent: RefreshIntent()) { circle("arrow.clockwise") }
                .buttonStyle(.plain)
                .accessibilityLabel("Refresh")
                .help("Refresh")
        }
    }

    private var list: some View {
        GeometryReader { space in
            let sections = RowLayout.sections(rows: summary?.rows ?? [], working: summary?.workingRows ?? [],
                                              finished: summary?.finishedRows ?? [], width: space.size.width,
                                              height: space.size.height, font: Self.titleFont)
            let height = RowLayout.rowHeight(font: Self.titleFont) - 1
            VStack(spacing: 0) {
                if !sections.needs.isEmpty {
                    heading("Needs you")
                    ForEach(sections.needs, id: \.row.token) { item in
                        rowView(item)
                            .frame(height: height)
                        divider(item.row.token != sections.needs.last?.row.token)
                    }
                }
                plainSection("Working", sections.working, "Working", "circle.dotted", height)
                plainSection("Finished", sections.finished, "Finished", "checkmark.circle", height)
            }
        }
    }

    private func heading(_ title: String) -> some View {
        Text(title)
            .textCase(.uppercase)
            .font(.system(size: 10, weight: .semibold))
            .tracking(0.6)
            .foregroundStyle(quiet)
            .frame(maxWidth: .infinity, minHeight: RowLayout.headingHeight, maxHeight: RowLayout.headingHeight,
                   alignment: .bottomLeading)
            .accessibilityAddTraits(.isHeader)
    }

    /// The line under a row; hidden under a section's last, where the next heading separates.
    private func divider(_ visible: Bool) -> some View {
        Divider().opacity(visible ? 0.6 : 0)
    }

    @ViewBuilder
    private func plainSection(_ title: String, _ items: [RowLayout.Extra], _ word: String, _ icon: String,
                              _ height: CGFloat) -> some View {
        if !items.isEmpty {
            heading(title)
            ForEach(items, id: \.row.openId) { item in
                plainView(item, word, icon)
                    .frame(height: height)
                divider(item.row.openId != items.last?.row.openId)
            }
        }
    }

    private func rowView(_ item: RowLayout) -> some View {
        let status = Status(item.row.state)
        let waiting = "waiting \(RowLayout.age(since: item.row.lastActivityAt, now: entry.date))"
        return HStack(spacing: 8) {
            Link(destination: link(item.row.route)) {
                VStack(alignment: .leading, spacing: 1) {
                    Text(item.title)
                        .font(Font(Self.titleFont as CTFont))
                        .foregroundStyle(Color.primary)
                        .lineLimit(1)
                        .privacySensitive()
                    HStack(spacing: RowLayout.gap) {
                        Image(systemName: status.icon).frame(width: RowLayout.iconWidth)
                        Text(status.label).fontWeight(.semibold)
                        if let folder = item.folder {
                            Text("· \(folder)").foregroundStyle(quiet).privacySensitive()
                        } else {
                            Text("· \(waiting)").foregroundStyle(quiet)
                        }
                    }
                    .font(Font(RowLayout.secondaryFont(Self.titleFont) as CTFont))
                    .foregroundStyle(ink(status.light, status.dark))
                    .lineLimit(1)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .contentShape(Rectangle())
            }
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(Text("\(item.title), \(status.label), \(item.folder.map { "\($0), " } ?? "")\(waiting)"))
            controls(item)
                .frame(width: 2 * RowLayout.controlSize + 6, alignment: .trailing)
        }
    }

    private func plainView(_ item: RowLayout.Extra, _ word: String, _ icon: String) -> some View {
        HStack(spacing: 8) {
            plainLink(item, word, icon)
            if item.row.pinned { pin }
        }
    }

    private func plainLink(_ item: RowLayout.Extra, _ word: String, _ icon: String) -> some View {
        Link(destination: link(item.row.route)) {
            VStack(alignment: .leading, spacing: 1) {
                Text(item.title)
                    .font(Font(Self.titleFont as CTFont))
                    .foregroundStyle(Color.primary)
                    .lineLimit(1)
                    .privacySensitive()
                HStack(spacing: RowLayout.gap) {
                    Image(systemName: icon).frame(width: RowLayout.iconWidth)
                    Text(word).fontWeight(.semibold)
                }
                .font(Font(RowLayout.secondaryFont(Self.titleFont) as CTFont))
                .foregroundStyle(quiet)
                .lineLimit(1)
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .contentShape(Rectangle())
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(Text("\(item.title), \(word)"))
    }

    @ViewBuilder
    private func controls(_ item: RowLayout) -> some View {
        switch item.control {
        case .pin:
            pin
        case .dashboard:
            Link(destination: link("all")) { circle("arrow.up.forward").foregroundStyle(Color.primary) }
                .accessibilityLabel("Open all: rows look alike")
                .help("These rows look alike. Check them on the dashboard.")
        case .actions:
            // An old list offers nothing.
            if !entry.older {
                HStack(spacing: 6) {
                    if entry.canAct(on: item) {
                        action(SnoozeIntent(token: item.row.token), "clock", "Snooze \(item.title) for one hour")
                        action(DismissIntent(token: item.row.token), "xmark", "Dismiss \(item.title) until new activity")
                    } else {
                        circle("clock")                 // the gallery's picture of them
                        circle("xmark")
                    }
                }
            }
        }
    }

    private var pin: some View {
        circle("pin.fill")
            .accessibilityLabel("Pinned")
            .help("Pinned. Unpin on the dashboard.")
    }

    private func action(_ intent: some AppIntent, _ symbol: String, _ name: String) -> some View {
        Button(intent: intent) { circle(symbol) }
            .buttonStyle(.plain)
            .accessibilityLabel(name)
            .help(name)
            .privacySensitive()                             // the name holds the title
    }

    private var footer: some View {
        HStack {
            if let summary {
                let scanned = Date(timeIntervalSince1970: Double(summary.generatedAt) / 1000)
                Text("Scanned \(Text(.currentDate, format: .reference(to: scanned, allowedFields: [.day, .hour, .minute])))")
                    .foregroundStyle(quiet)
            }
            Spacer()
            Link(destination: link("all")) {
                HStack(spacing: 3) {
                    Text(entry.openAll).fontWeight(.semibold)
                    Image(systemName: "arrow.up.forward")
                }
                .foregroundStyle(ink(0x17784F, 0x3FB37E))
                .widgetAccentable()
            }
        }
        .font(.subheadline)
        .lineLimit(1)
    }

    private func circle(_ symbol: String) -> some View {
        Image(systemName: symbol)
            .font(.system(size: 12, weight: .semibold))
            .frame(width: RowLayout.controlSize, height: RowLayout.controlSize)
            .background(Color.primary.opacity(0.08), in: Circle())
            .contentShape(Circle())
    }

    private func link(_ path: String) -> URL { URL(string: "\(Environment.scheme)://\(path)")! }

    /// The page's quietest ink. Tinted and vibrant widgets get the system's own.
    private var quiet: Color { renderingMode == .fullColor ? hex(scheme == .dark ? 0xA3ACB8 : 0x59616D) : .secondary }

    private func ink(_ light: Int, _ dark: Int) -> Color {
        renderingMode == .fullColor ? hex(scheme == .dark ? dark : light) : .primary
    }

    private func hex(_ value: Int) -> Color {
        Color(.sRGB, red: Double(value >> 16) / 255, green: Double(value >> 8 & 0xFF) / 255,
              blue: Double(value & 0xFF) / 255)
    }
}

/// The page's word, icon and ink for each state.
private struct Status {
    let label: String
    let icon: String
    let light: Int
    let dark: Int

    init(_ state: Summary.Row.State) {
        switch state {
        case .asked: (label, icon, light, dark) = ("Asked", "questionmark.bubble", 0x17784F, 0x3FB37E)
        case .stuck: (label, icon, light, dark) = ("Stuck", "exclamationmark.triangle", 0x7F4700, 0xF3C27A)
        case .blocked: (label, icon, light, dark) = ("Blocked", "pause.circle", 0x24497F, 0xA9C6F2)
        }
    }
}
