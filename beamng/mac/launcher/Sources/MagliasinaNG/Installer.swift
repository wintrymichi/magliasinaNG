import Foundation

struct Progress: Equatable {
    enum Phase { case download, patch, verify, finish }
    var phase = Phase.download
    var done: Int64 = 0, total: Int64 = 0
    var fetched: Int64 = 0, toFetch: Int64 = 0      // phase patch: bytes downloaded and to download for this zip
    var file = 1, files = 1
    var name = ""
    var speed = 0.0                                 // bytes a second
    var part: Double { total > 0 ? min(1, Double(done) / Double(total)) : 0 }
    var left: Double? {                             // seconds
        guard speed > 1000 else { return nil }
        return Double(phase == .patch ? max(0, toFetch - fetched) : max(0, total - done)) / speed
    }
}

/// Bytes a second over the last ten seconds. Bytes there from an earlier try do not count.
struct Speed {
    private var marks: [(t: Double, n: Int64)] = []
    mutating func restart() { marks = [] }
    mutating func track(_ n: Int64) -> Double {
        let t = ProcessInfo.processInfo.systemUptime
        if let l = marks.last, n < l.n { marks = [] }
        marks.append((t, n))
        while marks.count > 2, t - marks[0].t > 10 { marks.removeFirst() }
        guard let a = marks.first, t - a.t > 0.8 else { return 0 }
        return Double(n - a.n) / (t - a.t)
    }
}

/// Our zips in the game's mods folder: the map (one version = one zip or more) and the hill climb levels. The same rules as the
/// Windows launcher (beamng/launcher/Core/Installer.cs): download beside as .part, sha256 checked, the old zips go only when the
/// new ones are whole, the version before is kept outside mods, mods/db.json gets the new zips turned on.
@MainActor
final class Installer {
    static let level = "magliaso_pura"
    var settings: Settings { didSet { if settings != oldValue { settings.save() } } }
    let user: URL
    var mods: URL { user.folder("mods") }
    var previousFolder: URL { user.folder("magliasina_previous") }

    init(_ settings: Settings, _ user: URL) {
        self.settings = settings
        self.user = user
    }

    static func same(_ a: String, _ b: String) -> Bool { a.caseInsensitiveCompare(b) == .orderedSame }

    private func zips(_ prefix: String, _ folder: URL? = nil) -> [URL] {
        (folder ?? mods).contents.filter { let n = $0.lastPathComponent.lowercased(); return n.hasPrefix(prefix) && n.hasSuffix(".zip") }
    }

    /// Every map zip in mods and mods/repo, whoever put it there.
    var localZips: [URL] { zips(Self.level) + zips(Self.level, mods.folder("repo")) }

    private func there(_ files: [InstalledFile], _ folder: URL) -> Bool {
        !files.isEmpty && files.allSatisfy { folder.file($0.name).fileSize == $0.size }
    }

    /// The version the launcher installed, when its zips are still in mods.
    var installed: Installed? { settings.installed.flatMap { there($0.files, mods) ? $0 : nil } }
    var previous: Installed? { settings.previous.flatMap { there($0.files, previousFolder) ? $0 : nil } }

    /// The release's zips are what is installed.
    func matches(_ r: Release) -> Bool {
        guard let i = installed else { return false }
        let want = r.mapZips
        return want.count == i.files.count && want.allSatisfy { a in
            i.files.contains { Self.same($0.name, a.name) && $0.size == a.size && (a.sha256 == nil || $0.sha256 == nil || a.sha256 == $0.sha256) }
        }
    }

    private func record(_ r: Release, _ channel: String) -> Installed {
        Installed(tag: r.tag, name: r.shortName, channel: channel, files: r.mapZips.map { InstalledFile(name: $0.name, sha256: $0.sha256, size: $0.size) })
    }

    /// The release's zips are in mods already (put there by hand or by install_mac.sh): with the right sha256 they count as installed.
    func adopt(_ r: Release, _ channel: String) async -> Bool {
        let want = r.mapZips
        guard installed == nil, !want.isEmpty, want.allSatisfy({ $0.sha256 != nil && mods.file($0.name).fileSize == $0.size }) else { return false }
        for a in want {
            let file = mods.file(a.name)
            guard let got = try? await Task.detached(operation: { try await Assembler.hash(file) }).value, got == a.sha256 else { return false }
        }
        settings.installed = record(r, channel)
        Log.write("\(r.tag) found already in mods: taken as installed")
        return true
    }

    // ---------------------------------------------------------------------------------------------- download

