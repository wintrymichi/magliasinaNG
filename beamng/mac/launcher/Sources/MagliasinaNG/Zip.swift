import CryptoKit
import CZlib
import Foundation

enum Zlib {
    static func deflate(_ d: Data) throws -> Data {
        // raw deflate as Python's zlib writes it: level 6, window 15, memory 8
        var s = z_stream()
        guard deflateInit2_(&s, 6, Z_DEFLATED, -15, 8, Z_DEFAULT_STRATEGY, ZLIB_VERSION, Int32(MemoryLayout<z_stream>.size)) == Z_OK else { throw Failure("zlib") }
        defer { deflateEnd(&s) }
        var out = Data(count: Int(deflateBound(&s, uLong(d.count))) + 64)
        let room = out.count
        let code = d.withUnsafeBytes { src in
            out.withUnsafeMutableBytes { dst -> Int32 in
                s.next_in = UnsafeMutablePointer(mutating: src.bindMemory(to: UInt8.self).baseAddress)
                s.avail_in = uInt(d.count)
                s.next_out = dst.bindMemory(to: UInt8.self).baseAddress
                s.avail_out = uInt(room)
                return CZlib.deflate(&s, Z_FINISH)
            }
        }
        guard code == Z_STREAM_END else { throw Failure("zlib: \(code)") }
        return out.prefix(Int(s.total_out))
    }

    /// Raw deflate data of a known length.
    static func inflate(_ d: Data, size: Int) throws -> Data {
        if size == 0 { return Data() }
        var s = z_stream()
        guard inflateInit2_(&s, -15, ZLIB_VERSION, Int32(MemoryLayout<z_stream>.size)) == Z_OK else { throw Failure("zlib") }
        defer { inflateEnd(&s) }
        var out = Data(count: size)
        _ = d.withUnsafeBytes { src in
            out.withUnsafeMutableBytes { dst -> Int32 in
                s.next_in = UnsafeMutablePointer(mutating: src.bindMemory(to: UInt8.self).baseAddress)
                s.avail_in = uInt(d.count)
                s.next_out = dst.bindMemory(to: UInt8.self).baseAddress
                s.avail_out = uInt(size)
                return CZlib.inflate(&s, Z_FINISH)
            }
        }
        guard Int(s.total_out) == size else { throw Failure("a short member") }
        return out
    }

    static func gunzip(_ d: Data) throws -> [UInt8] {
        var s = z_stream()
        guard inflateInit2_(&s, 15 + 16, ZLIB_VERSION, Int32(MemoryLayout<z_stream>.size)) == Z_OK else { throw Failure("zlib") }
        defer { inflateEnd(&s) }
        var out: [UInt8] = []
        var chunk = [UInt8](repeating: 0, count: 1 << 20)
        try d.withUnsafeBytes { src in
            s.next_in = UnsafeMutablePointer(mutating: src.bindMemory(to: UInt8.self).baseAddress)
            s.avail_in = uInt(d.count)
            var code = Z_OK
            while code != Z_STREAM_END {
                let n = chunk.withUnsafeMutableBufferPointer { b -> Int in
                    s.next_out = b.baseAddress
                    s.avail_out = uInt(b.count)
                    code = CZlib.inflate(&s, Z_NO_FLUSH)
                    return b.count - Int(s.avail_out)
                }
                guard code == Z_OK || code == Z_STREAM_END, n > 0 || code == Z_STREAM_END else { throw Failure("a damaged update file") }
                out.append(contentsOf: chunk[0..<n])
            }
        }
        return out
    }
}

extension UnsafeRawBufferPointer {
    func u16(_ at: Int) -> Int { Int(UInt16(littleEndian: loadUnaligned(fromByteOffset: at, as: UInt16.self))) }
    func u32(_ at: Int) -> UInt32 { UInt32(littleEndian: loadUnaligned(fromByteOffset: at, as: UInt32.self)) }
    func u64(_ at: Int) -> UInt64 { UInt64(littleEndian: loadUnaligned(fromByteOffset: at, as: UInt64.self)) }
}

/// A zip on the disk (under 4 GB, as all of ours are).
final class ZipFile: @unchecked Sendable {
    struct Member {
        let name: String
        let header: Int64, packed: Int64, full: Int64
        let method: Int
        let crc: UInt32
    }

