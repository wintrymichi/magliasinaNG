import Foundation

/// An error whose message is written for the player (shown as it is).
struct UserError: LocalizedError {
    let text: String
    init(_ text: String) { self.text = text }
    var errorDescription: String? { text }
}

struct Failure: LocalizedError {
    let text: String
    init(_ text: String) { self.text = text }
    var errorDescription: String? { text }
}

enum Env {
    static subscript(_ key: String) -> String? {
        guard let v = ProcessInfo.processInfo.environment[key]?.trimmingCharacters(in: .whitespacesAndNewlines), !v.isEmpty else { return nil }
        return v
    }
}

/// This launcher's version (Info.plist, from the VERSION file). MAGLIASINA_PRETEND_VERSION makes it take itself for an older one (test).
enum Version {
    static let current = Env["MAGLIASINA_PRETEND_VERSION"] ?? (Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String) ?? "0.0.0"

    static func newer(_ a: String, than b: String) -> Bool {
        let x = numbers(a), y = numbers(b)
        for i in 0..<max(x.count, y.count) {
            let p = i < x.count ? x[i] : 0, q = i < y.count ? y[i] : 0
            if p != q { return p > q }
        }
        return false
    }

    private static func numbers(_ s: String) -> [Int] { s.split(separator: ".").map { Int($0) ?? 0 } }
}

/// ~/Library/Application Support/MagliasinaNG: launcher.json, launcher.log, the update files (MAGLIASINA_LAUNCHER_DIR moves it, for the tests).
enum Folder {
    static let own: URL = {
        if let d = Env["MAGLIASINA_LAUNCHER_DIR"] { return URL(fileURLWithPath: d, isDirectory: true) }
        return FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0].appendingPathComponent("MagliasinaNG", isDirectory: true)
    }()

    static func make(_ url: URL) throws { try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true) }
}

enum Log {
    private static let queue = DispatchQueue(label: "log")
    static let file = Folder.own.appendingPathComponent("launcher.log")
    static var echo = false

    static func write(_ text: String) {
        let line = ISO8601DateFormatter().string(from: Date()) + " " + text + "\n"
        if echo { print(text) }
        queue.sync {
            try? Folder.make(Folder.own)
            if let h = try? FileHandle(forWritingTo: file) {
                defer { try? h.close() }
                if let end = try? h.seekToEnd(), end > 1 << 20 { try? h.truncate(atOffset: 0) }
                try? h.write(contentsOf: Data(line.utf8))
            } else { try? Data(line.utf8).write(to: file) }
        }
    }
}

struct InstalledFile: Codable, Equatable {
    var name: String
    var sha256: String?
    var size: Int64
}

struct Installed: Codable, Equatable {
    var tag: String
    var name: String
    var channel: String
    var files: [InstalledFile]
    var size: Int64 { files.reduce(0) { $0 + $1.size } }
}

/// What the launcher remembers: launcher.json. Every property is optional in the file, so an older file can always be read.
struct Settings: Codable, Equatable {
    var channel = "stable"
    var language = "auto"
    var userFolder: String?             // chosen by hand; nil: found by itself
    var autoUpdate = true
    var keepPrevious = true
    var holdTag: String?                // the player went back to this version: no automatic update away from it
    var installed: Installed?
    var previous: Installed?
    var crono: [InstalledFile] = []
    var cronoRace: String?
    var spawn: String?
    var safetySeen = false
    var setup = false                   // «Install everything» was started and is not finished
    var boardSend = false
    var boardNickname: String?
    var boardPlayerId: String?
    var boardKey: String?
    var boardSent: [String] = []

    init() {}

    init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        channel = try c.decodeIfPresent(String.self, forKey: .channel) ?? channel
        language = try c.decodeIfPresent(String.self, forKey: .language) ?? language
        userFolder = try c.decodeIfPresent(String.self, forKey: .userFolder)
        autoUpdate = try c.decodeIfPresent(Bool.self, forKey: .autoUpdate) ?? autoUpdate
        keepPrevious = try c.decodeIfPresent(Bool.self, forKey: .keepPrevious) ?? keepPrevious
        holdTag = try c.decodeIfPresent(String.self, forKey: .holdTag)
        installed = try c.decodeIfPresent(Installed.self, forKey: .installed)
        previous = try c.decodeIfPresent(Installed.self, forKey: .previous)
        crono = try c.decodeIfPresent([InstalledFile].self, forKey: .crono) ?? []
        cronoRace = try c.decodeIfPresent(String.self, forKey: .cronoRace)
        spawn = try c.decodeIfPresent(String.self, forKey: .spawn)
        safetySeen = try c.decodeIfPresent(Bool.self, forKey: .safetySeen) ?? false
        setup = try c.decodeIfPresent(Bool.self, forKey: .setup) ?? false
        boardSend = try c.decodeIfPresent(Bool.self, forKey: .boardSend) ?? false
        boardNickname = try c.decodeIfPresent(String.self, forKey: .boardNickname)
        boardPlayerId = try c.decodeIfPresent(String.self, forKey: .boardPlayerId)
        boardKey = try c.decodeIfPresent(String.self, forKey: .boardKey)
        boardSent = try c.decodeIfPresent([String].self, forKey: .boardSent) ?? []
    }

    private static var file: URL { Folder.own.appendingPathComponent("launcher.json") }

    static func load() -> Settings {
        guard let d = try? Data(contentsOf: file) else { return Settings() }
        do { return try JSONDecoder().decode(Settings.self, from: d) } catch {
            Log.write("launcher.json not read: \(error)")
            try? FileManager.default.removeItem(at: file.appendingPathExtension("bad"))
            try? FileManager.default.moveItem(at: file, to: file.appendingPathExtension("bad"))
            return Settings()
        }
    }

    func save() {
        do {
            try Folder.make(Folder.own)
            let e = JSONEncoder()
            e.outputFormatting = [.prettyPrinted, .sortedKeys]
            try e.encode(self).write(to: Settings.file, options: .atomic)
        } catch { Log.write("launcher.json not saved: \(error.localizedDescription)") }
    }
}

extension URL {
    var exists: Bool { FileManager.default.fileExists(atPath: path) }
    var isFolder: Bool {
        var d: ObjCBool = false
        return FileManager.default.fileExists(atPath: path, isDirectory: &d) && d.boolValue
    }
    /// Bytes of the file, or nil when it is not there.
    var fileSize: Int64? { ((try? FileManager.default.attributesOfItem(atPath: path))?[.size] as? NSNumber)?.int64Value }
    func file(_ name: String) -> URL { appendingPathComponent(name) }
    func folder(_ name: String) -> URL { appendingPathComponent(name, isDirectory: true) }
    /// What is in the folder (empty when it cannot be read).
    var contents: [URL] { (try? FileManager.default.contentsOfDirectory(at: self, includingPropertiesForKeys: nil)) ?? [] }
    func remove() { try? FileManager.default.removeItem(at: self) }
}
