import AppKit
import SwiftUI

struct MapPage: View {
    @ObservedObject var model: AppModel

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            if model.settingUp || model.needsSetup { SetupCard(model: model, setup: model.setup) } else if model.place?.user == nil { NoPlace(model: model) } else { card }
            HStack(alignment: .firstTextBaseline) {
                Text(T["news"]).font(heading(19))
                Spacer()
                if T.lang != "en" { Text(T["news.english"]).font(.system(size: 12)).foregroundColor(.grey1) }
                TextLink(text: T["link.news"]) { openPage("https://wintrymichi.ch/news.html?lang=" + T.lang) }
            }.padding(.top, 18).padding(.bottom, 6)
            Notes(text: model.release?.body ?? "", loading: model.releases == nil && model.loadError == nil)
        }
    }

    private var card: some View {
        Card {
            HStack(alignment: .firstTextBaseline) {
                Text(model.release?.shortName ?? "Malcantone").font(heading(28)).lineLimit(1)
                Spacer()
                Badge(text: state.0, color: state.1)
            }
            Text(detail).foregroundColor(.muted).wraps().padding(.top, 3).padding(.bottom, 16)
            if let p = model.progress { ProgressLine(model: model, p: p) } else {
                HStack(spacing: 18) { buttons }
                if model.installed != nil, !model.spawns.isEmpty { spawnRow.padding(.top, 14) }
                if let b = model.installer?.previous { TextLink(text: T.f("prev.link", b.name)) { model.askRollback() }.padding(.top, 12) }
            }
            MessageLine(model: model).padding(.top, 12)
        }
    }

    @ViewBuilder private var buttons: some View {
        if model.releases == nil && model.installed == nil {
            if model.loadError != nil { Button(T["retry"]) { Task { await model.refresh() } }.buttonStyle(Primary()) }
        } else if model.upToDate || model.release == nil || held {
            Button(T["btn.play"]) { model.play(Installer.level) }.buttonStyle(Primary()).disabled(model.busy || model.starting || model.installed == nil)
            if held, !model.upToDate, model.release != nil { TextLink(text: T["btn.switch"]) { model.install() } }
        } else {
            Button(installLabel) { model.install() }.buttonStyle(Primary()).disabled(model.busy || model.checking)
            if let i = model.installed { TextLink(text: T.f("play.old", i.name)) { model.play(Installer.level) } }
        }
    }

    private var installLabel: String {
        guard let i = model.installed else { return T["btn.install"] }
        return i.channel == model.channel ? T["btn.update"] : T["btn.switch"]
    }

    private var spawnRow: some View {
        HStack(spacing: 8) {
            Text(T["spawn.label"]).foregroundColor(.muted)
            Picker("", selection: Binding(get: { model.settings.spawn ?? "" }, set: { v in model.edit { $0.spawn = v.isEmpty ? nil : v } })) {
                Text(T["spawn.last"]).tag("")
                ForEach(model.spawns) { Text($0.label).tag($0.id) }
            }.labelsHidden().frame(width: 250)
        }
    }

    private var held: Bool { model.settings.holdTag != nil && model.settings.holdTag == model.installed?.tag }

    private var state: (String, Color) {
        if model.checking { return (T["state.verifying"], .grey1) }
        guard let i = model.installed else { return (T["state.none"], .grey1) }
        if model.upToDate { return (T["state.ok"], .good) }
        if held { return (T.f("state.held", i.name), .blue1) }
        if model.release == nil || i.channel != model.channel { return (T.f("state.other", i.name), .blue1) }
        return (T["state.update"], .warn)
    }

    private var detail: String {
        guard let r = model.release else { return model.loadError ?? (model.releases == nil ? T["checking"] : T["none.channel"]) }
        let s = T.f("released", T.date(r.date))
        if model.upToDate { return s }
        if let c = model.cost { return s + "  ·  " + T.f("download.patch", T.size(c), T.size(r.mapSize)) }
        let left = model.installer?.remaining(r.mapZips) ?? r.mapSize
        return s + "  ·  " + (left < r.mapSize ? T.f("download.left", T.size(left), T.size(r.mapSize)) : T.f("download.size", T.size(r.mapSize)))
    }
}

/// The release notes: headings, lists and text of GitHub's Markdown, the pictures as a strip above.
struct Notes: View {
    let text: String, loading: Bool

    struct Line: Identifiable { let id: Int, text: AttributedString, level: Int, bullet: Bool }

