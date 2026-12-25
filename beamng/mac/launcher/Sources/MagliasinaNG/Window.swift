import AppKit
import SwiftUI

struct RootView: View {
    @ObservedObject var model: AppModel

    var body: some View {
        ZStack {
            HStack(spacing: 0) {
                PhotoSide(model: model).frame(width: 300)
                VStack(alignment: .leading, spacing: 0) {
                    TopBar(model: model).padding(.bottom, 16)
                    if model.newLauncher != nil { UpdateLine(model: model).padding(.bottom, 12) }
                    page.frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
                    Footer(model: model).padding(.top, 10)
                }.padding(.horizontal, 32).padding(.top, 24).padding(.bottom, 16)
            }
            if model.safety { SafetyView(model: model) }
            if let q = model.question { QuestionView(model: model, question: q) }
        }
        .frame(minWidth: 900, minHeight: 660).background(Color.paper).foregroundColor(.ink).font(.system(size: 13.5))
        .environment(\.colorScheme, .light).environment(\.locale, T.locale)
    }

    @ViewBuilder private var page: some View {
        switch model.page {
        case .map: MapPage(model: model)
        case .crono: CronoPage(model: model)
        case .online: OnlinePage(model: model)
        case .boards: BoardsPage(model: model)
        case .settings: SettingsPage(model: model)
        }
    }
}

struct PhotoSide: View {
    @ObservedObject var model: AppModel

    var body: some View {
        GeometryReader { g in
            ZStack(alignment: .topLeading) {
                Image(nsImage: Art.hero).resizable().aspectRatio(contentMode: .fill).frame(width: g.size.width, height: g.size.height).clipped()
                LinearGradient(stops: [.init(color: .black.opacity(0.6), location: 0), .init(color: .clear, location: 0.22), .init(color: .clear, location: 0.5),
                                       .init(color: .black.opacity(0.88), location: 1)], startPoint: .top, endPoint: .bottom)
                VStack(alignment: .leading, spacing: 0) {
                    Image(nsImage: Art.sign).resizable().aspectRatio(contentMode: .fit).frame(width: 215)
                    Spacer()
                    Button { model.page = .online } label: { strip }.buttonStyle(.plain).padding(.bottom, 22)
                    Text("Malcantone").font(heading(36)).foregroundColor(.white)
                    Text(T["subtitle"]).font(.system(size: 15)).foregroundColor(.white.opacity(0.9))
                    TextLink(text: T["safety.short"], color: .white.opacity(0.9), size: 12.5) { model.safety = true }.padding(.top, 12)
                }.padding(22).frame(width: g.size.width, height: g.size.height, alignment: .topLeading)
            }
        }
    }

    private var strip: some View {
        let (title, text, color) = stripTexts
        return VStack(alignment: .leading, spacing: 5) {
            HStack(spacing: 8) {
                Circle().fill(color).frame(width: 9, height: 9)
                Text(title).font(heading(17)).foregroundColor(.white)
            }
            Text(text).font(.system(size: 12.5)).foregroundColor(Color(0xD9E4EF)).lineLimit(2).multilineTextAlignment(.leading)
        }.padding(16).frame(maxWidth: .infinity, alignment: .leading)
            .background(RoundedRectangle(cornerRadius: 14).fill(Color(0x0B2440).opacity(0.75))).overlay(RoundedRectangle(cornerRadius: 14).stroke(.white.opacity(0.25)))
    }

    private var stripTexts: (String, String, Color) {
        switch model.server {
        case .asking: return (T["online.strip.asking"], T["online.checking"], .grey1)
        case .off: return (T["online.strip.off"], T["online.strip.sub"], .grey1)
        case .on(let s):
            let title = s.players == 1 ? T["online.strip.players1"] : s.players > 0 ? T.f("online.strip.players", s.players) : T["online.strip.live"]
            return (title, s.players > 0 ? s.names.joined(separator: " · ") : T["online.strip.empty"], Color(0x4ADE80))
        }
    }
}

struct TopBar: View {
    @ObservedObject var model: AppModel