    private func part(_ a: Asset) -> URL { mods.file(a.name + ".part") }
    private func partKey(_ a: Asset) -> URL { mods.file(a.name + ".part.txt") }
    private func key(_ a: Asset) -> String { "\(a.sha256 ?? "\(a.updated.timeIntervalSince1970)")|\(a.size)" }
    private func ownPart(_ a: Asset) -> Bool { (try? String(contentsOf: partKey(a), encoding: .utf8)) == key(a) }

    /// An installed zip with the very same bytes under another name.
    private func twin(_ a: Asset) -> URL? {
        guard let sha = a.sha256 else { return nil }
        for (i, folder) in [(installed, mods), (previous, previousFolder)] {
            if let f = i?.files.first(where: { $0.sha256 == sha && $0.size == a.size }) { return folder.file(f.name) }
        }
        return nil
    }

    /// Bytes a plain download of the release still needs.
    func remaining(_ assets: [Asset]) -> Int64 {
        assets.reduce(0) { sum, a in
            if twin(a) != nil { return sum }
            return sum + a.size - (ownPart(a) ? min(part(a).fileSize ?? 0, a.size) : 0)
        }
    }

    /// Bytes the update to this release really downloads, or nil when there is nothing here to build it from.
    func updateCost(_ r: Release) async -> Int64? {
        let olds = localZips + zips(Self.level, previousFolder)
        var sum: Int64 = 0, less = false
        for a in r.mapZips {
            if twin(a) != nil { less = true; continue }
            if let p = try? await Updates.open(r, a, olds), p.toDownload + p.fileSize < a.size { less = true; sum += p.toDownload + p.fileSize } else { sum += a.size }
        }
        return less ? sum : nil
    }

    static func freeSpace(_ url: URL) -> Int64? {
        var u = url
        while !u.exists, u.pathComponents.count > 1 { u.deleteLastPathComponent() }
        let v = try? u.resourceValues(forKeys: [.volumeAvailableCapacityForImportantUsageKey, .volumeAvailableCapacityKey])
        let n = max(v?.volumeAvailableCapacityForImportantUsage ?? 0, Int64(v?.volumeAvailableCapacity ?? 0))
        return n > 0 ? n : nil
    }

    private func check(_ assets: [Asset]) throws {
        if Place.running() { throw UserError(T["game.running"]) }
        do { try Folder.make(mods) } catch { throw UserError(T.f("mac.readonly", mods.path)) }
        guard FileManager.default.isWritableFile(atPath: mods.path) else { throw UserError(T.f("mac.readonly", mods.path)) }
        let need = remaining(assets) + 200 << 20
        if let free = Self.freeSpace(mods), free < need { throw UserError(T.f("dl.space", T.size(need), T.size(free))) }
    }

    /// Brings the asset's .part to the whole, checked zip.
    private func fetch(_ r: Release, _ a: Asset, _ olds: [URL], _ report: @escaping @Sendable (Progress.Phase, Int64, Int64, Int64) -> Void) async throws {
        let part = part(a)
        if !ownPart(a) { part.remove(); try Data(key(a).utf8).write(to: partKey(a)) }
        if let t = twin(a) {
            part.remove()
            try FileManager.default.copyItem(at: t, to: part)       // a clone on APFS: at once, no space
            Log.write("\(a.name): same content as \(t.lastPathComponent)")
            report(.verify, a.size, 0, 0)
            return
        }
        let start = Date()
        // only what changed
        do {
            if (part.fileSize ?? 0) < a.size, let p = try await Updates.open(r, a, olds), p.toDownload < a.size / 10 * 9 {
                let ranges = Ranges(a), all = p.toDownload + p.fileSize
                let ok = try await Assembler.write(p.pieces(ranges), size: a.size, sha256: a.sha256, to: part, resumed: { report(.patch, $0, p.fileSize, all) },
                                                   written: { report($0 < a.size ? .patch : .verify, $0, p.fileSize + ranges.bytes, max(all, p.fileSize + ranges.bytes)) })
                Log.write("update: \(a.name) \(ok ? "built" : "WRONG sha256, downloading it whole"): \(p.fileSize + ranges.bytes) bytes downloaded instead of \(a.size), "
                    + "\(p.rescued) files taken from the release again, \(Int(-start.timeIntervalSinceNow)) s")
                if ok { return }
                try Data(key(a).utf8).write(to: partKey(a))
            }
        } catch {
            if Task.isCancelled || error is CancellationError { throw CancellationError() }
            Log.write("update: \(a.name) not built, downloading it: \(error.localizedDescription)")
        }
        let ranges = Ranges(a)
        let ok = try await Assembler.write(Assembler.download(ranges), size: a.size, sha256: a.sha256, to: part,
                                           resumed: { if $0 > 0 { Log.write("\(a.name): going on from \($0) bytes") }; report(.download, $0, 0, 0) },
                                           written: { report($0 < a.size ? .download : .verify, $0, 0, 0) })
        guard ok else { partKey(a).remove(); throw UserError(T["dl.badhash"]) }
        Log.write("\(a.name): complete and checked, \(ranges.bytes) bytes downloaded, \(Int(-start.timeIntervalSinceNow)) s")
    }

