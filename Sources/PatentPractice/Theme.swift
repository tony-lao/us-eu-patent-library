import AppKit
import SwiftUI

enum StudyColor {
    static let page = pair(0xF3F0E8, 0x1B2522)
    static let card = pair(0xFFFEF9, 0x24312D)
    static let paper = pair(0xF5F2E9, 0x1C2924)
    static let ink = pair(0x202C27, 0xEDF0E9)
    static let subdued = pair(0x536259, 0xB5C2B9)
    static let line = pair(0xDADDD0, 0x46544C)
    static let accent = pair(0x285943, 0xA2D5AE)
    static let soft = pair(0xE7EFE3, 0x33483B)
    static let bad = pair(0x94392E, 0xFFAB9B)
    static let badTint = pair(0xFAEBE4, 0x49312B)
    static let sidebar = solid(0x172B24)
    static let sidebarSoft = solid(0xC5D1C6)
    static let sidebarGold = solid(0xDFC990)
    static let cover = solid(0x233F34)
    static let coverDeep = solid(0x183128)
    static let bright = solid(0xFFFCED)

    static func solid(_ hex: UInt32) -> Color { Color(nsColor: rgb(hex)) }

    private static func pair(_ light: UInt32, _ dark: UInt32) -> Color {
        Color(nsColor: NSColor(name: nil) { appearance in
            let match = appearance.bestMatch(from: [.darkAqua, .aqua])
            return rgb(match == .darkAqua ? dark : light)
        })
    }

    private static func rgb(_ hex: UInt32) -> NSColor {
        NSColor(srgbRed: Double((hex >> 16) & 255) / 255,
                green: Double((hex >> 8) & 255) / 255,
                blue: Double(hex & 255) / 255, alpha: 1)
    }
}

struct PressStyle: ButtonStyle {
    @Environment(\.isEnabled) private var enabled

    func makeBody(configuration: Configuration) -> some View {
        configuration.label.opacity(!enabled ? 0.48 : configuration.isPressed ? 0.72 : 1)
    }
}

struct ActionButton: View {
    let title: String
    let icon: String
    var primary = true
    var onCover = false
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: 9) {
                Text(title).font(.system(size: 14, weight: .semibold))
                Image(systemName: icon).font(.system(size: 13, weight: .semibold))
                    .accessibilityHidden(true)
            }
            .padding(.horizontal, 17)
            .frame(minHeight: 43)
            .foregroundStyle(onCover ? StudyColor.coverDeep : primary ? StudyColor.card : StudyColor.accent)
            .background(onCover ? StudyColor.bright : primary ? StudyColor.accent : StudyColor.soft,
                        in: RoundedRectangle(cornerRadius: 9))
            .contentShape(Rectangle())
        }
        .buttonStyle(PressStyle())
    }
}

struct Pill: View {
    let text: String
    var color: Color = StudyColor.accent
    var fill: Color = StudyColor.soft

    var body: some View {
        Text(text)
            .font(.system(size: 11, weight: .semibold))
            .foregroundStyle(color)
            .padding(.horizontal, 9)
            .padding(.vertical, 5)
            .background(fill, in: Capsule())
            .fixedSize()
    }
}

extension View {
    func studyCard(radius: CGFloat = 14) -> some View {
        background(StudyColor.card, in: RoundedRectangle(cornerRadius: radius))
            .overlay(RoundedRectangle(cornerRadius: radius).strokeBorder(StudyColor.line, lineWidth: 1))
    }
}

struct HeaderText: View {
    let title: String
    let subtitle: String
    var eyebrow: String? = nil

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            if let eyebrow {
                Text(eyebrow)
                    .font(.system(size: 12, weight: .medium))
                    .foregroundStyle(StudyColor.accent)
                    .padding(.bottom, 2)
            }
            Text(title).font(.system(size: 38, weight: .semibold, design: .serif))
                .foregroundStyle(StudyColor.ink)
                .accessibilityAddTraits(.isHeader)
            Text(subtitle).font(.system(size: 14))
                .foregroundStyle(StudyColor.subdued)
                .fixedSize(horizontal: false, vertical: true)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}

struct PageScroll<Content: View>: View {
    @ViewBuilder let content: Content

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                content
            }
            .frame(maxWidth: 1000, alignment: .leading)
            .padding(.horizontal, 35)
            .padding(.top, 39)
            .padding(.bottom, 34)
            .frame(maxWidth: .infinity)
        }
    }
}

struct SearchBox: View {
    let title: String
    @Binding var text: String

    var body: some View {
        HStack(spacing: 9) {
            Image(systemName: "magnifyingglass")
                .foregroundStyle(StudyColor.subdued)
                .accessibilityHidden(true)
            TextField(title, text: $text)
                .textFieldStyle(.plain)
                .font(.system(size: 14))
            if !text.isEmpty {
                Button { text = "" } label: { Image(systemName: "xmark.circle.fill") }
                    .buttonStyle(.borderless)
                    .accessibilityLabel("清空搜索")
            }
        }
        .padding(.horizontal, 13)
        .frame(height: 43)
        .studyCard(radius: 9)
    }
}

struct FilterMenu: View {
    let title: String
    let items: [String]
    @Binding var selection: String

    var body: some View {
        Menu {
            Picker(title, selection: $selection) {
                Text("全部\(title)").tag("")
                ForEach(items, id: \.self) { Text($0).tag($0) }
            }
        } label: {
            Text(selection.isEmpty ? "全部\(title)" : selection)
                .font(.system(size: 12, weight: .medium))
        }
        .fixedSize()
        .accessibilityLabel(selection.isEmpty ? "筛选：全部\(title)" : "筛选：\(selection)")
    }
}

func formattedDate(_ date: Date, template: String) -> String {
    let formatter = DateFormatter()
    formatter.locale = Locale(identifier: "zh_CN")
    formatter.setLocalizedDateFormatFromTemplate(template)
    return formatter.string(from: date)
}
