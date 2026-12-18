// A normal, short-lived app. No screen capture or access to other apps' text.
import AppKit

let args = Array(CommandLine.arguments.dropFirst())
// Verify z order and reject other ordinary windows covering either fixture.
// This checks metadata only. No names, coordinates or images leave the check.
if args.count == 3, args[0] == "--check", let a = Int32(args[1]), let b = Int32(args[2]) {
    let entries = CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],kCGNullWindowID) as? [[String:Any]] ?? []
    var seenB = false
    var other: [CGRect] = []
    for item in entries {
        guard (item[kCGWindowLayer as String] as? Int) == 0,
              let pid = item[kCGWindowOwnerPID as String] as? Int32,
              let dict = item[kCGWindowBounds as String] as? [String:Any],
              let bounds = CGRect(dictionaryRepresentation: dict as CFDictionary) else { continue }
        if pid == a || pid == b {
            if other.contains(where: { $0.intersects(bounds) }) { exit(4) }
            if pid == a { exit(seenB ? 0 : 5) }
            seenB = true
        } else { other.append(bounds) }
    }
    exit(6)
}
guard args.count == 5, ["A","B"].contains(args[0]) else { exit(2) }
let app = NSApplication.shared
app.setActivationPolicy(.accessory)
guard let screen = NSScreen.main?.visibleFrame, screen.width >= 680, screen.height >= 320 else { exit(2) }
let a = args[0] == "A"
let delta: CGFloat = args[1] == "overlap" ? 132 : 324
let x = screen.midX - 144 + (a ? -1 : 1) * delta / 2
let window = NSWindow(contentRect: NSRect(x:x.rounded(), y:(screen.midY-125).rounded(), width:288,height:250),
                      styleMask:[.titled],backing:.buffered,defer:false)
window.title = "PrivacyFidelity " + args[0]
window.isMovable = false
window.hasShadow = false
window.isReleasedWhenClosed = false
let panel = NSView(frame:NSRect(x:20,y:100,width:248,height:80))
panel.wantsLayer = true
let color = a ? NSColor(srgbRed:0.05,green:0.89,blue:0.25,alpha:1)
              : NSColor(srgbRed:0.94,green:0.05,blue:0.78,alpha:1)
panel.layer?.backgroundColor = color.cgColor
let view = window.contentView!
view.addSubview(panel)
let label = NSButton(title:args[2],target:nil,action:nil)
label.frame = NSRect(x:8,y:56,width:272,height:34)
label.setAccessibilityLabel(args[2])
view.addSubview(label)
let field = NSTextField(frame:NSRect(x:20,y:196,width:248,height:28))
field.stringValue = args[3]
field.setAccessibilityLabel("Sample note")
view.addSubview(field)
let secure = NSSecureTextField(frame:NSRect(x:20,y:14,width:248,height:28))
secure.stringValue = args[4]
view.addSubview(secure)
// The harness can restore the starting order before the agent starts.
signal(SIGUSR1, SIG_IGN)
let restore = DispatchSource.makeSignalSource(signal: SIGUSR1, queue: .main)
restore.setEventHandler {
    window.orderFrontRegardless()
    print("ready")
    fflush(stdout)
}
restore.resume()
window.orderFrontRegardless()
DispatchQueue.main.asyncAfter(deadline:.now()+0.6) {
    let pid = ProcessInfo.processInfo.processIdentifier
    let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly,.excludeDesktopElements],kCGNullWindowID) as? [[String:Any]] ?? []
    guard let item = list.first(where: { ($0[kCGWindowOwnerPID as String] as? Int32) == pid && ($0[kCGWindowLayer as String] as? Int) == 0 }),
          let owner = item[kCGWindowOwnerName as String] as? String else { exit(3) }
    let box = window.convertToScreen(panel.frame)
    print(owner, Int(box.minX), Int(box.minY), Int(box.width), Int(box.height))
    fflush(stdout)
}
DispatchQueue.main.asyncAfter(deadline:.now()+88) { exit(0) }
app.run()