    let url: URL
    let length: Int64
    private let fd: Int32
    private(set) var members: [Member] = []

    init(_ url: URL) throws {
        self.url = url
        fd = open(url.path, O_RDONLY)
        guard fd >= 0 else { throw Failure("\(url.lastPathComponent) cannot be opened") }
        length = lseek(fd, 0, SEEK_END)
        members = try directory()
    }

    deinit { close(fd) }

    func read(_ at: Int64, _ n: Int64) throws -> Data {
        guard at >= 0, n >= 0, at + n <= length else { throw Failure("\(url.lastPathComponent) is cut short") }
        var d = Data(count: Int(n))
        try d.withUnsafeMutableBytes { b in
            var have = 0
            while have < b.count {
                let k = pread(fd, b.baseAddress! + have, b.count - have, off_t(at) + off_t(have))
                guard k > 0 else { throw Failure("\(url.lastPathComponent) cannot be read") }
                have += k
            }
        }
        return d
    }

    private func directory() throws -> [Member] {
        let n = min(length, 66000)
        let end = try read(length - n, n)
        let (size, at): (Int64, Int64) = try end.withUnsafeBytes { t in
            var e = t.count - 22
            while e >= 0 && t.u32(e) != 0x0605_4b50 { e -= 1 }
            guard e >= 0 else { throw Failure("no zip directory") }
            guard t.u32(e + 16) != .max else { throw Failure("a zip of over 4 GB") }
            return (Int64(t.u32(e + 12)), Int64(t.u32(e + 16)))
        }
        let d = try read(at, size)
        return d.withUnsafeBytes { b in
            var list: [Member] = []
            var p = 0
            while p + 46 <= b.count, b.u32(p) == 0x0201_4b50 {
                let name = b.u16(p + 28)
                guard p + 46 + name <= b.count else { break }
                list.append(Member(name: String(decoding: b[(p + 46)..<(p + 46 + name)], as: UTF8.self), header: Int64(b.u32(p + 42)),
                                   packed: Int64(b.u32(p + 20)), full: Int64(b.u32(p + 24)), method: b.u16(p + 10), crc: b.u32(p + 16)))
                p += 46 + name + b.u16(p + 30) + b.u16(p + 32)
            }
            return list
        }
    }

    func packed(_ m: Member) throws -> Data {
        let h = try read(m.header, 30)
        let skip: Int64 = try h.withUnsafeBytes { b in
            guard b.u32(0) == 0x0403_4b50 else { throw Failure("no member at \(m.header)") }
            return Int64(30 + b.u16(26) + b.u16(28))
        }
        return try read(m.header + skip, m.packed)
    }

    func content(_ m: Member) throws -> Data {
        let raw = try packed(m)
        if m.method == 0 { return raw }
        guard m.method == 8 else { throw Failure("packed with method \(m.method)") }
        return try Zlib.inflate(raw, size: Int(m.full))
    }

    /// The content of a member by its name, or nil.
    func text(_ name: String) -> Data? {
        members.first { $0.name.caseInsensitiveCompare(name) == .orderedSame }.flatMap { try? content($0) }
    }
}

/// A part of the file being made.
struct Piece {
    let at: Int64, length: Int64, weight: Int64
    let make: @Sendable () async throws -> Data
}

/// Writes a file from its pieces, in order, several made at the same time. What is there from an earlier try is kept, so a
/// stopped download or update is always a valid first part of the file.
enum Assembler {
    static let window: Int64 = 256 << 20

    /// The whole asset by ranges.
    static func download(_ r: Ranges) -> [Piece] {
        let step: Int64 = 8 << 20
        return stride(from: Int64(0), to: r.asset.size, by: Int64.Stride(step)).map { p in
            let end = min(p + step, r.asset.size)
            return Piece(at: p, length: end - p, weight: end - p) { try await r.get(p, end) }
        }
    }

