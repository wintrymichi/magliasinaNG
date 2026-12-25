import AppKit
import SwiftUI

/// The window, or a job without one (the build's tests):
///   --install stable|nightly|<tag>   --crono 001-Magliaso_Pura   --rollback   --verify   --remove   --cost
///   --places   --setup   --setup-tools   --play <level>   --server   --update-only   --texts   --shots <folder>
/// MAGLIASINA_STOP_AFTER=<bytes> stops an install there, as the Cancel button does.
@main
enum Main {
    static func main() {
        let args = Array(CommandLine.arguments.dropFirst())
        if let first = args.first, first.hasPrefix("--"), first != "--shots" {
            Log.echo = true
            Task { @MainActor in
                do { exit(try await Headless.run(first, args.dropFirst().first)) }
                catch { Log.write("failed: \(error.localizedDescription)"); exit(error is CancellationError ? 3 : 1) }
            }
            RunLoop.main.run()
        }
        MainActor.assumeIsolated {
            let app = NSApplication.shared, d = Delegate()
            app.delegate = d
            app.mainMenu = menu()
            withExtendedLifetime(d) { app.run() }
        }
    }

    /// Without the Edit menu ⌘C and ⌘V would not work in the text field.
    @MainActor private static func menu() -> NSMenu {
        let bar = NSMenu()
        func add(_ title: String, _ items: [(String, Selector, String)]) {
            let m = NSMenu(title: title), i = NSMenuItem()
            for (t, a, k) in items { m.addItem(withTitle: t, action: a, keyEquivalent: k) }
            i.submenu = m
            bar.addItem(i)
        }
        add("MagliasinaNG", [("Hide MagliasinaNG", #selector(NSApplication.hide(_:)), "h"), ("Quit MagliasinaNG", #selector(NSApplication.terminate(_:)), "q")])
        add("Edit", [("Cut", #selector(NSText.cut(_:)), "x"), ("Copy", #selector(NSText.copy(_:)), "c"), ("Paste", #selector(NSText.paste(_:)), "v"),
                     ("Select All", #selector(NSText.selectAll(_:)), "a")])
        add("Window", [("Minimize", #selector(NSWindow.performMiniaturize(_:)), "m"), ("Close", #selector(NSWindow.performClose(_:)), "w")])
        return bar
    }
}

@MainActor
final class Delegate: NSObject, NSApplicationDelegate {
    private var window: NSWindow?
    private(set) var model: AppModel?

    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApp.setActivationPolicy(.regular)
        let args = CommandLine.arguments
        if let i = args.firstIndex(of: "--shots"), i + 1 < args.count {
            Task { await Shots.take(URL(fileURLWithPath: args[i + 1], isDirectory: true)); NSApp.terminate(nil) }
            return
        }
        Log.write("launcher \(Version.current), macOS \(ProcessInfo.processInfo.operatingSystemVersionString), \(Place.appleSilicon ? "Apple Silicon" : "Intel")")
        let m = AppModel()
        model = m
        let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 1000, height: 720), styleMask: [.titled, .closable, .miniaturizable, .resizable],
                         backing: .buffered, defer: false)
        w.title = "MagliasinaNG"
        w.isReleasedWhenClosed = false
        w.contentMinSize = NSSize(width: 900, height: 660)
        w.contentView = NSHostingView(rootView: RootView(model: m))
        w.center()
        w.setFrameAutosaveName("main")
        w.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        window = w
        Task { await m.start() }
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }

    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
        model?.cancel()             // the parts stay for next time
        return .terminateNow
    }
}

@MainActor
enum Headless {
    static func run(_ job: String, _ value: String?) async throws -> Int32 {
        var s = Settings.load()
        T.use(s.language)
        switch job {
        case "--places":
            for p in Place.all() { print(p.kind, p.name, p.user?.path ?? "(never started)", p.hasGame) }
            return 0
        case "--texts":
            // every text the code asks for is there in every language
            var wrong = 0
            for (code, _, _) in T.languages {
                T.use(code)
                for key in (try String(contentsOfFile: value ?? "", encoding: .utf8)).split(separator: "\n").map(String.init) where T[key] == key {
                    print("\(code): no text for \(key)")
                    wrong += 1
                }
            }
            return wrong == 0 ? 0 : 1
        case "--setup", "--setup-tools":
            let releases = try await GitHub.releases()
            let m = MacSetup()
            try await m.run(toolsOnly: job == "--setup-tools") { report in
                guard let r = GitHub.pick(releases, s.channel), let user = Place.find(s)?.user else { throw UserError(T["game.missing"]) }
                try await Installer(Settings.load(), user).install(r, s.channel, report)
            }
            return 0
        case "--play":
            guard let p = Place.find(s) else { throw UserError(T["game.missing"]) }
            print("started: \(try await p.start(level: value ?? Installer.level))")
            return 0
        case "--server":
            let r = await Server.ask()
            print(r.map { "online: \($0)" } ?? "offline")
            return 0
        case "--update-only":
            guard let f = await SelfUpdate.check() else { Log.write("no newer launcher"); return 4 }
            try await SelfUpdate.apply(f)
            return 0
        default: break
        }
        guard let user = Place.find(s)?.user else { throw UserError(T["game.missing"]) }
        let inst = Installer(s, user)
        s = inst.settings
        switch job {
        case "--install", "--crono", "--cost":
            let stop = Env["MAGLIASINA_STOP_AFTER"].flatMap { Int64($0) }
            var task: Task<Void, Error>?
            var shown = -1
            let report: @MainActor (Progress) -> Void = { p in
                if Int(p.part * 10) != shown { shown = Int(p.part * 10); print(p.phase, p.done, "of", p.total, T.size(Int64(p.speed)) + "/s") }
                if let n = stop, p.phase != .finish, p.done >= n { task?.cancel() }
            }
            if job == "--crono" {
                guard let r = try await GitHub.byTag(Crono.tag), let c = Crono.races.first(where: { $0.id == value }) else { throw Failure("no release or race") }
                task = Task { try await inst.installCrono(c, r, report) }
            } else {
                let all = try await GitHub.releases()
                let channel = value ?? "stable"
                guard let r = GitHub.pick(all, channel).flatMap({ ["stable", "nightly"].contains(channel) ? $0 : nil }) ?? all.first(where: { $0.tag == value })
                else { throw Failure("no release \(channel)") }
                if job == "--cost" { print("cost", await inst.updateCost(r) ?? -1, "of", r.mapSize); return 0 }
                if await inst.adopt(r, channel) { return 0 }
                task = Task { try await inst.install(r, channel == "nightly" ? "nightly" : "stable", report) }
            }
            try await task!.value
        case "--rollback": try await inst.rollback()
        case "--verify":
            let wrong = try await inst.verify { _ in }
            print(wrong ?? "every file is intact")
            return wrong == nil ? 0 : 1
        case "--spawns": print(await inst.spawns().map { "\($0.id)=\($0.label)" }.joined(separator: "\n"))
        case "--remove": try await inst.remove()
        default: throw Failure("unknown job \(job)")
        }
        return 0
    }
}
