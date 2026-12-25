import AppKit
import SwiftUI

/// The colours of the website and the Windows launcher: paper, ink, Swiss road-sign blue.
extension Color {
    init(_ hex: UInt32) { self.init(.sRGB, red: Double(hex >> 16 & 255) / 255, green: Double(hex >> 8 & 255) / 255, blue: Double(hex & 255) / 255, opacity: 1) }
    static let paper = Color(0xF4F1E9), ink = Color(0x1C1D1A), muted = Color(0x5D5F58), rule = Color(0xDCD6C7), blue1 = Color(0x00549B)
    static let good = Color(0x2E7D32), warn = Color(0xC2410C), grey1 = Color(0x8B8D85), bad = Color(0xB3261E), live = Color(0x16A34A), gold = Color(0xC98A04)
}

enum Art {
    static func image(_ name: String) -> NSImage { Bundle.main.resourceURL.flatMap { NSImage(contentsOf: $0.file(name)) } ?? NSImage() }
    static let hero = image("hero.jpg"), sign = image("logo_sign.png")
    static let font: Void = {
        if let u = Bundle.main.resourceURL?.file("Archivo-Bold.ttf") { CTFontManagerRegisterFontsForURL(u as CFURL, .process, nil) }
    }()
}

/// Archivo has no Polish or Cyrillic letters.
func heading(_ size: CGFloat) -> Font {
    _ = Art.font
    return ["pl", "ru", "uk"].contains(T.lang) ? .system(size: size, weight: .bold) : .custom("Archivo-Bold", size: size)
}

func openPage(_ url: String) { if let u = URL(string: url) { NSWorkspace.shared.open(u) } }

struct Primary: ButtonStyle {
    var small = false
    func makeBody(configuration c: Configuration) -> some View { Face(c: c, small: small) }
    private struct Face: View {
        let c: Configuration, small: Bool
        @Environment(\.isEnabled) private var enabled
        var body: some View {
            c.label.font(heading(small ? 14 : 19)).foregroundColor(.white).lineLimit(1)
                .padding(.horizontal, small ? 18 : 28).frame(minWidth: small ? 0 : 210, minHeight: small ? 34 : 52)
                .background(RoundedRectangle(cornerRadius: 8).fill(!enabled ? Color(0xA9B8C6) : c.isPressed ? Color(0x003F75) : .blue1))
                .contentShape(Rectangle())
        }
    }
}

struct Secondary: ButtonStyle {
    func makeBody(configuration c: Configuration) -> some View { Face(c: c) }
    private struct Face: View {
        let c: Configuration
        @Environment(\.isEnabled) private var enabled
        var body: some View {
            c.label.font(.system(size: 13)).foregroundColor(enabled ? .ink : .grey1).lineLimit(1).padding(.horizontal, 14).frame(height: 32)
                .background(RoundedRectangle(cornerRadius: 6).fill(c.isPressed ? Color.rule : .white))
                .overlay(RoundedRectangle(cornerRadius: 6).stroke(Color.rule)).contentShape(Rectangle())
        }
    }
}

struct TextLink: View {
    let text: String
    var color = Color.blue1
    var size: CGFloat = 13
    let action: () -> Void
    var body: some View {
        Button(action: action) { Text(text).underline().font(.system(size: size)).foregroundColor(color).multilineTextAlignment(.leading) }.buttonStyle(.plain)
    }
}

struct Card<Content: View>: View {
    @ViewBuilder let content: Content
    var body: some View {
        VStack(alignment: .leading, spacing: 0) { content }.padding(22).frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: 12).fill(Color.white)).overlay(RoundedRectangle(cornerRadius: 12).stroke(Color.rule)).padding(1)
    }
}

struct Badge: View {
    let text: String, color: Color
    var body: some View {
        HStack(spacing: 7) {
            Circle().fill(color).frame(width: 8, height: 8)
            Text(text).font(.system(size: 13, weight: .semibold)).foregroundColor(color == .grey1 ? .muted : color).lineLimit(1)
        }.padding(.horizontal, 10).padding(.vertical, 5).background(Capsule().fill(Color(0xF0EEE8))).fixedSize()
    }
}

/// A box over the whole window.
struct Panel<Content: View>: View {
    @ViewBuilder let content: Content
    var body: some View {
        ZStack {
            Color.black.opacity(0.55).contentShape(Rectangle()).onTapGesture {}
            VStack(alignment: .leading, spacing: 14) { content }.padding(28).frame(width: 520).background(RoundedRectangle(cornerRadius: 14).fill(Color.paper))
        }
    }
}

extension View {
    /// Text that wraps instead of being cut.
    func wraps() -> some View { fixedSize(horizontal: false, vertical: true) }
}