    /// True: the file is whole and its sha256 right (always when `sha256` is nil). False: wrong, and deleted.
    static func write(_ pieces: [Piece], size: Int64, sha256: String?, to file: URL, resumed: (Int64) -> Void, written: (Int64) -> Void) async throws -> Bool {
        if !file.exists { guard FileManager.default.createFile(atPath: file.path, contents: nil) else { throw UserError(T.f("mac.readonly", file.deletingLastPathComponent().path)) } }
        let f = try FileHandle(forUpdating: file)
        defer { try? f.close() }
        let have = Int64(try f.seekToEnd())
        var next = 0
        while next < pieces.count, pieces[next].at + pieces[next].length <= have { next += 1 }
        var at = next < pieces.count ? pieces[next].at : size
        try f.truncate(atOffset: UInt64(at))
        try f.seek(toOffset: 0)
        var sha = SHA256()
        while let d = try autoreleasepool(invoking: { try f.read(upToCount: 4 << 20) }), !d.isEmpty { sha.update(data: d); try Task.checkCancellation() }
        resumed(at)
        var running: [(piece: Piece, task: Task<Data, Error>)] = []
        var weight: Int64 = 0
        defer { running.forEach { $0.task.cancel() } }
        while next < pieces.count || !running.isEmpty {
            while next < pieces.count, running.count < 64, running.isEmpty || weight + pieces[next].weight <= window {
                let p = pieces[next]
                next += 1
                weight += p.weight
                running.append((p, Task.detached { try await p.make() }))
            }
            let first = running[0]
            let d = try await withTaskCancellationHandler { try await first.task.value } onCancel: { first.task.cancel() }
            try Task.checkCancellation()
            running.removeFirst()
            weight -= first.piece.weight
            guard Int64(d.count) == first.piece.length else { throw Failure("a part of the wrong length") }
            sha.update(data: d)
            try f.write(contentsOf: d)
            at += Int64(d.count)
            written(at)
        }
        let right = at == size && (sha256 == nil || sha.finalize().hex == sha256)
        if !right { file.remove() }
        return right
    }

    static func hash(_ file: URL, progress: ((Int64) -> Void)? = nil) async throws -> String {
        let f = try FileHandle(forReadingFrom: file)
        defer { try? f.close() }
        var sha = SHA256()
        var done: Int64 = 0
        while let d = try autoreleasepool(invoking: { try f.read(upToCount: 4 << 20) }), !d.isEmpty {
            try Task.checkCancellation()
            sha.update(data: d)
            done += Int64(d.count)
            progress?(done)
        }
        return sha.finalize().hex
    }
}

/// Builds the new zip of a release from the zips already on the disk, downloading only what changed: the Mac version of
/// beamng/launcher/Core/ZipPatch.cs. The format of the update file is described in beamng/release/zip_patch.py.
final class ZipPatch: @unchecked Sendable {
    private enum Kind { case copy, make, get }
    private struct Steps { var crc: UInt32 = 0, full: Int64 = 0, at = 0, length = 0 }
    private struct Old { let zip: ZipFile, member: ZipFile.Member }
    private struct Content: Hashable { let crc: UInt32, full: Int64 }
    private struct Exact: Hashable { let content: Content, packed: Int64, method: Int }
    private struct Member {
        var head = Data()
        var data: Int64 = 0                 // place of the packed data in the new zip
        var deflated = false, again = false
        var crc: UInt32 = 0
        var packed: Int64 = 0, full: Int64 = 0
        var check = Data()
        var steps: [Steps] = []
        var kind = Kind.get
        var from: Old?
        var with: Steps?                    // nil: the old content as it is
    }

    private let payload: [UInt8]
    private var members: [Member] = []
    private let tail: Data
    let size: Int64
    let sha256: String
    /// Bytes of the update file itself.
    let fileSize: Int64
    /// Bytes of the new zip that no old zip gives, after plan.
    private(set) var toDownload: Int64
    private let lock = NSLock()
    private var again = 0
    /// Members downloaded although the plan had them on the disk.
    var rescued: Int { lock.withLock { again } }

