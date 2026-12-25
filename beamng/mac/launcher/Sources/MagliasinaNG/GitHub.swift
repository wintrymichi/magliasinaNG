import CryptoKit
import Foundation

struct Asset: Equatable {
    var name: String
    var size: Int64
    var sha256: String?          // lower-case hex from GitHub's digest
    var url: String              // public download link
    var apiUrl: String           // API link (drafts, with a token)
    var updated: Date
}

struct Release: Equatable {
    var tag: String
    var name: String
    var body: String
    var draft: Bool
    var prerelease: Bool
    var published: Date
    var assets: [Asset]

    /// magliaso_pura*.zip, without the reports: a version can be one zip or more.
    var mapZips: [Asset] {
        assets.filter { let n = $0.name.lowercased(); return n.hasPrefix("magliaso_pura") && n.hasSuffix(".zip") && !n.contains("report") }
            .sorted { ($0.name.count, $0.name) < ($1.name.count, $1.name) }
    }

    var mapSize: Int64 { mapZips.reduce(0) { $0 + $1.size } }

    /// The nightly keeps its release and gets new zips: the date is the newest zip's.
    var date: Date { max(published, mapZips.map(\.updated).max() ?? published) }

    /// "v3.1.2" or "Nightly v3.2": the title without "BeamNG.drive map Malcantone" around it.
    var shortName: String {
        var n = name.isEmpty ? tag : name
        if let p = n.firstIndex(of: "("), p > n.startIndex { n = String(n[..<p]) }
        n = n.replacingOccurrences(of: "BeamNG.drive map Malcantone", with: "").replacingOccurrences(of: "BeamNG.drive map", with: "")
            .trimmingCharacters(in: CharacterSet(charactersIn: " -:"))
        return n.isEmpty ? tag : n
    }
}

/// Releases through GitHub's REST API, without an account. GH_TOKEN is used when set (the build's tests).
enum GitHub {
    static let repo = "wintrymichi/magliasinaNG"
    static let session: URLSession = {
        let c = URLSessionConfiguration.ephemeral
        c.timeoutIntervalForRequest = 60
        c.httpMaximumConnectionsPerHost = 8
        c.requestCachePolicy = .reloadIgnoringLocalCacheData
        c.httpAdditionalHeaders = ["User-Agent": "MagliasinaNG-Launcher-Mac/" + Version.current]
        return URLSession(configuration: c)
    }()

    /// The token stays with GitHub: the storage a download is sent on to must not get it.
    final class DropToken: NSObject, URLSessionTaskDelegate {
        func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                        newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
            var r = request
            if r.url?.host != "api.github.com" { r.setValue(nil, forHTTPHeaderField: "Authorization") }
            completionHandler(r)
        }
    }

    static func request(_ url: String, accept: String) throws -> URLRequest {
        guard let u = URL(string: url), u.scheme == "https" else { throw Failure("bad address: \(url)") }
        var r = URLRequest(url: u)
        r.setValue(accept, forHTTPHeaderField: "Accept")
        if let t = Env["GH_TOKEN"], u.host == "api.github.com" { r.setValue("Bearer " + t, forHTTPHeaderField: "Authorization") }
        return r
    }

    private static func json(_ path: String, _ repo: String = repo) async throws -> Any? {
        let (d, resp) = try await session.data(for: request("https://api.github.com/repos/\(repo)/" + path, accept: "application/vnd.github+json"),
                                               delegate: DropToken())
        let code = (resp as? HTTPURLResponse)?.statusCode ?? 0
        if code == 404 { return nil }
        if code == 403 || code == 429 { throw UserError(T["github.limit"]) }
        guard code == 200 else { throw Failure("GitHub: \(code)") }
        return try JSONSerialization.jsonObject(with: d)
    }

    private static func time(_ v: Any?) -> Date { (v as? String).flatMap { ISO8601DateFormatter().date(from: $0) } ?? .distantPast }

    private static func release(_ o: Any?) -> Release? {
        guard let d = o as? [String: Any], let tag = d["tag_name"] as? String else { return nil }
        let assets = (d["assets"] as? [[String: Any]] ?? []).map { a -> Asset in
            let digest = a["digest"] as? String ?? ""
            return Asset(name: a["name"] as? String ?? "", size: (a["size"] as? NSNumber)?.int64Value ?? 0,
                         sha256: digest.hasPrefix("sha256:") ? String(digest.dropFirst(7)).lowercased() : nil,
                         url: a["browser_download_url"] as? String ?? "", apiUrl: a["url"] as? String ?? "", updated: time(a["updated_at"]))
        }
        return Release(tag: tag, name: d["name"] as? String ?? "", body: d["body"] as? String ?? "", draft: d["draft"] as? Bool ?? false,
                       prerelease: d["prerelease"] as? Bool ?? false, published: time(d["published_at"] ?? d["created_at"]), assets: assets)
    }

    static func releases() async throws -> [Release] {
        var list = (try await json("releases?per_page=100") as? [Any] ?? []).compactMap(release)
        if !list.contains(where: { $0.tag == "nightly" }), let n = release(try await json("releases/tags/nightly")) { list.append(n) }
        return list
    }

    /// The download is not there any more (404); any other trouble does not count.
    static func gone(_ url: String) async -> Bool {
        guard var r = try? request(url, accept: "*/*") else { return false }
        r.httpMethod = "HEAD"
        return ((try? await session.data(for: r))?.1 as? HTTPURLResponse)?.statusCode == 404
    }

    /// The newest release of another repository.
    static func latest(_ repo: String) async throws -> Release? { release(try await json("releases/latest", repo)) }
    static func byTag(_ tag: String, of repo: String) async throws -> Release? { release(try await json("releases/tags/" + tag, repo)) }

    static func byTag(_ tag: String) async throws -> Release? {
        if let r = release(try await json("releases/tags/" + tag)) { return r }
        // a draft is not found by its tag, only in the list and with a token (the build's tests)
        return Env["GH_TOKEN"] == nil ? nil : try await releases().first { $0.tag == tag }
    }

    /// Stable: the newest published release with a map zip that is not a pre-release. Nightly: the pre-release "nightly".
    static func pick(_ all: [Release], _ channel: String) -> Release? {
        if channel == "nightly" { return all.first { !$0.draft && $0.tag == "nightly" && !$0.mapZips.isEmpty } }
        return all.filter { !$0.draft && !$0.prerelease && !$0.mapZips.isEmpty }.max { $0.published < $1.published }
    }
}