    static func pictures(_ s: String) -> [URL] {
        let r = try? NSRegularExpression(pattern: #"!\[[^\]]*\]\((https://[^)\s]+)|<img[^>]*src="(https://[^"]+)""#)
        return (r?.matches(in: s, range: NSRange(s.startIndex..., in: s)) ?? []).compactMap { m in
            [1, 2].compactMap { Range(m.range(at: $0), in: s) }.first.flatMap { URL(string: String(s[$0])) }
        }
    }

    static func lines(_ s: String) -> [Line] {
        var out: [Line] = []
        for raw in s.replacingOccurrences(of: "\r", with: "").components(separatedBy: "\n") {
            var l = raw.replacingOccurrences(of: #"!\[[^\]]*\]\([^)]*\)|</?[a-zA-Z][^>]*>"#, with: "", options: .regularExpression).trimmingCharacters(in: .whitespaces)
            if l.isEmpty || l.hasPrefix("|") || l.hasPrefix("---") || l.hasPrefix("```") { continue }
            let level = l.prefix { $0 == "#" }.count
            l = String(l.dropFirst(level)).trimmingCharacters(in: .whitespaces)
            let bullet = l.hasPrefix("- ") || l.hasPrefix("* ")
            if bullet { l = String(l.dropFirst(2)) }
            let t = (try? AttributedString(markdown: l, options: .init(interpretedSyntax: .inlineOnlyPreservingWhitespace))) ?? AttributedString(l)
            out.append(Line(id: out.count, text: t, level: level, bullet: bullet))
        }
        return out
    }

    var body: some View {
        let shots = Self.pictures(text), lines = Self.lines(text)
        ScrollView {
            VStack(alignment: .leading, spacing: 7) {
                if !shots.isEmpty { strip(Array(shots.prefix(12))) }
                if lines.isEmpty { Text(loading ? T["checking"] : T["news.empty"]).foregroundColor(.muted) }
                ForEach(lines) { l in
                    HStack(alignment: .firstTextBaseline, spacing: 7) {
                        if l.bullet { Text("•") }
                        Text(l.text).font(l.level > 0 ? heading(l.level < 3 ? 16 : 14) : .system(size: 13)).wraps()
                    }.padding(.top, l.level > 0 ? 5 : 0)
                }
            }.frame(maxWidth: .infinity, alignment: .leading).padding(.trailing, 10)
        }.tint(.blue1)
    }

    private func strip(_ shots: [URL]) -> some View {
        ScrollView(.horizontal, showsIndicators: false) {
            HStack(spacing: 8) {
                ForEach(shots, id: \.self) { u in
                    Button { NSWorkspace.shared.open(u) } label: {
                        AsyncImage(url: u) { $0.resizable().aspectRatio(contentMode: .fill) } placeholder: { Color.rule }
                            .frame(width: 140, height: 79).clipShape(RoundedRectangle(cornerRadius: 7))
                    }.buttonStyle(.plain)
                }
            }
        }.frame(height: 82)
    }
}

struct CronoPage: View {
    @ObservedObject var model: AppModel

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Text(T["crono.hint"]).foregroundColor(.muted).wraps()
                if model.settingUp || model.needsSetup { SetupCard(model: model, setup: model.setup) } else if model.place?.user == nil { NoPlace(model: model) } else { card }
            }
        }
    }

    private var zip: Asset? { Crono.zip(model.race, model.cronoRelease) }

    private var state: (String, Color) {
        if model.cronoInstalled == nil { return (T["state.none"], .grey1) }
        return model.cronoCurrent ? (T["state.ok"], .good) : (T["state.update"], .warn)
    }

    private var detail: String {
        if let z = zip { return T.f("crono.detail", T.date(z.updated), T.size(z.size)) }
        return model.cronoError ?? (model.cronoRelease == nil ? T["checking"] : T["crono.none"])
    }

    private var card: some View {
        Card {
            HStack(spacing: 8) {
                Text(T["crono.race"]).foregroundColor(.muted)
                Picker("", selection: Binding(get: { model.race.id }, set: { v in model.edit { $0.cronoRace = v } })) {
                    ForEach(Crono.races) { Text($0.name).tag($0.id) }
                }.labelsHidden().frame(width: 330).disabled(model.busy)
            }.padding(.bottom, 14)
            HStack(alignment: .firstTextBaseline) {
                Text(model.race.name).font(heading(23)).lineLimit(2)
                Spacer()
                Badge(text: state.0, color: state.1)
            }
            Text(detail).foregroundColor(.muted).padding(.top, 3).padding(.bottom, 16)
            if let p = model.progress { ProgressLine(model: model, p: p) } else { HStack(spacing: 18) { buttons } }
            MessageLine(model: model).padding(.top, 12)
            Text(T["crono.info"]).foregroundColor(.muted).wraps().padding(.top, 16)
            Text(T["crono.weak"]).fontWeight(.semibold).wraps().padding(.top, 10)
        }
    }

    @ViewBuilder private var buttons: some View {
        if model.cronoCurrent {
            Button(T["btn.play"]) { model.play(model.race.level) }.buttonStyle(Primary()).disabled(model.busy || model.starting)
        } else {
            Button(model.cronoInstalled == nil ? T["btn.install"] : T["btn.update"]) { model.installCrono() }.buttonStyle(Primary()).disabled(model.busy || zip == nil)
            if model.cronoInstalled != nil { TextLink(text: T["btn.play"]) { model.play(model.race.level) } }
        }
        if model.cronoInstalled != nil { TextLink(text: T["crono.remove"], color: .bad) { model.askRemoveCrono() } }
    }
}

