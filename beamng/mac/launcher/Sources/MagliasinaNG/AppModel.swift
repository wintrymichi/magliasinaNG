import AppKit
import SwiftUI

@MainActor
final class AppModel: ObservableObject {
    enum Page { case map, crono, online, boards, settings }
    enum Server_ { case asking, off, on(Server) }
    struct Question: Identifiable {
        let id = UUID()
        let text: String, yes: String
        let action: () -> Void
    }

    @Published var page = Page.map
    @Published private(set) var settings: Settings
    @Published private(set) var place: Place?
    @Published private(set) var releases: [Release]?        // nil: not read yet
    @Published private(set) var loadError: String?
    @Published private(set) var checking = false            // hashing zips found in mods
    @Published private(set) var progress: Progress?
    @Published private(set) var busy = false
    @Published private(set) var cost: Int64?                // what the update really downloads
    @Published private(set) var spawns: [Installer.Spawn] = []
    @Published private(set) var cronoRelease: Release?
    @Published private(set) var cronoError: String?
    @Published private(set) var server = Server_.asking
    @Published private(set) var newLauncher: SelfUpdate.Found?
    @Published var message: String?
    @Published var bad = false                              // the message is an error
    @Published var question: Question?
    @Published var safety = false
    @Published private(set) var verifying: Double?

    @Published private(set) var routes: [Boards.Route] = []
    @Published var route: Boards.Route?
    @Published var carClass = ""
    @Published private(set) var rows: [Boards.Row]?
    @Published private(set) var boardError: String?
    @Published private(set) var boardNote: String?

    let setup = MacSetup()
    @Published private(set) var settingUp = false
    @Published private(set) var starting = false
    private(set) var installer: Installer?
    private var work: Task<Void, Never>?
    private var afterSafety: (() -> Void)?
    private var quiet = false                               // screenshots: nothing starts by itself

    init(quiet: Bool = false) {
        self.quiet = quiet
        let s = Settings.load()
        settings = s
        T.use(s.language)
        locate()
    }

    func edit(_ change: (inout Settings) -> Void) {
        var s = settings
        change(&s)
        if let i = installer { i.settings = s } else { s.save() }
        settings = s
    }

    private func pull() { if let i = installer { settings = i.settings } }

    var channel: String { settings.channel }
    var release: Release? { releases.flatMap { GitHub.pick($0, channel) } }
    var installed: Installed? { installer?.installed }
    var upToDate: Bool { release.map { installer?.matches($0) ?? false } ?? false }

    func say(_ text: String?, bad: Bool = false) { message = text; self.bad = bad }

    // ---------------------------------------------------------------------------------------------- start

    func locate() {
        place = Place.find(settings)
        // the game is there but was never started: its user folder can be made now
        if let p = place, p.kind == .beamMac, p.user == nil, let b = BeamMac.find(), b.gameReady {
            do { try b.makeUser(); place = Place.find(settings) } catch { Log.write("user folder: \(error.localizedDescription)") }
        }
        installer = place?.user.map { Installer(settings, $0) }
    }

    func start() async {
        if !settings.safetySeen && !quiet { safety = true }
        async let update: Void = checkLauncher()
        async let loading: Void = refresh()
        async let climbs: Void = loadCrono()
        _ = await (update, loading, climbs)
        if settings.setup, needsSetup, !quiet, !busy { setUp() }     // goes on where it was
        while !Task.isCancelled {
            await askServer()
            try? await Task.sleep(nanoseconds: 60_000_000_000)
        }
    }

    func askServer() async {
        if let s = await Server.ask() { server = .on(s) } else { server = .off }
    }

    private func checkLauncher() async { newLauncher = quiet ? nil : await SelfUpdate.check() }

    func updateLauncher() {
        guard let f = newLauncher, !busy else { return }
        run { [self] in
            say(T.f("self.updating", f.version))
            do { try await SelfUpdate.apply(f); SelfUpdate.restart() }
            catch { say(T.f("self.failed", error.localizedDescription), bad: true) }
        }
    }

    func refresh() async {
        loadError = nil
        do { releases = try await GitHub.releases() } catch {
            Log.write("releases: \(error.localizedDescription)")
            loadError = error is UserError ? error.localizedDescription : T["offline"]
        }
        await look()
        // a newer version of the installed channel comes by itself
        if settings.autoUpdate, !needsSetup, !quiet, !busy, let i = installed, i.channel == channel, settings.holdTag == nil, release != nil, !upToDate, !Place.running() { install() }
    }

