import AppKit
import Foundation

/// The launcher updates itself from the release "launcher", like the Windows one: launcher_mac_version.txt says the newest
/// version, MagliasinaNG-mac.zip holds the app. The new app is checked (GitHub's sha256, its signature is whole, it is this app),
/// takes the place of the running one and is started.
enum SelfUpdate {
    static let zip = "MagliasinaNG-mac.zip", versionFile = "launcher_mac_version.txt"
    static var tag: String { Env["MAGLIASINA_LAUNCHER_TAG"] ?? "launcher" }

    struct Found { let version: String, asset: Asset }

    static func check() async -> Found? {
        do {
            guard let r = try await GitHub.byTag(tag), let v = r.assets.first(where: { $0.name == versionFile }),
                  let a = r.assets.first(where: { $0.name == zip }), a.sha256 != nil else { return nil }
            let text = String(decoding: try await Ranges(v).all(), as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
            Log.write("launcher on GitHub: \(text), this one: \(Version.current)")
            return Version.newer(text, than: Version.current) ? Found(version: text, asset: a) : nil
        } catch { Log.write("launcher update check: \(error.localizedDescription)"); return nil }
    }

    private static func run(_ tool: String, _ args: [String]) throws {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: tool)
        p.arguments = args
        try p.run()
        p.waitUntilExit()
        guard p.terminationStatus == 0 else { throw Failure("\(tool): \(p.terminationStatus)") }
    }

    /// Puts the new app in place of this one.
    static func apply(_ f: Found) async throws {
        let me = Bundle.main.bundleURL, fm = FileManager.default
        // macOS runs an app opened straight from Downloads out of a hidden read-only copy
        guard me.pathExtension == "app", !me.path.contains("/AppTranslocation/"), fm.isWritableFile(atPath: me.deletingLastPathComponent().path)
        else { throw UserError(T["mac.move"]) }
        let bytes = try await Ranges(f.asset).all()
        let work = try fm.url(for: .itemReplacementDirectory, in: .userDomainMask, appropriateFor: me, create: true)
        defer { work.remove() }
        let file = work.file("new.zip"), out = work.folder("out")
        try bytes.write(to: file)
        try run("/usr/bin/ditto", ["-xk", file.path, out.path])
        guard let app = out.contents.first(where: { $0.pathExtension == "app" }), let b = Bundle(url: app),
              b.bundleIdentifier == Bundle.main.bundleIdentifier,
              b.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String == f.version else { throw Failure("not the launcher \(f.version)") }
        try run("/usr/bin/codesign", ["--verify", "--deep", "--strict", app.path])
        _ = try fm.replaceItemAt(me, withItemAt: app)
        Log.write("launcher updated to \(f.version)")
    }

    /// Starts the app again once this process has ended.
    @MainActor static func restart() {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/bin/sh")
        p.arguments = ["-c", "while kill -0 \"$1\" 2>/dev/null; do sleep 0.2; done; open \"$2\"", "sh", "\(getpid())", Bundle.main.bundleURL.path]
        do { try p.run(); NSApp.terminate(nil) } catch { Log.write("restart: \(error.localizedDescription)") }
    }
}