    init(_ file: Data) throws {
        fileSize = Int64(file.count)
        let file = Data(file)
        guard file.count > 12, file.prefix(8) == Data("MNGPATCH".utf8) else { throw Failure("not an update file") }
        guard file.withUnsafeBytes({ $0.u32(8) }) == 1 else { throw Failure("an update file of a newer kind") }
        let bytes = try Zlib.gunzip(Data(file.dropFirst(12)))
        payload = bytes
        var list: [Member] = []
        var place: Int64 = 0
        (size, sha256, tail) = try bytes.withUnsafeBytes { b in
            var at = 0
            func need(_ n: Int) throws { guard n >= 0, at + n <= b.count else { throw Failure("a damaged update file") } }
            func u8() throws -> Int { try need(1); at += 1; return Int(b[at - 1]) }
            func u16() throws -> Int { try need(2); at += 2; return b.u16(at - 2) }
            func u32() throws -> UInt32 { try need(4); at += 4; return b.u32(at - 4) }
            func take(_ n: Int) throws -> Data { try need(n); at += n; return Data(b[(at - n)..<at]) }
            try need(8)
            let size = Int64(b.u64(0))
            at = 8
            let sha = try take(32).hex
            for _ in 0..<(try u32()) {
                var m = Member()
                m.head = try take(try u16())
                m.deflated = try u8() == 8
                m.again = try u8() != 0
                m.crc = try u32()
                m.packed = Int64(try u32())
                m.full = Int64(try u32())
                m.check = try take(8)
                for _ in 0..<(try u8()) {
                    var s = Steps(crc: try u32(), full: Int64(try u32()), length: Int(try u32()))
                    s.at = at
                    try need(s.length)
                    at += s.length
                    m.steps.append(s)
                }
                m.data = place + Int64(m.head.count)
                place = m.data + m.packed
                list.append(m)
            }
            return (size, sha, try take(Int(try u32())))
        }
        guard place + Int64(tail.count) == size else { throw Failure("a damaged update file") }
        members = list
        toDownload = size
    }

    /// Looks which old zips give what.
    func plan(_ zips: [URL]) {
        var exact: [Exact: Old] = [:], content: [Content: Old] = [:]
        for url in zips {
            do {
                let z = try ZipFile(url)
                for m in z.members {
                    let c = Content(crc: m.crc, full: m.full), x = Exact(content: c, packed: m.packed, method: m.method)
                    if content[c] == nil { content[c] = Old(zip: z, member: m) }
                    if exact[x] == nil { exact[x] = Old(zip: z, member: m) }
                }
            } catch { Log.write("update: \(url.lastPathComponent) not used: \(error.localizedDescription)") }
        }
        for i in members.indices {
            let m = members[i]
            let c = Content(crc: m.crc, full: m.full)
            members[i].kind = .get
            members[i].from = nil
            members[i].with = nil
            if m.packed == 0 { members[i].kind = .copy }
            else if let o = exact[Exact(content: c, packed: m.packed, method: m.deflated ? 8 : 0)] { members[i].kind = .copy; members[i].from = o }
            else if m.again || !m.deflated {
                if let o = content[c] { members[i].kind = .make; members[i].from = o }
                else {
                    for s in m.steps {
                        guard let o = content[Content(crc: s.crc, full: s.full)] else { continue }
                        members[i].kind = .make
                        members[i].from = o
                        members[i].with = s
                        break
                    }
                }
            }
        }
        // small holes between downloads: one request instead of two
        var last = -1
        for i in members.indices where members[i].kind == .get {
            if last >= 0, i > last + 1, members[i].data - (members[last].data + members[last].packed) <= 64 << 10 {
                for k in (last + 1)..<i { members[k].kind = .get }
            }
            last = i
        }
        toDownload = members.reduce(0) { $0 + ($1.kind == .get ? $1.packed : 0) }
    }

    /// The new content from the old one and its steps (beamng/release/zip_delta.c).
    private func apply(_ old: Data, _ s: Steps, _ full: Int64) throws -> Data {
        var out = Data(capacity: Int(full))
        var at = s.at, side = 0
        let end = s.at + s.length, full = Int(full), old = [UInt8](old)
        func num() throws -> Int {
            var v = 0, shift = 0
            while true {
                guard at < end, shift <= 56 else { throw Failure("steps cut short") }
                let x = Int(payload[at])
                at += 1
                v |= (x & 127) << shift
                if x < 128 { return v }
                shift += 7
            }
        }
        while out.count < full {
            var n = try num()
            guard n <= end - at, n <= full - out.count else { throw Failure("steps too long") }
            out.append(contentsOf: payload[at..<(at + n)])
            at += n
            side += n
            if out.count >= full { break }
            n = try num()
            let d = try num()
            side += d & 1 != 0 ? -((d + 1) >> 1) : d >> 1
            guard side >= 0, n <= old.count - side, n <= full - out.count else { throw Failure("a step outside the old file") }
            out.append(contentsOf: old[side..<(side + n)])
            side += n
        }
        return out
    }

