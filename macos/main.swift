import AppKit
import WebKit

final class Workspace: NSObject, NSApplicationDelegate, NSWindowDelegate, WKNavigationDelegate, WKUIDelegate, WKDownloadDelegate {
    let engine = Process()
    let output = Pipe()
    var mainWindow: NSWindow!
    var windows: [NSWindow] = []
    var pending: [ObjectIdentifier: (URL, URL)] = [:]
    var startURL: URL?
    var loadingLabel: NSTextField!
    var running = false
    var terminating = false
    let testing = CommandLine.arguments.dropFirst().elementsEqual(["--smoke-test"])
    var smoke = SmokeTest()
    var active: WKWebView? { NSApp.keyWindow?.contentView as? WKWebView }

    func applicationDidFinishLaunching(_ note: Notification) {
        installMenu()
        let config = WKWebViewConfiguration()
        config.websiteDataStore = .nonPersistent()
        mainWindow = newWindow(config)
        mainWindow.title = "PrivacyFidelity"
        let view = mainWindow.contentView!
        loadingLabel = NSTextField(labelWithString: "Opening your local workspace…")
        loadingLabel.font = .systemFont(ofSize: 17, weight: .medium)
        loadingLabel.textColor = .secondaryLabelColor
        loadingLabel.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(loadingLabel)
        NSLayoutConstraint.activate([
            loadingLabel.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            loadingLabel.centerYAnchor.constraint(equalTo: view.centerYAnchor)
        ])
        NSApp.activate(ignoringOtherApps: true)
        boot()
    }

