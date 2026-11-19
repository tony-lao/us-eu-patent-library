import Foundation

struct Reference: Decodable, Identifiable {
    let id: String
    let title: String
    let locator: String
    let region: String
    let kind: String
    let url: URL
    let excerpt: String
    let reading: String
}