    private static func checks(_ m: Member, _ d: Data) -> Bool {
        Int64(d.count) == m.packed && Data(SHA256.hash(data: d).prefix(8)) == m.check
    }

    private func local(_ m: Member, _ r: Ranges) async throws -> Data {
        var data: Data?
        if m.packed == 0 { data = Data() }
        else if let o = m.from {
            do {
                try autoreleasepool {
                    if m.kind == .copy {
                        let same = try o.zip.packed(o.member)
                        // the same content and even the same length, but packed by another program
                        data = !m.deflated || Self.checks(m, same) ? same : try Zlib.deflate(o.zip.content(o.member))
                    } else {
                        var c = try o.zip.content(o.member)
                        if let s = m.with { c = try apply(c, s, m.full) }
                        data = m.deflated ? try Zlib.deflate(c) : c
                    }
                }
                if let d = data, !Self.checks(m, d) { data = nil }
            } catch {
                Log.write("update: a file of the old zip could not be used: \(error.localizedDescription)")
                data = nil
            }
        }
        if data == nil {
            lock.withLock { again += 1 }
            var d = Data()
            while Int64(d.count) < m.packed {
                let p = m.data + Int64(d.count)
                d += try await r.get(p, min(p + 4 << 20, m.data + m.packed))
            }
            data = d
        }
        return m.head + data!
    }

    func pieces(_ r: Ranges) -> [Piece] {
        let step: Int64 = 4 << 20
        var list: [Piece] = []
        func known(_ at: Int64, _ d: Data) { list.append(Piece(at: at, length: Int64(d.count), weight: 0) { d }) }
        var i = 0
        while i < members.count {
            let m = members[i]
            if m.kind != .get {
                list.append(Piece(at: m.data - Int64(m.head.count), length: Int64(m.head.count) + m.packed,
                                  weight: m.packed + (m.kind == .make ? 2 * m.full : 0)) { try await self.local(m, r) })
                i += 1
                continue
            }
            known(m.data - Int64(m.head.count), m.head)
            var k = i
            while k + 1 < members.count, members[k + 1].kind == .get { k += 1 }
            let end = members[k].data + members[k].packed
            var p = m.data
            while p < end {
                let from = p, to = min(p + step, end)
                list.append(Piece(at: from, length: to - from, weight: to - from) { try await r.get(from, to) })
                p = to
            }
            i = k + 1
        }
        known(size - Int64(tail.count), tail)
        return list
    }
}

/// Finds a zip's update file on the release and keeps it in the launcher's folder. Everything here may fail without harm: the zip
/// is then downloaded whole.
enum Updates {
    static let suffix = ".mngpatch"

    /// The one made from the version on the disk (its zips' sizes are in the name) first, else the smallest.
    private static func candidates(_ r: Release, _ zip: Asset, _ olds: [URL]) -> [Asset] {
        let sizes = Set(olds.compactMap(\.fileSize))
        func there(_ a: Asset) -> Int64 {
            a.name.dropFirst(zip.name.count + 1).dropLast(suffix.count).split(separator: "-").compactMap { Int64($0) }.filter(sizes.contains).reduce(0, +)
        }
        return Array(r.assets.filter { $0.name.hasPrefix(zip.name + ".") && $0.name.hasSuffix(suffix) && $0.sha256 != nil && $0.size <= zip.size / 2 }
            .sorted { (there($1), $0.size) < (there($0), $1.size) }.prefix(3))
    }

    /// The update file ready to use, or nil when there is none.
    static func open(_ r: Release, _ zip: Asset, _ olds: [URL]) async throws -> ZipPatch? {
        guard zip.sha256 != nil, !olds.isEmpty else { return nil }
        for a in candidates(r, zip, olds) {
            let folder = Folder.own.folder("updates"), file = folder.file(a.sha256! + suffix)
            var bytes: Data
            if let d = try? Data(contentsOf: file), SHA256.hash(data: d).hex == a.sha256 { bytes = d } else {
                bytes = try await Ranges(a).all()
                try Folder.make(folder)
                folder.contents.forEach { $0.remove() }
                try bytes.write(to: file, options: .atomic)
            }
            let p = try ZipPatch(bytes)
            guard p.sha256 == zip.sha256, p.size == zip.size else { Log.write("update: \(a.name) is for another \(zip.name)"); continue }
            p.plan(olds)
            return p
        }
        return nil
    }
}
