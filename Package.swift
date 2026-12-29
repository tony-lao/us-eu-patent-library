// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "PatentPractice",
    platforms: [.macOS(.v14)],
    products: [
        .executable(name: "PatentPractice", targets: ["PatentPractice"])
    ],
    targets: [
        .executableTarget(
            name: "PatentPractice",
            path: "Sources/PatentPractice",
            exclude: ["Resources"]
        )
    ]
)
