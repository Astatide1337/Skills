// swift-tools-version: 5.9
import PackageDescription
let package = Package(
    name: "Editor", platforms: [.iOS(.v16), .macOS(.v13)],
    products: [.library(name: "Editor", targets: ["Editor"])],
    targets: [.target(name: "Editor"), .testTarget(name: "EditorTests", dependencies: ["Editor"])]
)
