import Foundation
import Network

/// The official BeamMP server's state: a TCP connection that sends the byte I gets a 4-byte little-endian length and the JSON of
/// the server's last heartbeat (docs/lezioni/launcher.md).
struct Server: Equatable {
    static let host = "server.wintrymichi.ch"
    static let port: UInt16 = 30814
    static var address: String { "\(host):\(port)" }
    var players = 0, most = 0
    var names: [String] = []
    var map: String?

    static func parse(_ reply: Data) throws -> Server {
        guard reply.count >= 4 else { throw Failure("a short reply") }
        let n = Int(reply.withUnsafeBytes { $0.u32(0) })
        guard n <= reply.count - 4 else { throw Failure("a reply cut short") }
        var s = Server()
        if n == 0 { return s }          // online, tells nothing
        guard let o = try JSONSerialization.jsonObject(with: Data(reply.dropFirst(4).prefix(n))) as? [String: Any] else { throw Failure("not a JSON object") }
        func text(_ k: String) -> String { o[k].map { "\($0)" } ?? "" }
        s.players = Int(text("players")) ?? 0
        s.most = Int(text("maxplayers")) ?? 0
        s.names = text("playerslist").split(separator: ";").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
        let mods = text("modlist")
        if let r = mods.range(of: #"magliaso_pura_v\d+(\.\d+)*"#, options: [.regularExpression, .caseInsensitive]) { s.map = String(mods[r].dropFirst(14)) }
        return s
    }

    /// nil: the server does not answer within 6 seconds.
    static func ask() async -> Server? {
        await withCheckedContinuation { done in
            let queue = DispatchQueue(label: "server")
            let c = NWConnection(host: NWEndpoint.Host(host), port: NWEndpoint.Port(rawValue: port)!, using: .tcp)
            var finished = false, reply = Data()
            func end(_ s: Server?) {
                if finished { return }
                finished = true
                c.cancel()
                done.resume(returning: s)
            }
            func read() {
                c.receive(minimumIncompleteLength: 1, maximumLength: 65536) { d, _, last, error in
                    if let d = d { reply += d }
                    let whole = reply.count >= 4 && reply.count - 4 >= Int(reply.withUnsafeBytes { $0.u32(0) })
                    if whole || last || error != nil || reply.count > 1 << 20 { end(try? parse(reply)) } else { read() }
                }
            }
            c.stateUpdateHandler = { state in
                switch state {
                case .ready: c.send(content: Data("I".utf8), completion: .contentProcessed { _ in }); read()
                case .failed, .waiting: end(nil)
                default: break
                }
            }
            c.start(queue: queue)
            queue.asyncAfter(deadline: .now() + 6) { end(nil) }
        }
    }
}

/// The time trial leaderboards (beamng/classifiche/worker), as in the Windows launcher: the map writes every finished run into
/// settings/magliasina/tempi.json; runs are sent only after the player turned it on and chose a nickname.
enum Boards {
    /// Put into Info.plist by build_app.sh from beamng/classifiche/deployed.json.
    static let api = (Bundle.main.object(forInfoDictionaryKey: "MagliasinaBoards") as? String).flatMap { $0.hasPrefix("https://") ? $0 : nil }

    struct Route: Identifiable, Hashable {
        let route: String, dir: String, name: String, drivers: Int
        var id: String { route + "|" + dir }
        var title: String {
            let key = "race." + route.prefix(3), t = T[key]
            return (t == key ? name : t) + " · " + T["board." + dir]
        }
    }
    struct Row: Identifiable, Hashable { let id: Int, driver: String, time: Int, car: String, type: String, recoveries: Int }

    private static func call(_ path: String, _ body: [String: Any]? = nil) async throws -> [String: Any] {
        guard let api = api, let url = URL(string: api + path) else { throw Failure("no_server") }
        var r = URLRequest(url: url, timeoutInterval: 15)
        if let b = body {
            r.httpMethod = "POST"
            r.setValue("application/json", forHTTPHeaderField: "Content-Type")
            r.httpBody = try JSONSerialization.data(withJSONObject: b)
        }
        let (d, _) = try await GitHub.session.data(for: r)
        guard let o = try JSONSerialization.jsonObject(with: d) as? [String: Any] else { throw Failure("no JSON") }
        return o
    }

