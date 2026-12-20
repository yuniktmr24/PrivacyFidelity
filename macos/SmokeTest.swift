import AppKit
import WebKit

// Runs only when the app executable is explicitly launched with --smoke-test.
// Uses the same window, navigation policy, downloads, engine and Chromium as a normal launch.
final class SmokeTest {
    let file = FileManager.default.temporaryDirectory.appendingPathComponent("PrivacyFidelity-\(UUID().uuidString).json")
    var downloaded = false
    private var stage = 0
    private let steps = [
        "if (!q('.run')) return false; q('.run').click(); return true",
        "if (!q('.success')) return false; q('[aria-label=\"Download Planted fault JSON\"]').click(); return true",
        "q('.switch button:last-child').click(); return true",
        "if(q('.switch button:last-child').getAttribute('aria-pressed') !== 'true') return false; q('.run').click(); return true",
        "if (!q('.success')) return false; q('.actions button.plain').click(); return true",
        "return !!q('.summary') && document.body.innerText.includes('Other marker detected')",
        "location.href='/';return true",
        "return !!q('#website-url')",
    ]
    func start(_ host: Workspace, _ web: WKWebView) {
        print("Workspace URL \(host.startURL!.absoluteString)")
        fflush(stdout)
        DispatchQueue.main.asyncAfter(deadline: .now() + 130) {
            host.fail("Timed out at native step \(self.stage + 1).")
        }
        tick(host, web)
    }

    private func tick(_ host: Workspace, _ web: WKWebView) {
        guard !host.terminating else { return }
        if stage == steps.count {
            guard downloaded, let data = try? Data(contentsOf: file),
                  let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let findings = json["findings"] as? [[String: Any]], findings.first?["verdict"] as? String == "contradicted"
            else { host.fail("Expected a downloaded JSON report with a contradicted promise."); return }
            try? FileManager.default.removeItem(at: file)
            print("PASS Native window, consent and GPC pairs, synthetic desktop replay, JSON export and policy navigation.")
            fflush(stdout)
            NSApp.terminate(nil)
            return
        }
        let js = "(() => {const q = s => document.querySelector(s); \(steps[stage])})()"
        web.evaluateJavaScript(js) { result, error in
            if let error { host.fail("Step \(self.stage + 1): \(error.localizedDescription)"); return }
            if result as? Bool == true {
                self.stage += 1
                print("Step \(self.stage) passed")
                fflush(stdout)
            }
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.35) { self.tick(host, web) }
        }
    }
}