struct OnlinePage: View {
    @ObservedObject var model: AppModel
    @State private var copied = false

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Text(T["online.title"]).font(heading(24))
                Card {
                    HStack {
                        Text("MagliasinaNG").font(heading(20))
                        Spacer()
                        Badge(text: badge.0, color: badge.1)
                    }.padding(.bottom, 10)
                    details
                }
                Card {
                    Text(T["online.address"]).foregroundColor(.muted)
                    HStack(spacing: 14) {
                        Text(Server.address).font(.system(size: 17, weight: .semibold, design: .monospaced)).textSelection(.enabled)
                        Button(copied ? T["online.copied"] : T["online.copy"]) {
                            NSPasteboard.general.clearContents()
                            copied = NSPasteboard.general.setString(Server.address, forType: .string)
                        }.buttonStyle(Secondary())
                        Button(T["board.refresh"]) { Task { await model.askServer() } }.buttonStyle(Secondary())
                    }.padding(.top, 6)
                    Text(T.f("mac.online.how", Server.host, Int(Server.port))).wraps().padding(.top, 14)
                }
            }
        }
    }

    @ViewBuilder private var details: some View {
        if case .on(let s) = model.server {
            Text("\(s.players)" + T.f(s.players == 1 ? "online.players.one" : "online.players", s.most)).fontWeight(.semibold)
            Text(s.names.isEmpty ? T["online.players.none"] : s.names.joined(separator: " · ")).foregroundColor(.muted).padding(.top, 2)
            if let m = s.map {
                Text(T["online.map"] + ": " + m + "  ·  " + T.f("online.map.yours", model.installed?.name ?? T["online.map.none"])).foregroundColor(.muted).padding(.top, 10)
            }
        } else if case .off = model.server { Text(T["mac.online.off"]).foregroundColor(.muted) }
    }

    private var badge: (String, Color) {
        switch model.server {
        case .asking: return (T["online.checking"], .grey1)
        case .off: return (T["online.off"], .bad)
        case .on: return ("Online", .good)
        }
    }
}

struct BoardsPage: View {
    @ObservedObject var model: AppModel
    @State private var nick = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(T["board.title"]).font(heading(24))
            Text(T["safety.board"]).foregroundColor(.warn).wraps()
            HStack(spacing: 10) {
                Picker("", selection: $model.route) { ForEach(model.routes) { Text($0.title).tag(Optional($0)) } }.labelsHidden().frame(maxWidth: 330)
                Picker("", selection: $model.carClass) {
                    Text(T["board.class.all"]).tag("")
                    ForEach(["D", "C", "B", "A", "S", "X"], id: \.self) { Text($0 + " · " + T["board.class." + $0]).tag($0) }
                }.labelsHidden().frame(maxWidth: 200)
                Button(T["board.refresh"]) { Task { await model.loadBoards() } }.buttonStyle(Secondary())
            }
            table
            HStack(spacing: 10) {
                Text(T["board.nick"]).foregroundColor(.muted)
                TextField("", text: $nick).textFieldStyle(.roundedBorder).frame(width: 170)
                Button(T["board.nick.save"]) { model.saveNick(nick) }.buttonStyle(Secondary()).disabled(nick.count < 3 || nick == model.settings.boardNickname)
                Toggle(T["board.send"], isOn: Binding(get: { model.settings.boardSend }, set: { model.setSend($0) })).disabled(model.settings.boardNickname == nil)
            }
            if let n = model.boardNote { Text(n).foregroundColor(.muted).wraps() }
        }
        .task { nick = model.settings.boardNickname ?? ""; await model.loadBoards() }
        .onChange(of: model.route) { _ in Task { await model.loadBoard() } }
        .onChange(of: model.carClass) { _ in Task { await model.loadBoard() } }
    }

    private var table: some View {
        VStack(spacing: 0) {
            row(T["board.col.rank"], T["board.col.driver"], T["board.col.time"], T["board.col.car"], T["board.col.class"])
                .font(.system(size: 11, weight: .bold)).foregroundColor(.muted)
            Rectangle().fill(Color.rule).frame(height: 1)
            ScrollView {
                LazyVStack(spacing: 0) {
                    if let n = note { Text(n).foregroundColor(model.boardError == nil ? .muted : .bad).padding(20) }
                    ForEach(model.rows ?? []) { r in line(r) }
                }
            }
        }.background(Color.white).clipShape(RoundedRectangle(cornerRadius: 10)).overlay(RoundedRectangle(cornerRadius: 10).stroke(Color.rule))
    }

    private var note: String? {
        if let e = model.boardError { return e }
        guard let r = model.rows else { return T["board.loading"] }
        return r.isEmpty ? T["board.empty"] : nil
    }

    private func line(_ r: Boards.Row) -> some View {
        let mine = r.driver == model.settings.boardNickname
        let again = r.recoveries == 0 ? "" : " " + (r.recoveries == 1 ? T["board.recoveries1"] : T.f("board.recoveries", r.recoveries))
        return row("\(r.id)", r.driver, Boards.time(r.time), r.car + again, r.type).font(.system(size: 13.5, weight: mine ? .bold : .regular))
            .background(mine ? Color(0xE3EDF6) : r.id % 2 == 0 ? Color(0xFAF8F3) : .white)
    }

    private func row(_ a: String, _ b: String, _ c: String, _ d: String, _ e: String) -> some View {
        HStack(spacing: 8) {
            Text(a).frame(width: 42, alignment: .leading)
            Text(b).frame(maxWidth: .infinity, alignment: .leading)
            Text(c).monospacedDigit().frame(width: 80, alignment: .trailing)
            Text(d).frame(maxWidth: .infinity, alignment: .leading)
            Text(e).frame(width: 30)
        }.lineLimit(1).padding(.horizontal, 14).padding(.vertical, 8)
    }
}