    private static func int(_ v: Any?) -> Int { (v as? NSNumber)?.intValue ?? 0 }

    static func routes() async throws -> [Route] {
        (try await call("/api/routes")["routes"] as? [[String: Any]] ?? []).map {
            Route(route: $0["route"] as? String ?? "", dir: $0["dir"] as? String ?? "fwd", name: $0["name"] as? String ?? "", drivers: int($0["drivers"]))
        }
    }

    static func board(_ r: Route, _ type: String) async throws -> [Row] {
        var c = URLComponents()
        c.path = "/api/board"
        c.queryItems = [.init(name: "limit", value: "100"), .init(name: "route", value: r.route), .init(name: "dir", value: r.dir)]
        if !type.isEmpty { c.queryItems?.append(.init(name: "class", value: type)) }
        return (try await call(c.string ?? "")["rows"] as? [[String: Any]] ?? []).enumerated().map { i, o in
            Row(id: o["rank"] == nil ? i + 1 : int(o["rank"]), driver: o["nickname"] as? String ?? "", time: int(o["time_ms"]),
                car: o["vehicle_name"] as? String ?? o["model"] as? String ?? "", type: o["class"] as? String ?? "", recoveries: int(o["recoveries"]))
        }
    }

    static func time(_ ms: Int) -> String {
        ms >= 60000 ? String(format: "%d:%02d.%03d", ms / 60000, ms / 1000 % 60, ms % 1000) : String(format: "%d.%03d", ms / 1000, ms % 1000)
    }

    /// The runs the game wrote on this Mac.
    static func local(_ user: URL?) -> [[String: Any]] {
        guard let f = user?.file("settings/magliasina/tempi.json"), let d = try? Data(contentsOf: f),
              let o = try? JSONSerialization.jsonObject(with: d) as? [String: Any] else { return [] }
        return (o["runs"] as? [[String: Any]] ?? []).filter { $0["id"] is String }
    }

    private static func player(_ s: Settings) -> [String: Any] {
        ["id": s.boardPlayerId ?? "", "key": s.boardKey ?? "", "nickname": s.boardNickname ?? ""]
    }

    static func error(_ code: String) -> String {
        let key = "board.err." + code, t = T[key]
        return t == key ? T.f("board.err.other", code) : t
    }

    /// Registers or renames the player. Returns the settings to keep.
    static func register(_ nick: String, _ old: Settings) async throws -> Settings {
        var s = old
        if s.boardPlayerId == nil { s.boardPlayerId = UUID().uuidString.lowercased() }
        if s.boardKey == nil { s.boardKey = (0..<24).map { _ in UInt8.random(in: 0...255) }.hex }
        s.boardNickname = nick
        let o: [String: Any]
        do { o = try await call("/api/player", ["player": player(s)]) } catch { throw UserError(T["board.err.network"]) }
        if let e = o["error"] as? String { throw UserError(error(e)) }
        s.boardNickname = (o["player"] as? [String: Any])?["nickname"] as? String ?? nick
        return s
    }

    /// Sends the runs not sent yet; returns their ids (kept or refused) and how many were kept.
    static func send(_ s: Settings, _ user: URL?) async throws -> (ids: [String], kept: Int, why: [String]) {
        guard s.boardSend, s.boardNickname != nil else { return ([], 0, []) }
        let sent = Set(s.boardSent)
        let todo = Array(local(user).filter { !sent.contains($0["id"] as? String ?? "") }.prefix(50))
        if todo.isEmpty { return ([], 0, []) }
        let o = try await call("/api/runs", ["player": player(s), "map": s.installed?.tag ?? "", "runs": todo])
        if let e = o["error"] as? String { throw UserError(error(e)) }
        var ids: [String] = [], kept = 0, reasons: [String] = []
        for r in o["results"] as? [[String: Any]] ?? [] {
            let ok = r["ok"] as? Bool ?? false, why = r["why"] as? [String] ?? []
            if !ok && why.contains("rate_limit") { continue }       // again next time
            if let id = r["id"] as? String { ids.append(id) }
            if ok { kept += 1 } else { for w in why where !reasons.contains(w) { reasons.append(w) } }
        }
        Log.write("leaderboard: \(kept) runs kept, \(ids.count - kept) refused")
        return (ids, kept, reasons)
    }
}
