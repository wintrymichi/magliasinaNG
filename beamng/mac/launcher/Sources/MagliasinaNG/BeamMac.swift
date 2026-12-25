import AppKit
import Foundation

/// BeamMac (github.com/jx-grxf/BeamMac, MIT, by another author) runs the Windows game on Apple Silicon. Its window only drives the
/// scripts in its Resources/BeamMac/bin, so this launcher uses the same scripts and the player never has to open it.
struct BeamMac {
    let app: URL
    let root: URL                // engines/, downloads/ and data/, BEAMMAC_HOME for the scripts

    static let steamApp = "284160"
    var bin: URL { app.folder("Contents/Resources/BeamMac/bin") }
    var prefix: URL { root.folder("data/prefix") }
    var steam: URL { prefix.folder("drive_c/Program Files (x86)/Steam") }

    /// Where BeamMac keeps its data: its own settings when the player moved it, else the usual place.
    static var roots: [URL] {
        var r: [URL] = []
        if let h = Env["BEAMMAC_HOME"] { r.append(URL(fileURLWithPath: h, isDirectory: true)) }
        for key in ["dataRoot", "beamMacRoot"] {
            if let h = preference(key) as? String { r.append(URL(fileURLWithPath: h, isDirectory: true)) }
        }
        return r + [FileManager.default.homeDirectoryForCurrentUser.folder("Library/Application Support/BeamMac")]
    }

    private static func preference(_ key: String) -> Any? { CFPreferencesCopyAppValue(key as CFString, Place.beamMacId as CFString) }

    static var folders: [URL] {
        if let f = Env["MAGLIASINA_APPS"] { return [URL(fileURLWithPath: f, isDirectory: true)] }       // tests
        return [URL(fileURLWithPath: "/Applications", isDirectory: true), FileManager.default.homeDirectoryForCurrentUser.folder("Applications")]
    }

    static func find() -> BeamMac? {
        var apps = folders.map { $0.folder("BeamMac.app") }
        if Env["MAGLIASINA_APPS"] == nil, let a = Place.beamMacApp, !a.path.hasPrefix("/Volumes/") { apps.append(a) }
        guard let app = apps.first(where: { $0.file("Contents/Resources/BeamMac/bin/beamng").exists }) else { return nil }
        // the prefix that exists already wins, as in BeamMac itself
        return BeamMac(app: app, root: roots.first { $0.folder("data/prefix").isFolder } ?? roots[0])
    }

    // ---------------------------------------------------------------------------------------------- what is there

    var toolsReady: Bool { root.file("engines/BeamNG.app/Contents/MacOS/wine").exists && steam.file("steam.exe").exists }

    /// Steam writes the account here after the first login.
    var loggedIn: Bool { (try? String(contentsOf: steam.file("config/loginusers.vdf"), encoding: .utf8))?.contains("\"AccountName\"") ?? false }

    /// The game's manifest: Steam keeps its counters current during a download.
    private var manifest: [String: String] {
        var out: [String: String] = [:]
        for line in ((try? String(contentsOf: steam.file("steamapps/appmanifest_\(Self.steamApp).acf"), encoding: .utf8)) ?? "").split(whereSeparator: \.isNewline) {
            let p = line.split(separator: "\"", omittingEmptySubsequences: false)      // <tab>"key"<tabs>"value"
            if p.count >= 5, out[String(p[1])] == nil { out[String(p[1])] = String(p[3]) }
        }
        return out
    }

    /// The game is whole. StateFlags 4: installed; Steam adds 2, 256, 512, 1024... while an update waits or runs.
    var gameReady: Bool { steam.file("steamapps/common/BeamNG.drive/Bin64/BeamNG.drive.x64.exe").exists && (Int(manifest["StateFlags"] ?? "") ?? 0) & 4 != 0 }

    /// Bytes done and in all of Steam's download (then of its unpacking), or nil before Steam has started it.
    var download: (done: Int64, total: Int64)? {
        let m = manifest
        func n(_ k: String) -> Int64 { Int64(m[k] ?? "") ?? 0 }
        if n("BytesToDownload") > n("BytesDownloaded") { return (n("BytesDownloaded"), n("BytesToDownload")) }
        return n("BytesToStage") > 0 ? (n("BytesStaged"), n("BytesToStage")) : nil
    }