    var body: some View {
        HStack(spacing: 6) {
            HStack(spacing: 0) {
                segment(model.channel == "nightly" ? T["nightly"] : T["stable"], .map)
                segment(T["crono"], .crono)
            }.padding(3).background(RoundedRectangle(cornerRadius: 9).fill(Color(0xE7E2D5)))
            Spacer(minLength: 8)
            icon("gearshape", nil, .settings, .muted)
            icon("list.number", T["board.button"], .boards, .gold)
            Button { model.page = .online } label: { online }.buttonStyle(.plain)
        }.wraps()
    }

    private var online: some View {
        HStack(spacing: 7) {
            Image(systemName: "globe")
            Text(T["online.button"]).fontWeight(.semibold)
            if case .on(let s) = model.server {
                Text("\(s.players)").font(.system(size: 12, weight: .bold)).foregroundColor(.live).padding(.horizontal, 7).padding(.vertical, 2).background(Capsule().fill(.white))
            }
        }.foregroundColor(.white).padding(.horizontal, 13).frame(height: 34).background(Capsule().fill(Color.live))
    }

    private func segment(_ text: String, _ page: AppModel.Page) -> some View {
        Button { model.page = page } label: {
            Text(text).font(.system(size: 14, weight: .semibold)).foregroundColor(model.page == page ? .ink : .muted).lineLimit(1).padding(.horizontal, 16).frame(height: 30)
                .background(RoundedRectangle(cornerRadius: 7).fill(model.page == page ? Color.white : .clear)).contentShape(Rectangle())
        }.buttonStyle(.plain)
    }

    private func icon(_ symbol: String, _ text: String?, _ page: AppModel.Page, _ color: Color) -> some View {
        Button { model.page = page } label: {
            HStack(spacing: 7) {
                Image(systemName: symbol).foregroundColor(color)
                if let t = text { Text(t).lineLimit(1) }
            }.foregroundColor(model.page == page ? .ink : .muted).padding(.horizontal, 9).frame(height: 34)
                .background(RoundedRectangle(cornerRadius: 7).fill(model.page == page ? Color(0xE7E2D5) : .clear)).contentShape(Rectangle())
        }.buttonStyle(.plain).help(text ?? T["settings"])
    }
}

struct UpdateLine: View {
    @ObservedObject var model: AppModel
    var body: some View {
        HStack {
            Text(T.f("mac.update", model.newLauncher?.version ?? ""))
            Spacer()
            Button(T["btn.update"]) { model.updateLauncher() }.buttonStyle(Primary(small: true)).disabled(model.busy)
        }.padding(.leading, 16).padding(8).background(RoundedRectangle(cornerRadius: 10).fill(Color(0xE3EDF6)))
    }
}

struct Footer: View {
    @ObservedObject var model: AppModel
    var body: some View {
        VStack(spacing: 8) {
            Rectangle().fill(Color.rule).frame(height: 1)
            HStack(alignment: .firstTextBaseline, spacing: 14) {
                if let p = model.place, let u = p.mods {
                    Image(systemName: "checkmark").foregroundColor(.good)
                    Button { NSWorkspace.shared.open(u) } label: { Text(p.name).foregroundColor(.muted).lineLimit(1) }.buttonStyle(.plain).help(u.path)
                } else { Text(T["game.missing"]).foregroundColor(.warn) }
                Spacer()
                TextLink(text: T["link.site"]) { openPage("https://wintrymichi.ch/?lang=" + T.lang) }
                TextLink(text: T["link.donate"]) { openPage("https://paypal.me/wintrymichii") }
                TextLink(text: "Instagram") { openPage("https://www.instagram.com/beamng.ticino/") }
                Text(T.f("launcher", Version.current)).foregroundColor(.grey1)
            }.font(.system(size: 12.5))
        }
    }
}

struct MessageLine: View {
    @ObservedObject var model: AppModel
    var body: some View {
        if let m = model.message { Text(m).foregroundColor(model.bad ? .bad : .good).wraps().textSelection(.enabled) }
    }
}