struct SettingsPage: View {
    @ObservedObject var model: AppModel

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 14) {
                Text(T["settings"]).font(heading(24))
                MessageLine(model: model)
                folders
                versions
                TextLink(text: T["author"]) { openPage("https://www.instagram.com/beamng.ticino/") }
            }.padding(.trailing, 10)
        }
    }

    private var folders: some View {
        Card {
            label(T["settings.language"])
            Picker("", selection: Binding(get: { model.settings.language }, set: { model.setLanguage($0) })) {
                Text(T["settings.lang.auto"]).tag("auto")
                ForEach(T.languages, id: \.0) { Text($0.1).tag($0.0) }
            }.labelsHidden().frame(width: 220)
            label(T["settings.user"]).padding(.top, 16)
            Text(model.place?.user?.path ?? T["game.missing"]).font(.system(size: 12.5)).foregroundColor(.muted).textSelection(.enabled).wraps()
            HStack(spacing: 10) {
                Button(T["settings.browse"]) { model.pickFolder() }.buttonStyle(Secondary())
                if model.settings.userFolder != nil { Button(T["settings.reset"]) { model.automaticFolder() }.buttonStyle(Secondary()) }
                if let m = model.place?.mods { Button(T["settings.openmods"]) { NSWorkspace.shared.open(m) }.buttonStyle(Secondary()) }
            }.padding(.top, 8).disabled(model.busy)
        }
    }

    private var versions: some View {
        Card {
            label(T["ver.label"])
            VStack(alignment: .leading, spacing: 10) {
                toggle(T["settings.nightly"], model.channel == "nightly") { model.setChannel($0 ? "nightly" : "stable") }
                toggle(T["settings.autoupdate"], model.settings.autoUpdate) { on in model.edit { $0.autoUpdate = on } }
                toggle(model.installer?.previous.map { T.f("ver.keep.size", T.size($0.size)) } ?? T["ver.keep"], model.settings.keepPrevious) { model.setKeep($0) }
            }.disabled(model.busy)
            HStack(spacing: 10) {
                Button(T["verify.button"]) { model.verify() }.buttonStyle(Secondary())
                if let v = model.verifying { Text(T.f("verify.running", Int(v * 100))).foregroundColor(.muted) }
                Spacer()
                TextLink(text: T["settings.remove"], color: .bad) { model.askRemove() }
            }.padding(.top, 16).disabled(model.busy || model.installed == nil)
        }
    }

    private func label(_ t: String) -> some View { Text(t).font(.system(size: 14, weight: .semibold)).padding(.bottom, 8) }

    private func toggle(_ text: String, _ on: Bool, _ set: @escaping (Bool) -> Void) -> some View {
        Toggle(isOn: Binding(get: { on }, set: set)) { Text(text).wraps() }.toggleStyle(.checkbox)
    }
}