    /// The game's user folder, made before its first start so that the map is there already (BeamMac writes its settings the same way).
    func makeUser() throws {
        guard Place.user(in: prefix) == nil else { return }
        let people = prefix.folder("drive_c/users")
        let person = people.contents.first { $0.isFolder && $0.lastPathComponent != "Public" } ?? people.folder(NSUserName())
        try Folder.make(person.folder("AppData/Local/BeamNG/BeamNG.drive/current/mods"))
        Log.write("user folder made for \(person.lastPathComponent)")
    }

    // ---------------------------------------------------------------------------------------------- scripts

    /// The graphics choices of BeamMac's window, as it hands them to its script.
    private var options: [String] {
        let backend = Self.preference("backend") as? String == "d3dmetal" ? "--d3dmetal" : "--dxmt"
        let hud = Self.preference("metalHUD") as? Bool == true ? ["--hud"] : []
        if Self.preference("gamePack") as? Bool == false { return [backend] + hud + ["--stock"] }
        return [backend] + hud + ["--upscaler", Self.preference("upscaler") as? String == "off" ? "off" : "metalfx"]
    }

    /// The same choices for bin/wine, which reads them from the environment.
    private var environment: [String: String] {
        let o = options
        return ["BEAMNG_BACKEND": o.contains("--d3dmetal") ? "d3dmetal" : "dxmt", "BEAMNG_HUD": o.contains("--hud") ? "1" : "0",
                "BEAMNG_PACK": o.contains("--stock") ? "0" : "1", "BEAMNG_UPSCALER": o.last == "metalfx" ? "metalfx" : "off"]
    }

    /// Runs one of BeamMac's scripts to its end.
    @discardableResult
    func run(_ name: String, _ args: [String] = [], _ line: @escaping @Sendable (String) -> Void = { _ in }) async throws -> Int32 {
        try await Shell.run("/bin/bash", [bin.file(name).path] + args, environment.merging(["BEAMMAC_HOME": root.path]) { $1 }, line)
    }

    func openSteam() async throws { try await run("beamng", options + ["--steam-only"]) }
    /// Steam's own window to install the game: it asks for the place once.
    func openInstall() async throws { try await run("beamng", options + ["--install-game"]) }