    private func fetchAll(_ r: Release, _ assets: [Asset], _ olds: [URL], _ report: @escaping @MainActor (Progress) -> Void) async throws {
        let box = ProgressBox(Progress(total: assets.reduce(0) { $0 + $1.size }, files: assets.count), report)
        var before: Int64 = 0
        for (i, a) in assets.enumerated() {
            let b = before
            box.next(i + 1, a.name)
            try await fetch(r, a, olds) { phase, at, got, all in box.set(phase, b + at, got, all) }
            before += a.size
        }
        report(Progress(phase: .finish, done: 1, total: 1))
    }

    /// Installs the release's map zips.
    func install(_ r: Release, _ channel: String, hold: Bool = false, _ report: @escaping @MainActor (Progress) -> Void) async throws {
        let want = r.mapZips
        guard !want.isEmpty else { throw Failure("no map zip on " + r.tag) }
        try check(want)
        Log.write("install of \(r.tag) into \(mods.path)")
        try await fetchAll(r, want, localZips + zips(Self.level, previousFolder), report)
        if Place.running() { throw UserError(T["game.running"]) }

        var gone: [String] = []
        if settings.keepPrevious, let old = installed, !matches(r) { keep(old); gone += old.files.map(\.name) }
        for f in localZips { gone.append(f.lastPathComponent); try FileManager.default.removeItem(at: f) }
        for a in want {
            try FileManager.default.moveItem(at: part(a), to: mods.file(a.name))
            partKey(a).remove()
        }
        await clearCache(Self.level)
        settings.installed = record(r, channel)
        settings.holdTag = hold ? r.tag : nil
        fixDb(removed: gone)
        Log.write("installed \(r.tag)")
    }

    /// The installed version moves out of mods (a rename), to go back without a download.
    private func keep(_ old: Installed) {
        dropPrevious()
        do {
            try Folder.make(previousFolder)
            for f in old.files { try FileManager.default.moveItem(at: mods.file(f.name), to: previousFolder.file(f.name)) }
            settings.previous = old
        } catch {
            Log.write("previous version not kept: \(error.localizedDescription)")
            previousFolder.remove()
        }
    }

    func dropPrevious() {
        previousFolder.remove()
        settings.previous = nil
    }

    /// Swaps the installed version with the one before, and stays there until the player installs another.
    func rollback() async throws {
        if Place.running() { throw UserError(T["game.running"]) }
        guard let back = previous else { throw UserError(T["prev.none"]) }
        let swap = user.folder("magliasina_swap"), fm = FileManager.default
        let now = installed
        swap.remove()
        try Folder.make(swap)
        for f in now?.files ?? [] { try fm.moveItem(at: mods.file(f.name), to: swap.file(f.name)) }
        for f in back.files {
            mods.file(f.name).remove()
            try fm.moveItem(at: previousFolder.file(f.name), to: mods.file(f.name))
        }
        for f in now?.files ?? [] { try fm.moveItem(at: swap.file(f.name), to: previousFolder.file(f.name)) }
        swap.remove()
        settings.installed = back
        settings.previous = now
        settings.holdTag = back.tag
        await clearCache(Self.level)
        fixDb(removed: now?.files.map(\.name) ?? [])
        Log.write("back to \(back.tag)")
    }

    /// The name of the first damaged zip, or nil.
    func verify(_ progress: @escaping @MainActor (Double) -> Void) async throws -> String? {
        guard let i = installed else { return nil }
        var before: Int64 = 0
        for f in i.files {
            let file = mods.file(f.name), b = before, total = Double(max(1, i.size))
            let got = try await Task.detached { try await Assembler.hash(file) { n in Task { @MainActor in progress(Double(b + n) / total) } } }.value
            if let want = f.sha256, got != want { settings.installed = nil; Log.write("verify: \(f.name) is damaged"); return f.name }
            before += f.size
        }
        return nil
    }