    /// What is in mods, against the release shown.
    private func look() async {
        cost = nil
        guard let inst = installer else { spawns = []; return }
        if inst.installed == nil, let all = releases {
            checking = true
            for c in [channel, channel == "stable" ? "nightly" : "stable"] {
                if let r = GitHub.pick(all, c), await inst.adopt(r, c) { break }
            }
            checking = false
            pull()
        }
        spawns = await inst.spawns()
        if let r = release, inst.installed != nil, !inst.matches(r) { cost = await inst.updateCost(r) }
    }

    func setChannel(_ c: String) {
        edit { $0.channel = c }
        say(nil)
        Task { await look() }
    }

    // ---------------------------------------------------------------------------------------------- place

    var needsSetup: Bool { MacSetup.needed(place) }

    /// BeamMac, Steam, the game and the map with one click, then the game starts.
    func setUp() {
        run { [self] in
            settingUp = true
            defer { settingUp = false }
            edit { $0.setup = true }
            do {
                if release == nil { releases = try await GitHub.releases() }
                guard let r = release else { throw UserError(T["none.channel"]) }
                try await setup.run { report in
                    self.locate()
                    guard let inst = self.installer else { throw UserError(T["game.missing"]) }
                    if inst.matches(r) { return }
                    if await inst.adopt(r, self.channel) { return }
                    try await inst.install(r, self.channel, report)
                }
                pull()
                edit { $0.setup = false }
                locate()
                await look()
                page = .map
                play(Installer.level)
            } catch {
                if Task.isCancelled { pull(); edit { $0.setup = false } }
                failed(error)
            }
        }
    }

    func searchAgain() {
        locate()
        if place?.user == nil { say(T["mac.notfound"], bad: true) } else { say(nil) }
        Task { await look() }
    }

    func pickFolder() {
        let p = NSOpenPanel()
        p.canChooseDirectories = true
        p.canChooseFiles = false
        p.canCreateDirectories = true
        p.showsHiddenFiles = true
        p.message = T["mac.pick"]
        guard p.runModal() == .OK, let url = p.url else { return }
        let user = Place.user(picked: url)
        guard FileManager.default.isWritableFile(atPath: user.path) else { say(T.f("mac.readonly", user.path), bad: true); return }
        edit { $0.userFolder = user.path }
        searchAgain()
    }

    func automaticFolder() {
        edit { $0.userFolder = nil }
        searchAgain()
    }

    // ---------------------------------------------------------------------------------------------- work

    private func run(_ job: @escaping @MainActor () async -> Void) {
        guard !busy else { return }
        busy = true
        say(nil)
        work = Task {
            await job()
            pull()
            progress = nil
            busy = false
            work = nil
        }
    }

    func cancel() { work?.cancel() }

    private func failed(_ error: Error) {
        let stopped = Task.isCancelled || error is CancellationError
        Log.write(stopped ? "stopped by the player" : "failed: \(error)")
        say(stopped ? T["dl.cancelled"] : error is UserError ? error.localizedDescription : T.f("dl.failed", error.localizedDescription), bad: !stopped)
    }

    func install(_ other: Release? = nil) {
        guard let r = other ?? release, let inst = installer else { return }
        let c = r.tag == "nightly" ? "nightly" : "stable"
        run { [self] in
            // before the first progress arrives
            progress = Progress(total: r.mapSize, files: r.mapZips.count)
            do {
                try await inst.install(r, c, hold: other != nil && other != release) { self.show($0) }
                pull()
                say(T["dl.done"])
                await look()
            } catch { failed(error) }
        }
    }

    private func show(_ p: Progress) { if busy { progress = p } }

    func askRollback() {
        guard let inst = installer, let b = inst.previous else { return }
        question = Question(text: T.f("prev.ask", b.name, inst.installed?.name ?? ""), yes: T["ver.prev.button"]) { [self] in
            run { [self] in
                do { try await inst.rollback(); pull(); say(T.f("prev.done", b.name)); await look() }
                catch { say(T.f("prev.failed", error.localizedDescription), bad: true) }
            }
        }
    }

    func askRemove() {
        guard let inst = installer else { return }
        question = Question(text: T.f("settings.remove.ask", T.size(inst.installed?.size ?? 0)), yes: T["settings.remove"]) { [self] in
            run { [self] in
                do { try await inst.remove(); pull(); say(T["settings.removed"]); await look() } catch { failed(error) }
            }
        }
    }

    func verify() {
        guard let inst = installer else { return }
        guard inst.installed != nil else { say(T["verify.none"]); return }
        run { [self] in
            verifying = 0
            do {
                let wrong = try await inst.verify { p in if self.verifying != nil { self.verifying = p } }
                say(wrong.map { T.f("verify.bad", $0) } ?? T["verify.ok"], bad: wrong != nil)
            } catch { failed(error) }
            verifying = nil
        }
    }

    func setKeep(_ on: Bool) {
        edit { $0.keepPrevious = on }
        if !on { installer?.dropPrevious(); pull() }
    }