    /// Signed in now (the live value: loginusers.vdf only says that somebody was once).
    private func online() async throws -> Bool {
        let box = Lines()
        try await run("wine", ["reg", "query", "HKCU\\Software\\Valve\\Steam\\ActiveProcess", "/v", "ActiveUser"]) { box.add($0) }
        return box.all.contains { $0.range(of: #"REG_DWORD\s+0x0*[1-9a-f]"#, options: .regularExpression) != nil }
    }

    /// Starts the game in the level: Steam first, in the background, then a second steam.exe that hands it the game's arguments, as
    /// BeamMac's script does, which has no way to add -level. When the game does not come, that script starts it, up to its menu.
    /// True: straight into the level.
    func play(_ level: String) async throws -> Bool {
        let conf = root.file("data/dxmt.conf")
        if !conf.exists {           // what BeamMac's window writes with its first settings
            let scale = await MainActor.run { NSScreen.screens.first?.backingScaleFactor ?? 2 }
            try? Data("dxgi.handleAltTab = True\nd3d11.preferredMaxFrameRate = 60\nd3d11.metalSpatialUpscaleFactor = \(scale)\ndxgi.maxFrameLatency = 2\n".utf8).write(to: conf)
        }
        try await run("beamng", options + ["--background"]) { Log.write("BeamMac: " + $0) }
        let wait = Env["MAGLIASINA_WAIT"].flatMap { Double($0) } ?? 180
        var ready = false
        let start = Date()
        while !ready, -start.timeIntervalSinceNow < wait {
            ready = try await online()
            if !ready { try await Task.sleep(nanoseconds: 2_000_000_000) }
        }
        if ready {
            let b = self
            Task.detached { try? await b.run("wine", [b.steam.file("steam.exe").path, "-silent", "-applaunch", Self.steamApp, "-gfx", "dx11", "-level", level + "/main.level.json"]) }
            Log.write("game asked for through Steam, level \(level)")
            let asked = Date()
            while -asked.timeIntervalSinceNow < wait {
                try await Task.sleep(nanoseconds: 2_000_000_000)
                if Place.running() { return true }
            }
        }
        Log.write(ready ? "the game did not come, starting it with BeamMac's script" : "Steam is not signed in, starting it with BeamMac's script")
        let code = try await run("beamng", options) { Log.write("BeamMac: " + $0) }
        guard code == 0 else { throw Failure("BeamMac: \(code)") }
        return false
    }

    // ---------------------------------------------------------------------------------------------- installing BeamMac

    /// Wine's libraries and D3DMetal come out of a "Template" of the Sikarugir project, which deletes the old ones: the one BeamMac
    /// 0.1.1 asks for (1.0.24) is gone and its setup stops with a 404 (2026-12-25). Then the parts come from one that is still
    /// there, put where bin/setup looks for them first. Nothing of BeamMac is changed.
    func libraries(_ progress: @escaping @MainActor (Double) -> Void) async throws {
        let engines = root.folder("engines"), parts = ["frameworks": "Frameworks", "dxmt": "SharedSupport/renderer/dxmt", "d3dmetal": "SharedSupport/renderer/d3dmetal"]
        if parts.keys.allSatisfy({ engines.folder($0).isFolder }) { return }
        let script = (try? String(contentsOf: bin.deletingLastPathComponent().file("lib/common.sh"), encoding: .utf8)) ?? ""
        guard let line = script.range(of: #"TEMPLATE_VERSION="[0-9.]+""#, options: .regularExpression) else { return }
        let wanted = "Template-" + script[line].split(separator: "\"")[1] + ".tar.xz"
        let links = "https://github.com/Sikarugir-App/Wrapper/releases/download/v1.0/"
        if await !GitHub.gone(links + wanted) { return }
        // the one tried with BeamMac 0.1.1; asked for by its link, because GitHub's API refuses after a few questions
        var a = Asset(name: "Template-1.0.31.tar.xz", size: 103_184_164, sha256: "39f8d3ee1bfbb6f106cddef7a6106159b49d4ac5427e7f138f1284e7091a81f5",
                      url: links + "Template-1.0.31.tar.xz", apiUrl: "", updated: .distantPast)
        if await GitHub.gone(a.url) {
            let r = try await GitHub.byTag("v1.0", of: "Sikarugir-App/Wrapper")
            guard let newest = r?.assets.filter({ $0.name.hasPrefix("Template-") && $0.name.hasSuffix(".tar.xz") && $0.sha256 != nil }).max(by: { $0.updated < $1.updated })
            else { return }
            a = newest
        }
        Log.write("\(wanted) is not online any more, taking \(a.name)")
        let data = try await Self.download(a, progress)
        let tmp = root.folder("downloads/template-" + UUID().uuidString)
        try Folder.make(tmp)
        try Folder.make(engines)
        defer { tmp.remove() }
        try data.write(to: tmp.file(a.name))
        guard try await Shell.run("/usr/bin/tar", ["-xJf", tmp.file(a.name).path, "-C", tmp.path]) == 0,
              let contents = tmp.contents.first(where: { $0.pathExtension == "app" })?.folder("Contents") else { throw Failure("\(a.name) does not open") }
        for (name, path) in parts {
            engines.folder(name).remove()
            try FileManager.default.moveItem(at: contents.folder(path), to: engines.folder(name))
        }
    }

    private static func download(_ a: Asset, _ progress: @escaping @MainActor (Double) -> Void) async throws -> Data {
        let ranges = Ranges(a)
        let watch = Task { @MainActor in
            while !Task.isCancelled { progress(Double(ranges.bytes) / Double(max(1, a.size))); try await Task.sleep(nanoseconds: 300_000_000) }
        }
        defer { watch.cancel() }
        return try await ranges.all()
    }

    /// The newest BeamMac from its author's releases, checked by GitHub's sha256, into Applications.
    static func install(_ progress: @escaping @MainActor (Double) -> Void) async throws -> BeamMac {
        guard let r = try await GitHub.latest("jx-grxf/BeamMac"), let dmg = r.assets.first(where: { $0.name.hasSuffix(".dmg") }), dmg.sha256 != nil
        else { throw Failure("no BeamMac download found") }
        Log.write("BeamMac \(r.tag): \(dmg.name), \(dmg.size) bytes")
        let tmp = FileManager.default.temporaryDirectory.folder("beammac-" + UUID().uuidString)
        try Folder.make(tmp)
        defer { tmp.remove() }
        let file = tmp.file("BeamMac.dmg"), mount = tmp.folder("disk")
        try await download(dmg, progress).write(to: file)
        try Folder.make(mount)
        guard try await Shell.run("/usr/bin/hdiutil", ["attach", file.path, "-nobrowse", "-readonly", "-mountpoint", mount.path]) == 0 else { throw Failure("the disk image does not open") }
        do {
            let app = mount.folder("BeamMac.app")
            guard Bundle(url: app)?.bundleIdentifier == Place.beamMacId, app.file("Contents/Resources/BeamMac/bin/setup").exists,
                  try await Shell.run("/usr/bin/codesign", ["--verify", "--deep", "--strict", app.path]) == 0 else { throw Failure("this is not BeamMac as its author made it") }
            guard let folder = folders.first(where: { FileManager.default.isWritableFile(atPath: $0.path) }) ?? folders.last else { throw Failure("no Applications folder") }
            try Folder.make(folder)
            let to = folder.folder("BeamMac.app")
            guard try await Shell.run("/usr/bin/ditto", [app.path, to.path]) == 0 else { throw Failure("BeamMac was not copied to \(folder.path)") }
            Log.write("BeamMac installed in \(folder.path)")
        } catch {
            _ = try? await Shell.run("/usr/bin/hdiutil", ["detach", mount.path, "-force"])
            throw error
        }
        _ = try? await Shell.run("/usr/bin/hdiutil", ["detach", mount.path, "-force"])
        guard let b = find() else { throw Failure("BeamMac not found after installing it") }
        return b
    }
}

/// Lines collected from another thread.
final class Lines: @unchecked Sendable {
    private let lock = NSLock()
    private var list: [String] = []
    func add(_ l: String) { lock.withLock { list.append(l) } }
    var all: [String] { lock.withLock { list } }
}

enum Shell {
    /// Runs a program to its end; `line` gets what it prints, colours removed (a progress bar redrawn with carriage returns counts
    /// as lines). Cancelling the task stops the program and what it started itself.
    @discardableResult
    static func run(_ path: String, _ args: [String], _ env: [String: String] = [:], _ line: @escaping @Sendable (String) -> Void = { _ in }) async throws -> Int32 {
        try Task.checkCancellation()
        let p = Process(), pipe = Pipe()
        p.executableURL = URL(fileURLWithPath: path)
        p.arguments = args
        p.environment = ProcessInfo.processInfo.environment.merging(env) { $1 }
        p.standardInput = FileHandle.nullDevice
        p.standardOutput = pipe
        p.standardError = pipe
        let buffer = Buffer()
        pipe.fileHandleForReading.readabilityHandler = { h in
            let d = h.availableData
            if d.isEmpty { h.readabilityHandler = nil } else { buffer.add(d).forEach(line) }
        }
        defer { pipe.fileHandleForReading.readabilityHandler = nil }
        // not "until the pipe closes": Steam and the game stay open and may keep it
        let code: Int32 = try await withTaskCancellationHandler {
            try await withCheckedThrowingContinuation { (c: CheckedContinuation<Int32, Error>) in
                p.terminationHandler = { c.resume(returning: $0.terminationStatus) }
                do { try p.run() } catch { p.terminationHandler = nil; c.resume(throwing: error) }
            }
        } onCancel: {
            guard p.isRunning else { return }
            let k = Process()
            k.executableURL = URL(fileURLWithPath: "/usr/bin/pkill")
            k.arguments = ["-P", String(p.processIdentifier)]
            if (try? k.run()) != nil { k.waitUntilExit() }
            p.terminate()
        }
        try Task.checkCancellation()
        try? await Task.sleep(nanoseconds: 50_000_000)          // the last lines
        return code
    }

    private final class Buffer: @unchecked Sendable {
        private let lock = NSLock()
        private var rest = Data()
        func add(_ d: Data) -> [String] {
            lock.withLock {
                rest += d
                var out: [String] = []
                while let i = rest.firstIndex(where: { $0 == 10 || $0 == 13 }) {
                    let s = String(decoding: rest[rest.startIndex..<i], as: UTF8.self).replacingOccurrences(of: "\u{1B}\\[[0-9;]*m", with: "", options: .regularExpression)
                        .trimmingCharacters(in: .whitespaces)
                    rest = Data(rest[rest.index(after: i)...])
                    if !s.isEmpty { out.append(s) }
                }
                return out
            }
        }
    }
}