    func remove() async throws {
        if Place.running() { throw UserError(T["game.running"]) }
        let gone = localZips
        for f in gone { try FileManager.default.removeItem(at: f) }
        for f in mods.contents where f.lastPathComponent.hasPrefix(Self.level) && f.lastPathComponent.contains(".zip.part") { f.remove() }
        dropPrevious()
        settings.installed = nil
        settings.holdTag = nil
        await clearCache(Self.level)
        fixDb(removed: gone.map(\.lastPathComponent))
        Log.write("map removed")
    }

    /// What the game converted for the old zip: a new zip with older file dates would keep using it.
    private func clearCache(_ level: String) async {
        let cache = user.folder("temp/levels/" + level)
        await Task.detached { cache.remove() }.value
    }

    // ---------------------------------------------------------------------------------------------- hill climbs

    func cronoFile(_ c: Crono.Race) -> InstalledFile? {
        settings.crono.first { $0.name.lowercased().hasPrefix(c.level) && mods.file($0.name).fileSize == $0.size }
    }

    func installCrono(_ c: Crono.Race, _ r: Release, _ report: @escaping @MainActor (Progress) -> Void) async throws {
        guard let a = Crono.zip(c, r) else { throw UserError(T["crono.none"]) }
        try check([a])
        let olds = zips(c.level)
        try await fetchAll(r, [a], olds, report)
        if Place.running() { throw UserError(T["game.running"]) }
        for f in olds { try FileManager.default.removeItem(at: f) }
        try FileManager.default.moveItem(at: part(a), to: mods.file(a.name))
        partKey(a).remove()
        settings.crono = settings.crono.filter { !$0.name.lowercased().hasPrefix(c.level) } + [InstalledFile(name: a.name, sha256: a.sha256, size: a.size)]
        await clearCache(c.level)
        fixDb(removed: olds.map(\.lastPathComponent))
        Log.write("installed \(a.name)")
    }

    func removeCrono(_ c: Crono.Race) async throws {
        if Place.running() { throw UserError(T["game.running"]) }
        let gone = zips(c.level)
        for f in gone { try FileManager.default.removeItem(at: f) }
        settings.crono.removeAll { $0.name.lowercased().hasPrefix(c.level) }
        await clearCache(c.level)
        fixDb(removed: gone.map(\.lastPathComponent))
    }

    // ---------------------------------------------------------------------------------------------- the game's files

    /// mods/db.json: entries of removed zips go, ours are turned on (BeamNG turns every mod off after a game update), our test
    /// overlays zz_mng* off. A copy of the old file is kept in the launcher's folder.
    func fixDb(removed: [String] = []) {
        let db = mods.file("db.json")
        guard db.exists else { return }
        let ours = Set(((settings.installed?.files ?? []) + settings.crono).map { $0.name.lowercased() })
        let gone = Set(removed.map { $0.lowercased() }).subtracting(ours)
        do {
            let data = try Data(contentsOf: db)
            guard var root = try JSONSerialization.jsonObject(with: data) as? [String: Any], var list = root["mods"] as? [String: Any] else { return }
            var changed = 0
            for (key, value) in list {
                guard var e = value as? [String: Any] else { continue }
                // BeamMP's session copies have our names: turned on here, the map would load twice
                if ["fullpath", "dirname"].contains(where: { (e[$0] as? String)?.lowercased().contains("/multiplayer/") ?? false }) { continue }
                let named = (e["filename"] as? String).flatMap { $0.isEmpty ? nil : $0 } ?? key + ".zip"
                let file = (named.replacingOccurrences(of: "\\", with: "/") as NSString).lastPathComponent.lowercased()
                let on = e["active"] as? Bool
                if gone.contains(file) { list[key] = nil; changed += 1 }
                else if ours.contains(file), on != true { e["active"] = true; list[key] = e; changed += 1 }
                else if file.hasPrefix("zz_mng"), on != false { e["active"] = false; list[key] = e; changed += 1 }
            }
            if changed == 0 { return }
            root["mods"] = list
            try Folder.make(Folder.own)
            try data.write(to: Folder.own.file("db.json.bak"), options: .atomic)
            try JSONSerialization.data(withJSONObject: root, options: [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]).write(to: db, options: .atomic)
            Log.write("mods/db.json: \(changed) entries changed")
        } catch { Log.write("mods/db.json not changed: \(error.localizedDescription)") }
    }

    struct Spawn: Identifiable, Hashable { let id: String, label: String }

