import AppKit

let canvas = NSSize(width: 1024, height: 1024)
let image = NSImage(size: canvas, flipped: false) { _ in
    let tile = NSBezierPath(roundedRect: NSRect(x: 91, y: 91, width: 842, height: 842), xRadius: 185, yRadius: 185)
    let light = NSColor(srgbRed: 0.19, green: 0.35, blue: 0.28, alpha: 1)
    let dark = NSColor(srgbRed: 0.09, green: 0.18, blue: 0.15, alpha: 1)
    NSGradient(starting: light, ending: dark)?.draw(in: tile, angle: -48)

    let inset = NSBezierPath(roundedRect: NSRect(x: 114, y: 114, width: 796, height: 796), xRadius: 166, yRadius: 166)
    NSColor.white.withAlphaComponent(0.16).setStroke()
    inset.lineWidth = 4
    inset.stroke()

    let book = NSBezierPath()
    book.move(to: NSPoint(x: 512, y: 641))
    book.curve(to: NSPoint(x: 318, y: 656), controlPoint1: NSPoint(x: 452, y: 683), controlPoint2: NSPoint(x: 384, y: 682))
    book.line(to: NSPoint(x: 318, y: 393))
    book.curve(to: NSPoint(x: 512, y: 364), controlPoint1: NSPoint(x: 399, y: 422), controlPoint2: NSPoint(x: 462, y: 402))
    book.curve(to: NSPoint(x: 706, y: 393), controlPoint1: NSPoint(x: 562, y: 402), controlPoint2: NSPoint(x: 625, y: 422))
    book.line(to: NSPoint(x: 706, y: 656))
    book.curve(to: NSPoint(x: 512, y: 641), controlPoint1: NSPoint(x: 640, y: 682), controlPoint2: NSPoint(x: 572, y: 683))
    book.close()
    book.move(to: NSPoint(x: 512, y: 364))
    book.line(to: NSPoint(x: 512, y: 641))
    book.lineWidth = 26
    book.lineJoinStyle = .round
    NSColor(srgbRed: 0.99, green: 0.97, blue: 0.89, alpha: 1).setStroke()
    book.stroke()

    let gold = NSColor(srgbRed: 0.88, green: 0.77, blue: 0.52, alpha: 1)
    gold.setFill()
    for marker in [NSRect(x: 557, y: 556, width: 103, height: 15), NSRect(x: 557, y: 513, width: 70, height: 15)] {
        NSBezierPath(roundedRect: marker, xRadius: 7, yRadius: 7).fill()
    }
    return true
}

guard CommandLine.arguments.count == 2,
      let data = image.tiffRepresentation,
      let bitmap = NSBitmapImageRep(data: data),
      let png = bitmap.representation(using: .png, properties: [:]) else {
    fputs("Unable to render the app icon.\n", stderr)
    exit(1)
}
try png.write(to: URL(fileURLWithPath: CommandLine.arguments[1]))
