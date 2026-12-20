import AppKit
import WebKit

extension Workspace {
    func local(_ url: URL) -> Bool {
        guard let start = startURL else { return false }
        return url.scheme == "http" && url.host == "127.0.0.1" && url.port == start.port
            && url.user == nil && url.password == nil
    }

    func webView(_ web: WKWebView, decidePolicyFor action: WKNavigationAction,
                 decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { decisionHandler(.cancel); return }
        if url.scheme == "blob", let source = action.sourceFrame.request.url, local(source) {
            decisionHandler(.download)
        } else if local(url) {
            decisionHandler(action.shouldPerformDownload ? .download : .allow)
        } else {
            if action.navigationType == .linkActivated, ["http", "https"].contains(url.scheme) {
                NSWorkspace.shared.open(url)
            }
            decisionHandler(.cancel)
        }
    }

    func webView(_ web: WKWebView, decidePolicyFor response: WKNavigationResponse,
                 decisionHandler: @escaping (WKNavigationResponsePolicy) -> Void) {
        let disposition = (response.response as? HTTPURLResponse)?.value(forHTTPHeaderField: "Content-Disposition")
        decisionHandler(disposition?.lowercased().hasPrefix("attachment") == true || !response.canShowMIMEType ? .download : .allow)
    }

    func webView(_ web: WKWebView, createWebViewWith config: WKWebViewConfiguration,
                 for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        guard action.targetFrame == nil, let url = action.request.url, local(url) else { return nil }
        return newWindow(config).contentView as? WKWebView
    }

    func webViewDidClose(_ web: WKWebView) { web.window?.close() }

    func webView(_ web: WKWebView, runOpenPanelWith parameters: WKOpenPanelParameters,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping ([URL]?) -> Void) {
        guard let window = web.window else { return completionHandler(nil) }
        let panel = NSOpenPanel()
        panel.allowsMultipleSelection = parameters.allowsMultipleSelection
        panel.canChooseDirectories = false
        panel.beginSheetModal(for: window) { completionHandler($0 == .OK ? panel.urls : nil) }
    }

    func webView(_ web: WKWebView, runJavaScriptConfirmPanelWithMessage message: String,
                 initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        guard let window = web.window else { return completionHandler(false) }
        let alert = NSAlert()
        alert.messageText = message
        alert.addButton(withTitle: "Continue")
        alert.addButton(withTitle: "Cancel")
        alert.beginSheetModal(for: window) { completionHandler($0 == .alertFirstButtonReturn) }
    }

    func webView(_ web: WKWebView, navigationAction: WKNavigationAction, didBecome download: WKDownload) {
        download.delegate = self
    }

    func webView(_ web: WKWebView, navigationResponse: WKNavigationResponse, didBecome download: WKDownload) {
        download.delegate = self
    }

    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse,
                  suggestedFilename: String, completionHandler: @escaping (URL?) -> Void) {
        if testing { return completionHandler(smoke.file) }
        guard let window = download.webView?.window else { return completionHandler(nil) }
        let panel = NSSavePanel()
        panel.nameFieldStringValue = (suggestedFilename as NSString).lastPathComponent
        panel.canCreateDirectories = true
        panel.beginSheetModal(for: window) { answer in
            guard answer == .OK, let target = panel.url else { return completionHandler(nil) }
            // WebKit requires a fresh destination. Use a temporary file in the same folder
            // and let the save panel authorize any replacement, only after a full download.
            let temp = target.deletingLastPathComponent().appendingPathComponent(".\(UUID().uuidString).download")
            self.pending[ObjectIdentifier(download)] = (temp, target)
            completionHandler(temp)
        }
    }

    func downloadDidFinish(_ download: WKDownload) {
        if testing { smoke.downloaded = true; return }
        guard let (temp, target) = pending.removeValue(forKey: ObjectIdentifier(download)) else { return }
        do {
            if FileManager.default.fileExists(atPath: target.path) {
                _ = try FileManager.default.replaceItemAt(target, withItemAt: temp)
            } else {
                try FileManager.default.moveItem(at: temp, to: target)
            }
        } catch {
            try? FileManager.default.removeItem(at: temp)
            NSAlert(error: error).runModal()
        }
    }

    func download(_ download: WKDownload, didFailWithError error: Error, resumeData: Data?) {
        if testing { return fail("WebKit download failed: \(error.localizedDescription)") }
        if let (temp, _) = pending.removeValue(forKey: ObjectIdentifier(download)) {
            try? FileManager.default.removeItem(at: temp)
            NSAlert(error: error).runModal()
        }
    }
}