    /// The start points of the installed map, from the info.json in its zip.
    func spawns() async -> [Spawn] {
        let files = (installed?.files ?? []).map { mods.file($0.name) }
        let info: Data? = await Task.detached {
            for f in files { if let d = (try? ZipFile(f))?.text("levels/magliaso_pura/info.json") { return d } }
            return nil
        }.value
        guard let d = info, let o = try? JSONSerialization.jsonObject(with: d) as? [String: Any], let list = o["spawnPoints"] as? [[String: Any]] else { return [] }
        let first = o["defaultSpawnPointName"] as? String
        func place(_ id: String) -> Int { id == first ? 0 : id == "spawn_mid" ? 1 : id == "spawn_pura" ? 2 : 3 }
        return list.compactMap { $0["objectname"] as? String }.filter { !$0.isEmpty }.map { Spawn(id: $0, label: Self.pretty($0)) }
            .sorted { (place($0.id), $0.label) < (place($1.id), $1.label) }
    }

    /// spawn_ponte_tresa -> Ponte Tresa.
    static func pretty(_ id: String) -> String {
        if id == "spawn_mid" || id == "spawn_pura" { return T[id.replacingOccurrences(of: "_", with: ".")] }
        let words = (id.hasPrefix("spawn_") ? String(id.dropFirst(6)) : id).split(separator: "_").map { $0.lowercased() }
        let small: Set = ["di", "da", "del", "della", "al", "sul", "d"]
        return words.enumerated().map { $0.offset > 0 && small.contains($0.element) ? $0.element : $0.element.capitalized }
            .joined(separator: " ").replacingOccurrences(of: " d ", with: " d'")
    }

    /// The start point where the game itself keeps the last one used (settings/cloud/game-state.json).
    func apply(spawn: String) {
        let f = user.file("settings/cloud/game-state.json")
        do {
            var root: [String: Any] = [:]
            if f.exists {
                guard let o = try JSONSerialization.jsonObject(with: Data(contentsOf: f)) as? [String: Any] else { return }
                root = o
            }
            var levels = root["levels"] as? [String: Any] ?? [:]
            var level = levels[Self.level] as? [String: Any] ?? [:]
            if level["defaultSpawnPointName"] as? String == spawn { return }
            level["defaultSpawnPointName"] = spawn
            levels[Self.level] = level
            root["levels"] = levels
            try Folder.make(f.deletingLastPathComponent())
            try JSONSerialization.data(withJSONObject: root, options: [.withoutEscapingSlashes]).write(to: f, options: .atomic)
            Log.write("start point: \(spawn)")
        } catch { Log.write("start point not set: \(error.localizedDescription)") }
    }
}

/// Collects the progress of a download on any thread and passes it on at most every 150 ms.
final class ProgressBox: @unchecked Sendable {
    private let lock = NSLock()
    private var p: Progress
    private var speed = Speed()
    private var last = 0.0
    private let report: @MainActor (Progress) -> Void

    init(_ p: Progress, _ report: @escaping @MainActor (Progress) -> Void) { self.p = p; self.report = report }

    func next(_ file: Int, _ name: String) { lock.withLock { p.file = file; p.name = name; speed.restart(); last = 0 } }

    func set(_ phase: Progress.Phase, _ done: Int64, _ fetched: Int64, _ toFetch: Int64) {
        let now = ProcessInfo.processInfo.systemUptime
        let out: Progress? = lock.withLock {
            guard now - last > 0.15 || phase != p.phase else { return nil }
            if phase != p.phase { speed.restart() }
            last = now
            p.phase = phase
            p.done = done
            p.fetched = fetched
            p.toFetch = toFetch
            p.speed = speed.track(phase == .patch ? fetched : done)
            return p
        }
        if let o = out { Task { @MainActor in report(o) } }
    }
}

/// The time trials of the map as levels of their own (release "cronoscalata"; the names are those of beamng/pipeline/cronoscalata.py).
enum Crono {
    struct Race: Identifiable, Hashable {
        let id: String, level: String
        var name: String { T["race." + id.prefix(3)] }
    }
    static let tag = "cronoscalata"
    static let races = [
        Race(id: "001-Magliaso_Pura", level: "magliasina_cronoscalata"), Race(id: "002-Penudria", level: "magliasina_crono_penudria"),
        Race(id: "003-Astano_Banco", level: "magliasina_crono_astano"), Race(id: "004-Giro_villaggi", level: "magliasina_crono_villaggi"),
        Race(id: "005-Prova_speciale_Aranno", level: "magliasina_rally_aranno"),
    ]
    static func zip(_ c: Race, _ r: Release?) -> Asset? {
        r?.assets.filter { $0.name.lowercased().hasPrefix(c.level) && $0.name.lowercased().hasSuffix(".zip") }.min { $0.name.count < $1.name.count }
    }
}
