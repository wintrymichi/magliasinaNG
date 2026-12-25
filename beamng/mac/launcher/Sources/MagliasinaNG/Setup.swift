import AppKit
import SwiftUI

/// One click from an empty Apple Silicon Mac to the map: BeamMac, its Wine and Steam, the player's Steam login, the game, the map.
/// Every step first looks at what is there already, so it goes on where it stopped.
@MainActor
final class MacSetup: ObservableObject {
    enum Step: Int, CaseIterable { case tools, login, game, map }

    @Published private(set) var parts: [Step: Double] = [:]      // running steps, 0 to 1
    @Published private(set) var texts: [Step: String] = [:]
    @Published private(set) var done: Set<Step> = []
    @Published private(set) var beamMac = BeamMac.find()

    static let space: Int64 = 70 << 30                 // the game 55 GB, BeamMac and Steam, the map and its cache

    /// Apple Silicon, no other BeamNG found or chosen, and BeamMac's is not complete.
    static func needed(_ place: Place?) -> Bool {
        guard Place.appleSilicon else { return false }
        guard let p = place else { return true }
        return p.kind == .beamMac && !(BeamMac.find()?.gameReady ?? p.hasGame)
    }

    private func start(_ s: Step) { parts[s] = 0; texts[s] = nil }
    private func finish(_ s: Step) { parts[s] = nil; texts[s] = nil; done.insert(s); Log.write("setup: \(s) done") }

    /// `map` installs the map and tells how far it is.
    func run(toolsOnly: Bool = false, map: @escaping @MainActor (@escaping @MainActor (Progress) -> Void) async throws -> Void) async throws {
        parts = [:]; texts = [:]; done = []
        guard ProcessInfo.processInfo.isOperatingSystemAtLeast(OperatingSystemVersion(majorVersion: 14, minorVersion: 0, patchVersion: 0)) else { throw UserError(T["mac.setup.old"]) }
        start(.tools)
        try checkSpace()
        let b = try await tools()
        finish(.tools)
        if toolsOnly { return }

        start(.login)
        if !b.loggedIn {
            texts[.login] = T["mac.setup.login.hint"]
            try await b.openSteam()
            while !b.loggedIn { try await pause() }
        }
        finish(.login)

        start(.game)
        if !b.gameReady && b.download == nil {
            texts[.game] = T["mac.setup.game.hint"]
            try await b.openInstall()
            while b.download == nil && !b.gameReady { try await pause() }
        }

        // the map comes while Steam downloads the game
        start(.map)
        let mapWork = Task { [self] in
            try await map { p in
                self.parts[.map] = p.part
                self.texts[.map] = p.phase == .download && p.total > 1 ? T.f("dl.progress", T.size(p.done), T.size(p.total)) : nil
            }
            finish(.map)
        }
        try await withTaskCancellationHandler {
            while !b.gameReady {
                if let d = b.download {
                    parts[.game] = Double(d.done) / Double(max(1, d.total))
                    texts[.game] = T.f("dl.progress", T.size(d.done), T.size(d.total))
                }
                try await pause()
            }
            finish(.game)
            try await mapWork.value
        } onCancel: { mapWork.cancel() }
    }

    private func pause() async throws { try await Task.sleep(nanoseconds: 1_500_000_000) }

    private func checkSpace() throws {
        if let b = BeamMac.find(), b.gameReady || b.download != nil { return }
        guard Env["MAGLIASINA_NO_SPACE_CHECK"] == nil else { return }
        var u = BeamMac.roots.first { $0.isFolder } ?? BeamMac.roots[0]
        while !u.exists, u.pathComponents.count > 1 { u = u.deletingLastPathComponent() }
        let free = (try? u.resourceValues(forKeys: [.volumeAvailableCapacityForImportantUsageKey]))?.volumeAvailableCapacityForImportantUsage ?? .max
        if free < Self.space { throw UserError(T.f("mac.setup.space", T.size(Self.space), T.size(free))) }
    }