/// At most n at a time.
actor Slots {
    private var free: Int
    private var waiting: [CheckedContinuation<Void, Never>] = []
    init(_ n: Int) { free = n }
    func take() async {
        if free > 0 { free -= 1; return }
        await withCheckedContinuation { waiting.append($0) }
    }
    func give() { if waiting.isEmpty { free += 1 } else { waiting.removeFirst().resume() } }
}

/// Pieces of an asset by HTTP ranges: at most six requests at a time, straight to the storage GitHub points to (its link is asked
/// for again when it runs out).
final class Ranges: @unchecked Sendable {
    let asset: Asset
    private let slots = Slots(6)
    private let lock = NSLock()
    private var link: String?
    private var count: Int64 = 0
    /// Bytes downloaded so far.
    var bytes: Int64 { lock.withLock { count } }

    init(_ asset: Asset) { self.asset = asset }

    func get(_ start: Int64, _ end: Int64) async throws -> Data {
        await slots.take()
        do {
            let d = try await fetch(start, end)
            await slots.give()
            return d
        } catch {
            await slots.give()
            throw error
        }
    }

    private func fetch(_ start: Int64, _ end: Int64) async throws -> Data {
        var attempt = 0
        while true {
            try Task.checkCancellation()
            let used = lock.withLock { link }
            do {
                let first = Env["GH_TOKEN"] != nil && !asset.apiUrl.isEmpty ? asset.apiUrl : asset.url
                var r = try GitHub.request(used ?? first, accept: "application/octet-stream")
                r.setValue("bytes=\(start)-\(end - 1)", forHTTPHeaderField: "Range")
                let (d, resp) = try await GitHub.session.data(for: r, delegate: GitHub.DropToken())
                let code = (resp as? HTTPURLResponse)?.statusCode ?? 0
                guard code == 206 || (code == 200 && start == 0 && end == asset.size) else { throw Failure("answer \(code)") }
                guard Int64(d.count) == end - start else { throw Failure("the connection closed early") }
                lock.withLock { link = resp.url?.absoluteString; count += Int64(d.count) }
                return d
            } catch {
                if Task.isCancelled { throw CancellationError() }
                if used != nil { lock.withLock { link = nil } }
                attempt += 1
                Log.write("\(asset.name) at \(start): \(error.localizedDescription), try \(attempt + 1)")
                if attempt > 5 { throw error }
                try await Task.sleep(nanoseconds: UInt64(attempt * 3 - 2) * 1_000_000_000)
            }
        }
    }

    /// A small asset whole, checked.
    func all() async throws -> Data {
        var d = Data()
        let step: Int64 = 4 << 20
        while Int64(d.count) < asset.size { d += try await get(Int64(d.count), min(asset.size, Int64(d.count) + step)) }
        if let want = asset.sha256, SHA256.hash(data: d).hex != want { throw Failure("\(asset.name) is damaged") }
        return d
    }
}

extension Sequence where Element == UInt8 {
    var hex: String { map { String(format: "%02x", $0) }.joined() }
}
