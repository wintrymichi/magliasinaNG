import AppKit
import Foundation

/// Where BeamNG.drive lives on this Mac. The game has no Mac version: it runs in a Wine prefix, made by BeamMac (Apple Silicon) or
/// CrossOver, and its user folder is <prefix>/drive_c/users/<name>/AppData/Local/BeamNG/BeamNG.drive/current.
struct Place: Equatable {
    enum Kind: Equatable { case beamMac, crossOver, wine, custom }
    var kind: Kind
    var name: String
    var prefix: URL?
    var user: URL?              // nil: the prefix is there, but the game was never started in it
    var mods: URL? { user?.folder("mods") }
    /// Steam in the prefix.
    var steam: URL? { prefix?.file("drive_c/Program Files (x86)/Steam/steam.exe") }
    var hasGame: Bool { prefix?.file("drive_c/Program Files (x86)/Steam/steamapps/common/BeamNG.drive").exists ?? false }

    static let beamMacId = "at.johannesgrof.BeamMac"
    static let crossOverId = "com.codeweavers.CrossOver"
    static var beamMacApp: URL? { NSWorkspace.shared.urlForApplication(withBundleIdentifier: beamMacId) }
    static var crossOverApp: URL? { NSWorkspace.shared.urlForApplication(withBundleIdentifier: crossOverId) }

    /// Apple Silicon, also when this process runs through Rosetta.
    static let appleSilicon: Bool = {
        var v: Int32 = 0
        var n = MemoryLayout<Int32>.size
        return sysctlbyname("hw.optional.arm64", &v, &n, nil, 0) == 0 && v == 1
    }()

    /// The game's user folder in a prefix: "current" (since BeamNG 0.37), else the newest numbered one; the last used account wins.
    static func user(in prefix: URL) -> URL? {
        var found: [(URL, Date)] = []
        for person in prefix.folder("drive_c/users").contents where person.lastPathComponent != "Public" {
            let local = person.folder("AppData/Local")
            var dir = local.folder("BeamNG/BeamNG.drive/current")
            if !dir.isFolder {
                let old = local.folder("BeamNG.drive").contents.filter { $0.isFolder && Double($0.lastPathComponent) != nil }
                guard let newest = old.max(by: { Version.newer($1.lastPathComponent, than: $0.lastPathComponent) }) else { continue }
                dir = newest
            }
            let date = (try? dir.resourceValues(forKeys: [.contentModificationDateKey]).contentModificationDate) ?? .distantPast
            found.append((dir, date))
        }
        return found.max { $0.1 < $1.1 }?.0
    }

    static func all(home: URL = FileManager.default.homeDirectoryForCurrentUser) -> [Place] {
        let support = home.folder("Library/Application Support")
        var list: [Place] = []
        func add(_ kind: Kind, _ name: String, _ prefix: URL) {
            guard prefix.folder("drive_c").isFolder, !list.contains(where: { $0.prefix == prefix }) else { return }
            let p = Place(kind: kind, name: name, prefix: prefix, user: user(in: prefix))
            // a bottle for something else does not count
            if kind == .beamMac || p.user != nil || p.hasGame { list.append(p) }
        }
        var roots: [URL] = []
        if let h = Env["BEAMMAC_HOME"] { roots.append(URL(fileURLWithPath: h, isDirectory: true)) }
        for key in ["dataRoot", "beamMacRoot"] {      // BeamMac's own settings: its data on another disk
            if let h = CFPreferencesCopyAppValue(key as CFString, beamMacId as CFString) as? String { roots.append(URL(fileURLWithPath: h, isDirectory: true)) }
        }
        roots.append(support.folder("BeamMac"))
        for r in roots { add(.beamMac, "BeamMac", r.folder("data/prefix")) }
        for b in support.folder("CrossOver/Bottles").contents { add(.crossOver, "CrossOver: " + b.lastPathComponent, b) }
        add(.wine, "Wine", home.folder(".wine"))
        // one where the game was started already comes first
        return list.filter { $0.user != nil } + list.filter { $0.user == nil }
    }

    /// The place to use: the folder chosen by hand, else the first one found.
    static func find(_ s: Settings) -> Place? {
        if let u = Env["MAGLIASINA_USER"] ?? s.userFolder {
            let url = URL(fileURLWithPath: u, isDirectory: true)
            if var known = all().first(where: { $0.user?.path == url.path }) { known.user = url; return known }
            return Place(kind: .custom, name: url.lastPathComponent, prefix: nil, user: url)
        }
        return all().first
    }

    /// The user folder meant by a folder the player picked: the mods folder itself, the one above it, or a whole prefix.
    static func user(picked url: URL) -> URL {
        if url.lastPathComponent.lowercased() == "mods" { return url.deletingLastPathComponent() }
        if url.lastPathComponent == "drive_c", let u = user(in: url.deletingLastPathComponent()) { return u }
        return user(in: url) ?? user(in: url.folder("data/prefix")) ?? url
    }

    /// BeamNG.drive (through Wine) runs now.
    static func running() -> Bool {
        if Env["MAGLIASINA_NO_GAME_CHECK"] != nil { return false }
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/pgrep")
        p.arguments = ["-fi", "BeamNG\\.drive\\.x64\\.exe"]
        p.standardOutput = FileHandle.nullDevice
        p.standardError = FileHandle.nullDevice
        do { try p.run() } catch { return false }
        p.waitUntilExit()
        return p.terminationStatus == 0
    }

    enum Start { case map, app(String), byHand }

    /// Starts the game. In CrossOver straight into the level, through Steam; BeamMac takes no arguments for the game, so its window
    /// is opened and the player starts from there.
    func start(level: String) async throws -> Start {
        if kind == .crossOver, let app = Place.crossOverApp, let steam = steam, steam.exists, let prefix = prefix {
            let wine = app.file("Contents/SharedSupport/CrossOver/bin/wine")
            if wine.exists {
                let p = Process()
                p.executableURL = wine
                // D3D11: the game's default D3D12 has no translation on Intel Macs, and BeamMac starts it the same way
                p.arguments = ["--bottle", prefix.lastPathComponent, "--no-wait", "C:\\Program Files (x86)\\Steam\\steam.exe",
                               "-applaunch", "284160", "-gfx", "dx11", "-level", level + "/main.level.json"]
                p.standardOutput = FileHandle.nullDevice
                p.standardError = FileHandle.nullDevice
                try p.run()
                Log.write("game started in the CrossOver bottle \(prefix.lastPathComponent), level \(level)")
                return .map
            }
        }
        let app = kind == .crossOver ? Place.crossOverApp : kind == .beamMac ? Place.beamMacApp : nil
        guard let app = app else { return .byHand }
        _ = try await NSWorkspace.shared.openApplication(at: app, configuration: NSWorkspace.OpenConfiguration())
        Log.write("opened \(app.lastPathComponent)")
        return .app(app.deletingPathExtension().lastPathComponent)
    }
}