    // ---------------------------------------------------------------------------------------------- hill climbs

    var race: Crono.Race { Crono.races.first { $0.id == settings.cronoRace } ?? Crono.races[0] }
    var cronoInstalled: InstalledFile? { installer?.cronoFile(race) }
    var cronoCurrent: Bool {
        guard let f = cronoInstalled else { return false }
        guard let a = Crono.zip(race, cronoRelease) else { return true }
        return f.size == a.size && (a.sha256 == nil || f.sha256 == a.sha256)
    }

    func loadCrono() async {
        cronoError = nil
        do { cronoRelease = try await GitHub.byTag(Crono.tag) } catch { cronoError = error is UserError ? error.localizedDescription : T["offline"] }
    }

    func installCrono() {
        guard let inst = installer, let r = cronoRelease else { return }
        let c = race
        run { [self] in
            progress = Progress(total: Crono.zip(c, r)?.size ?? 0)
            do {
                try await inst.installCrono(c, r) { self.show($0) }
                say(T["crono.done"])
            } catch { failed(error) }
        }
    }

    func askRemoveCrono() {
        guard let inst = installer else { return }
        let c = race
        question = Question(text: T["crono.remove.ask"], yes: T["crono.remove"]) { [self] in
            run { [self] in
                do { try await inst.removeCrono(c); say(T["crono.removed"]) } catch { failed(error) }
            }
        }
    }

    // ---------------------------------------------------------------------------------------------- play

    /// Every start of a map shows the notice first (michi, launcher 1.20).
    func play(_ level: String) {
        guard let place = place, let inst = installer, !starting else { return }
        afterSafety = { [self] in
            inst.fixDb()
            if level == Installer.level, let s = settings.spawn, spawns.contains(where: { $0.id == s }) { inst.apply(spawn: s) }
            Task {
                starting = true
                defer { starting = false }
                if place.kind == .beamMac { say(T["mac.play.map"]) }
                do {
                    switch try await place.start(level: level) {
                    case .map: say(T["mac.play.map"])
                    case .menu: say(T["mac.play.menu"])
                    case .app(let name): say(T.f("mac.play.app", name))
                    case .byHand: say(T["mac.play.hand"])
                    }
                } catch { say(T.f("game.start.failed", error.localizedDescription), bad: true) }
            }
        }
        safety = true
    }

    func safetyRead() {
        safety = false
        if !settings.safetySeen { edit { $0.safetySeen = true } }
        let go = afterSafety
        afterSafety = nil
        go?()
    }

    // ---------------------------------------------------------------------------------------------- leaderboards

    func loadBoards() async {
        boardError = nil
        guard Boards.api != nil else { boardError = T["board.closed"]; return }
        do {
            if routes.isEmpty { routes = try await Boards.routes() }
            if route == nil { route = routes.first }
            await loadBoard()
        } catch { Log.write("leaderboards: \(error.localizedDescription)"); boardError = T["board.offline"] }
        await sendRuns()
    }

    func loadBoard() async {
        guard let r = route else { return }
        let c = carClass
        rows = nil
        boardError = nil
        do {
            let got = try await Boards.board(r, c)
            if route == r && carClass == c { rows = got }
        } catch { if route == r && carClass == c { boardError = T["board.offline"] } }
    }

    func saveNick(_ nick: String) {
        Task {
            boardNote = T["board.saving"]
            do {
                let s = try await Boards.register(nick.trimmingCharacters(in: .whitespaces), settings)
                edit { $0.boardPlayerId = s.boardPlayerId; $0.boardKey = s.boardKey; $0.boardNickname = s.boardNickname; $0.boardSend = true }
                boardNote = T.f("board.nick.ok", s.boardNickname ?? nick)
                await sendRuns()
            } catch { boardNote = error.localizedDescription }
        }
    }

    func setSend(_ on: Bool) {
        edit { $0.boardSend = on }
        if on { Task { await sendRuns() } } else { boardNote = T["board.send.off"] }
    }

    private func sendRuns() async {
        do {
            let r = try await Boards.send(settings, place?.user)
            if r.ids.isEmpty { return }
            edit { $0.boardSent += r.ids }
            var note = T.f("board.sync.done", r.kept)
            if r.ids.count > r.kept { note += " " + T.f("board.sync.refused", r.ids.count - r.kept, r.why.map { let t = T["board.why." + $0]; return t.hasPrefix("board.why.") ? $0 : t }.joined(separator: ", ")) }
            boardNote = note
            await loadBoard()
        } catch { boardNote = error is UserError ? error.localizedDescription : T["board.err.network"] }
    }

    func setLanguage(_ l: String) {
        T.use(l)
        edit { $0.language = l }
        say(nil)
        boardNote = nil
        Task { await look() }       // the start points' names
    }
}