    func newWindow(_ config: WKWebViewConfiguration) -> NSWindow {
        let bounds = NSScreen.main?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1280, height: 800)
        let frame = NSRect(x: 0, y: 0, width: min(1220, bounds.width - 60), height: min(872, bounds.height - 80))
        let window = NSWindow(contentRect: frame, styleMask: [.titled, .closable, .miniaturizable, .resizable],
                              backing: .buffered, defer: false)
        window.title = "PrivacyFidelity"
        window.isReleasedWhenClosed = false
        window.delegate = self
        window.minSize = NSSize(width: 540, height: 460)
        let web = WKWebView(frame: frame, configuration: config)
        web.navigationDelegate = self
        web.uiDelegate = self
        web.allowsBackForwardNavigationGestures = true
        web.underPageBackgroundColor = NSColor(srgbRed: 0.04, green: 0.09, blue: 0.105, alpha: 1)
        window.contentView = web
        window.center()
        if let parent = windows.last {
            window.setFrameTopLeftPoint(NSPoint(x: parent.frame.minX + 20, y: parent.frame.maxY - 25))
        }
        windows.append(window)
        window.makeKeyAndOrderFront(nil)
        return window
    }

    func boot() {
        guard let resources = Bundle.main.resourceURL else { return fail("Missing app resources.") }
        engine.executableURL = resources.appendingPathComponent("Runtime/PFEngine")
        engine.arguments = ["--workspace"]
        engine.currentDirectoryURL = resources
        let keep = ["HOME", "TMPDIR", "LANG", "USER", "LOGNAME", "LC_ALL", "__CF_USER_TEXT_ENCODING"]
        var env = ProcessInfo.processInfo.environment.filter { keep.contains($0.key) }
        env["PATH"] = "/usr/bin:/bin:/usr/sbin:/sbin"
        engine.environment = env
        engine.standardOutput = output
        engine.standardInput = FileHandle.nullDevice
        if !testing { engine.standardError = FileHandle.nullDevice }
        engine.terminationHandler = { [weak self] _ in
            DispatchQueue.main.async {
                if let self, !self.terminating { self.fail("The local service stopped. Reopen the app to try again.") }
            }
        }
        do { try engine.run() }
        catch { return fail("The local service couldn’t start. Check that the whole app was extracted.") }
        DispatchQueue.global().async { [weak self] in
            guard let self else { return }
            let data = self.output.fileHandleForReading.availableData
            let line = String(decoding: data, as: UTF8.self).split(separator: "\n").first ?? ""
            guard line.hasPrefix("Open "), let url = URL(string: String(line.dropFirst(5))),
                  url.scheme == "http", url.host == "127.0.0.1", let port = url.port,
                  (1024...65535).contains(port), url.user == nil, url.password == nil,
                  url.path == "/", url.query == "mode=lab" else {
                DispatchQueue.main.async { self.fail("The local service didn’t return its address.") }
                return
            }
            DispatchQueue.main.async {
                self.startURL = url
                self.connect(url)
            }
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 45) { [weak self] in
            if let self, !self.running { self.fail("The workspace didn’t finish opening. Quit and try again.") }
        }
    }

    func connect(_ url: URL) {
        guard !terminating else { return }
        var request = URLRequest(url: url)
        request.timeoutInterval = 2
        URLSession.shared.dataTask(with: request) { _, response, _ in
            DispatchQueue.main.async {
                guard !self.terminating else { return }
                if (response as? HTTPURLResponse)?.statusCode == 200 {
                    (self.mainWindow.contentView as? WKWebView)?.load(URLRequest(url: url))
                } else {
                    DispatchQueue.main.asyncAfter(deadline: .now() + 0.15) { self.connect(url) }
                }
            }
        }.resume()
    }

    func webView(_ web: WKWebView, didFinish navigation: WKNavigation!) {
        web.window?.title = web.title ?? "PrivacyFidelity"
        if web.window === mainWindow && !running {
            running = true
            loadingLabel.removeFromSuperview()
            if testing { smoke.start(self, web) }
        }
    }

    func webViewWebContentProcessDidTerminate(_ web: WKWebView) { web.reload() }

    func fail(_ text: String) {
        guard !terminating else { return }
        terminating = true
        if testing { fputs("FAIL \(text)\n", stderr) }
        else {
            let alert = NSAlert()
            alert.messageText = "PrivacyFidelity couldn’t continue"
            alert.informativeText = text
            alert.runModal()
        }
        NSApp.terminate(nil)
    }

    func windowWillClose(_ note: Notification) {
        guard let window = note.object as? NSWindow else { return }
        windows.removeAll { $0 === window }
        if windows.isEmpty && !terminating { NSApp.terminate(nil) }
    }

    func applicationWillTerminate(_ note: Notification) {
        terminating = true
        if engine.isRunning { engine.terminate() }
    }

    func installMenu() {
        let bar = NSMenu()
        func menu(_ title: String) -> NSMenu {
            let child = NSMenu(title: title)
            let item = NSMenuItem()
            item.submenu = child
            bar.addItem(item)
            return child
        }
        let app = menu("PrivacyFidelity")
        app.addItem(withTitle: "About PrivacyFidelity", action: #selector(NSApplication.orderFrontStandardAboutPanel(_:)), keyEquivalent: "")
        app.addItem(.separator())
        app.addItem(withTitle: "Hide PrivacyFidelity", action: #selector(NSApplication.hide(_:)), keyEquivalent: "h")
        app.addItem(withTitle: "Quit PrivacyFidelity", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        let file = menu("File")
        file.addItem(withTitle: "Open Current Page in Browser", action: #selector(openBrowser), keyEquivalent: "b").target = self
        file.addItem(withTitle: "Print…", action: #selector(printPage), keyEquivalent: "p").target = self
        file.addItem(withTitle: "Close Window", action: #selector(NSWindow.performClose(_:)), keyEquivalent: "w")
        let edit = menu("Edit")
        for (title, key) in [("Undo","z"), ("Redo","Z"), ("Cut","x"), ("Copy","c"), ("Paste","v"), ("Select All","a")] {
            edit.addItem(withTitle: title, action: Selector(title == "Select All" ? "selectAll:" : title.lowercased() + ":"), keyEquivalent: key)
        }
        let view = menu("View")
        view.addItem(withTitle: "Back", action: #selector(back), keyEquivalent: "[").target = self
        view.addItem(withTitle: "Forward", action: #selector(forward), keyEquivalent: "]").target = self
        view.addItem(withTitle: "Reload", action: #selector(reloadPage), keyEquivalent: "r").target = self
        let window = menu("Window")
        window.addItem(withTitle: "Minimize", action: #selector(NSWindow.performMiniaturize(_:)), keyEquivalent: "m")
        window.addItem(withTitle: "Zoom", action: #selector(NSWindow.performZoom(_:)), keyEquivalent: "")
        NSApp.windowsMenu = window
        let help = menu("Help")
        help.addItem(withTitle: "PrivacyFidelity Quick Start", action: #selector(guide), keyEquivalent: "?").target = self
        help.addItem(withTitle: "Third-Party Notices", action: #selector(notices), keyEquivalent: "").target = self
        NSApp.mainMenu = bar
    }

    @objc func back() { active?.goBack() }
    @objc func forward() { active?.goForward() }
    @objc func reloadPage() { active?.reload() }
    @objc func openBrowser() {
        if let url = active?.url ?? startURL, local(url) { NSWorkspace.shared.open(url) }
    }
    @objc func printPage() {
        guard let web = active, let window = web.window else { return }
        web.printOperation(with: NSPrintInfo.shared).runModal(for: window, delegate: nil, didRun: nil, contextInfo: nil)
    }
    @objc func guide() {
        let alert = NSAlert()
        alert.messageText = "Try a local privacy check"
        alert.informativeText = """
        In Test lab, choose Cookie consent and click Run both versions. Look for a contradicted promise, a corrected version and two matching replays. Select JSON to save evidence. Try the same steps with Global Privacy Control.

        Use fictional data. The core examples run on your Mac. Full policy review and Browser agent require a separate local Ollama service with qwen3:8b. Fetching a public URL and hosted AI use external services. The desktop example replays observations without recording your screen.

        Quit to stop the local server. Saved Studio exercises stay in ~/.privacyfidelity/artifacts/evaluation. This is a preview for testing.
        """
        alert.runModal()
    }
    @objc func notices() {
        if let folder = Bundle.main.resourceURL?.appendingPathComponent("Licenses") { NSWorkspace.shared.open(folder) }
    }
}

let app = NSApplication.shared
let delegate = Workspace()
app.setActivationPolicy(.regular)
app.delegate = delegate
app.run()
