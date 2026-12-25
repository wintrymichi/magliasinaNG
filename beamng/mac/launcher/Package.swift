// swift-tools-version:5.9
// The MagliasinaNG launcher for macOS (SwiftUI, Intel and Apple Silicon). Build it with ./build_app.sh, which also fetches
// zlib into Sources/CZlib (Apple's own zlib may pack the same bytes differently, and an update must come out byte for byte).
import PackageDescription

let package = Package(
    name: "MagliasinaNG",
    platforms: [.macOS(.v12)],
    targets: [
        .target(name: "CZlib"),
        .executableTarget(name: "MagliasinaNG", dependencies: ["CZlib"]),
    ]
)