    private func tools() async throws -> BeamMac {
        let b: BeamMac
        if let there = BeamMac.find() { b = there } else { b = try await BeamMac.install { self.parts[.tools] = $0 * 0.05 } }
        beamMac = b
        if !b.toolsReady {
            if !URL(fileURLWithPath: "/Library/Apple/usr/libexec/oah/libRosettaRuntime").exists, Env["MAGLIASINA_FORCE_ARM"] == nil {
                // macOS asks for the password itself, as when BeamMac installs it
                try await Shell.run("/usr/bin/osascript", ["-e", "do shell script \"/usr/sbin/softwareupdate --install-rosetta --agree-to-license\" with administrator privileges"])
            }
            try await b.libraries { self.parts[.tools] = 0.05 + $0 * 0.25 }
            let lines = Lines()
            let code = try await b.run("setup") { l in
                lines.add(l)
                // "==> [2/6] title" and curl's bar "####   41.2%"
                if let r = l.range(of: #"\[\d+/\d+\]"#, options: .regularExpression) {
                    let n = l[r].dropFirst().dropLast().split(separator: "/").compactMap { Double($0) }
                    Log.write("BeamMac: " + l)
                    Task { @MainActor in self.parts[.tools] = 0.3 + 0.7 * (n[0] - 1) / max(1, n[1]) }
                }
            }
            guard code == 0, b.toolsReady else {
                lines.all.suffix(15).forEach { Log.write("BeamMac: " + $0) }
                throw UserError(T.f("mac.setup.failed", lines.all.last ?? "\(code)"))
            }
        }
        try b.makeUser()
        return b
    }

    /// Brings Steam's window back while the player has something to do in it.
    func showSteam() {
        guard let b = beamMac else { return }
        let login = parts[.login] != nil
        Task { if login { try? await b.openSteam() } else { try? await b.openInstall() } }
    }
}

struct SetupCard: View {
    @ObservedObject var model: AppModel
    @ObservedObject var setup: MacSetup

    var body: some View {
        Card {
            Text(T["mac.setup.title"]).font(heading(24)).padding(.bottom, 8)
            if model.settingUp {
                VStack(alignment: .leading, spacing: 13) { ForEach(MacSetup.Step.allCases, id: \.rawValue) { row($0) } }.padding(.top, 4)
                HStack(spacing: 12) {
                    if waiting { Button(T["mac.setup.steam"]) { setup.showSteam() }.buttonStyle(Primary(small: true)) }
                    Button(T["btn.cancel"]) { model.cancel() }.buttonStyle(Secondary())
                }.padding(.top, 18)
            } else {
                Text(T.f("mac.setup.text", T.size(MacSetup.space))).wraps().padding(.bottom, 16)
                HStack(spacing: 18) {
                    Button(T["mac.setup.go"]) { model.setUp() }.buttonStyle(Primary()).disabled(model.busy)
                    TextLink(text: T["mac.pick.button"]) { model.pickFolder() }
                }
                Text(T["mac.setup.terms"]).font(.system(size: 12)).foregroundColor(.muted).wraps().padding(.top, 14)
            }
            MessageLine(model: model).padding(.top, 10)
        }
    }

    /// The player has something to do in Steam.
    private var waiting: Bool { setup.parts[.login] != nil || (setup.parts[.game] == 0 && setup.parts[.map] == nil) }

    private func row(_ s: MacSetup.Step) -> some View {
        let running = setup.parts[s] != nil, done = setup.done.contains(s)
        return HStack(alignment: .top, spacing: 11) {
            Image(systemName: done ? "checkmark.circle.fill" : running ? "arrow.right.circle.fill" : "circle").font(.system(size: 17))
                .foregroundColor(done ? .good : running ? .blue1 : .grey1).frame(width: 20)
            VStack(alignment: .leading, spacing: 5) {
                Text(name(s)).font(.system(size: 14.5, weight: .semibold)).foregroundColor(running || done ? .ink : .grey1)
                if let p = setup.parts[s], p > 0 {
                    GeometryReader { g in
                        ZStack(alignment: .leading) { Capsule().fill(Color(0xE7E2D5)); Capsule().fill(Color.blue1).frame(width: max(7, g.size.width * min(1, p))) }
                    }.frame(height: 7)
                }
                if let t = setup.texts[s] { Text(t).foregroundColor(.muted).wraps() }
            }
        }
    }

    private func name(_ s: MacSetup.Step) -> String {
        switch s {
        case .tools: return T["mac.setup.step.tools"]
        case .login: return T["mac.setup.step.login"]
        case .game: return T["mac.setup.step.game"]
        case .map: return T["mac.setup.step.map"]
        }
    }
}
