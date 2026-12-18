import AppKit

// Typeset the existing PrivacyFidelity wordmark at native icon resolutions.
let dir = URL(fileURLWithPath: CommandLine.arguments[1])
for points in [16, 32, 128, 256, 512] {
    for factor in [1, 2] {
        let pixels = points * factor
        let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: pixels, pixelsHigh: pixels, bitsPerSample: 8,
                                   samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB,
                                   bytesPerRow: 0, bitsPerPixel: 0)!
        NSGraphicsContext.saveGraphicsState()
        let ctx = NSGraphicsContext(bitmapImageRep: rep)!
        NSGraphicsContext.current = ctx
        ctx.cgContext.scaleBy(x: CGFloat(pixels)/1024, y: CGFloat(pixels)/1024)
        let tile = NSBezierPath(roundedRect: NSRect(x: 96, y: 96, width: 832, height: 832), xRadius: 190, yRadius: 190)
        let top = NSColor(srgbRed: 0.10, green: 0.25, blue: 0.26, alpha: 1)
        let bottom = NSColor(srgbRed: 0.022, green: 0.075, blue: 0.095, alpha: 1)
        NSGradient(starting: top, ending: bottom)!.draw(in: tile, angle: -90)
        let mint = NSColor(srgbRed: 0.49, green: 0.9, blue: 0.79, alpha: 1)
        tile.lineWidth = 8
        mint.withAlphaComponent(0.36).setStroke()
        tile.stroke()
        let text = NSAttributedString(string: "pf", attributes: [
            .font: NSFont.systemFont(ofSize: 511, weight: .black),
            .kern: -22.0,
            .foregroundColor: NSColor(srgbRed: 0.92, green: 0.98, blue: 0.96, alpha: 1)
        ])
        let box = text.boundingRect(with: NSSize(width: 900, height: 900), options: [.usesDeviceMetrics])
        text.draw(at: NSPoint(x: 466 - box.midX, y: 440 - box.midY))
        mint.setFill()
        NSBezierPath(ovalIn: NSRect(x: 723, y: 451, width: 96, height: 96)).fill()
        NSGraphicsContext.restoreGraphicsState()
        let name = "icon_\(points)x\(points)" + (factor == 2 ? "@2x" : "") + ".png"
        try rep.representation(using: .png, properties: [:])!.write(to: dir.appendingPathComponent(name))
    }
}