struct ProgressLine: View {
    @ObservedObject var model: AppModel
    let p: Progress

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            GeometryReader { g in
                ZStack(alignment: .leading) {
                    Capsule().fill(Color(0xE7E2D5))
                    Capsule().fill(Color.blue1).frame(width: max(8, g.size.width * p.part))
                }
            }.frame(height: 9)
            HStack {
                Text(text).fontWeight(.semibold)
                Spacer()
                if let l = p.left, p.phase == .download || p.phase == .patch { Text(T.f("dl.speed", T.size(Int64(p.speed)), T.duration(l))).foregroundColor(.muted) }
            }
            HStack {
                if p.files > 1 { Text(T.f("dl.file", p.file, p.files, p.name)).font(.system(size: 12.5)).foregroundColor(.muted).lineLimit(1) }
                Spacer()
                Button(T["btn.cancel"]) { model.cancel() }.buttonStyle(Secondary()).disabled(p.phase == .finish)
            }
        }
    }

    private var text: String {
        switch p.phase {
        case .download: return T.f("dl.progress", T.size(p.done), T.size(p.total))
        case .patch: return T.f("dl.patch", T.size(p.fetched), T.size(p.toFetch))
        case .verify: return T["dl.verify"]
        case .finish: return T["dl.finish"]
        }
    }
}

/// BeamNG was not found, or it was never started: what to do.
struct NoPlace: View {
    @ObservedObject var model: AppModel
    var body: some View {
        Card {
            Text(model.place == nil ? T["mac.none.title"] : T["mac.once.title"]).font(heading(24)).padding(.bottom, 8)
            Text(model.place != nil ? T["mac.once.text"] : Place.appleSilicon ? T["mac.none.arm"] : T["mac.none.intel"]).foregroundColor(.muted).wraps().padding(.bottom, 16)
            HStack(spacing: 12) {
                if model.place == nil, Place.appleSilicon {
                    Button(T["mac.none.get"]) { openPage("https://github.com/jx-grxf/BeamMac/releases/latest") }.buttonStyle(Primary(small: true))
                }
                Button(T["mac.again"]) { model.searchAgain() }.buttonStyle(Secondary())
                Button(T["mac.pick.button"]) { model.pickFolder() }.buttonStyle(Secondary())
            }
            Text(T["mac.pick.hint"]).font(.system(size: 12.5)).foregroundColor(.muted).wraps().padding(.top, 12)
            MessageLine(model: model).padding(.top, 10)
        }
    }
}

struct SafetyView: View {
    @ObservedObject var model: AppModel
    var body: some View {
        Panel {
            Text(T["safety.title"]).font(heading(24))
            Text(T["safety.text"]).wraps()
            Text(T["safety.text2"]).font(.system(size: 12.5)).foregroundColor(.muted).wraps()
            Button(T["safety.ok"]) { model.safetyRead() }.buttonStyle(Primary()).keyboardShortcut(.defaultAction)
        }
    }
}

struct QuestionView: View {
    @ObservedObject var model: AppModel
    let question: AppModel.Question
    var body: some View {
        Panel {
            Text(question.text).font(.system(size: 15)).wraps()
            HStack(spacing: 12) {
                Button(question.yes) { model.question = nil; question.action() }.buttonStyle(Primary(small: true))
                Button(T["btn.cancel"]) { model.question = nil }.buttonStyle(Secondary()).keyboardShortcut(.cancelAction)
            }
        }
    }
}

/// Draws the pages with the real releases into PNG files (--shots, for the build).
@MainActor
enum Shots {
    static func take(_ folder: URL) async {
        try? Folder.make(folder)
        let m = AppModel(quiet: true)
        let before = m.settings.language
        m.setLanguage("it")
        await m.refresh()
        await m.loadCrono()
        await m.askServer()
        let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1000, height: 720), styleMask: [.titled], backing: .buffered, defer: false)
        w.contentView = NSHostingView(rootView: RootView(model: m))
        w.orderFrontRegardless()
        func shot(_ name: String, _ seconds: Double = 1) async {
            try? await Task.sleep(nanoseconds: UInt64(seconds * 1e9))
            guard let v = w.contentView, let b = v.bitmapImageRepForCachingDisplay(in: v.bounds) else { return }
            v.cacheDisplay(in: v.bounds, to: b)
            try? b.representation(using: .png, properties: [:])?.write(to: folder.file(name + ".png"))
        }
        await shot("1_map", 6)
        m.page = .crono
        await shot("2_crono")
        m.page = .online
        await shot("3_online")
        m.page = .boards
        await shot("4_boards", 4)
        m.page = .settings
        await shot("5_settings")
        m.page = .map
        m.safety = true
        await shot("6_safety")
        m.safety = false
        for l in ["en", "de", "ru"] {
            m.setLanguage(l)
            await shot("7_" + l)
        }
        m.setLanguage(before)
    }
}
