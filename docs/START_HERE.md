# PrivacyFidelity 0.9.2

Review a privacy promise, observe a known discrepancy and check the correction locally. This release includes experimental testing tools. It contains synthetic examples. It does not issue compliance determinations.

## Start the app

1. Install Python 3.12 or 3.13 if needed. Use [python.org](https://www.python.org/downloads/). On Linux, include the matching venv package.
2. Extract the whole ZIP to a folder. Keep the wheel, checksum file and installer together.
3. Run **Start PrivacyFidelity.command** on macOS or **Start PrivacyFidelity.cmd** on Windows. You can also open a terminal in this folder and run `python3 install.py` on macOS or Linux, or `py -3 install.py` on Windows. These are unsigned preview scripts. Only run a copy you trust.

The first run needs internet access to install Python dependencies and a headless Chromium browser with FFmpeg. Allow several minutes and about 1 GB of free space. Later launches reuse the environment. No Git, Node, model, API key, screen access or real data is needed for the quick test. The installer uses your home directory and the normal Playwright browser cache.

The browser opens **Test lab** on a local address. If it does not, copy the address printed in the terminal. The port is chosen automatically. Keep that terminal open while you work. Press Ctrl+C there to stop the app.

## Start without an AI account

Select **Full policy review → Open offline exercise**. Read the fictional notice and inspect the three prewritten interpretations. Approve a test only if it fits. Make your judgment before revealing the tool result, then try a change and verify it in a new browser. This demonstrates compilation and observation. The exercise skips model interpretation. Save the JSON before restarting.

## Try the consent planner

Open **Full policy review** and select **0.9.2 · Hybrid**. Paste the short example in the [Juniper guide](JUNIPER_FULL_POLICY.md#try-a-generated-consent-rule). Review the proposed rule, source evidence and independent pairs before running the local browser test. **0.9.2 · RACC** uses fewer cases and can miss a defect that happens only after refusal. Both modes can make one or two model requests each time you plan. They support advertising cookies, newsletter checkboxes and marketing partner email transfers. Pasting a policy never directs the browser to that business.

## Independent evaluation

In **Test lab**, scroll to **Explore the workspace** and open **Independent evaluation**. Keep the checklist open while using each task window. Record outcomes and assistance separately. A blocked or skipped task is useful evidence about setup. Choose **Review & export** to save a JSON summary, even if you stop early. It contains only fixed choices and version information. Save the individual evidence reports separately. **Clear selections** resets only this checklist.

Five tasks work without an AI model. The GPC task uses a fictional site. The desktop task replays example observations without capturing the screen. The browser agent needs a local model. The Juniper planner accepts a local model or optional paid OpenAI processing. Use synthetic data and your own trusted device. You can decline cloud processing and record a blocker.

## First five minutes

1. In **Test lab**, keep **Cookie consent** selected and click **Run both versions**. Allow Chromium to finish. The planted fault should say **Promise contradicted**. The corrected version should say **Consistent in this test**. Both should show **Replay matched**. The check runs two prepared versions. It does not edit a real website.
2. Use the **JSON** buttons to inspect each report. The replay recomputes the verdict from the collected evidence. Repeating the browser visit requires **Run again**.
3. Select **Global Privacy Control** and repeat. This tests the opt-out signal on a fictional storefront.
4. Choose **Policy analysis**, then **Try synthetic sample** and **Analyze policy**. Select a statement to inspect the source. Leave the rules baseline selected.
5. For a hands-on correction, open **Sample evaluation**. Inspect the fictional checkout, compare received fields to the promise, record your decision, then follow the retest steps. Keep field receipt separate from HTTP transaction status.

If testing for a colleague, record the app version, operating system, steps attempted, expected and observed behavior, and any help you needed. Use fictional data. Review every report before sharing it.

## Optional features

- **Browser agent** requires a separate Ollama installation with `qwen3:8b` running locally. **Full policy review** also supports a one-run OpenAI API key. See [the workshop guide](JUNIPER_FULL_POLICY.md) and [the agent guide](BROWSER_AGENT.md). Only exercise trustworthy local targets you are authorized to test.
- **Desktop agents** in Test lab replays a synthetic example or a sanitized desktop bundle locally. It never launches an agent. Real desktop probing is an opt-in macOS CLI feature. Install its image support with `python3 install.py --desktop --check`, then see [desktop probe](DESKTOP_PROBE.md). Use a dedicated synthetic session.
- **Policy analysis** can fetch a public notice when you supply a URL. A separate hosted OpenAI option accepts your own one-run key and requires explicit acknowledgement and paid API access. No hosted processing is required for the quick test.
- The installed environment path is printed at startup. Its command is `bin/privacyfidelity` on macOS and Linux or `Scripts\privacyfidelity.exe` on Windows. Run it with `--help` for the complete CLI, including evidence replay and additional GPC tools. Public-site measurement is off by default.

## Hosted AI with OpenAI

In **Full policy review**, direct planning uses one request. Select **0.8 · Semantic review** to bind actions, conditions and timing, then review possible tests in a second pass. Select **0.8.1 · Scope and exceptions** to group statements about a practice, inspect their citations and check whether regional, audience or timing restrictions apply. This experimental method can withhold valid tests. Review all passages before accepting its decisions. The same model runs both passes. Hosted processing sends the notice, instructions and proposed checks to OpenAI and can incur two paid requests. Provider retention rules can apply. Use a trusted local workspace, fictional policies and the masked one-run field for a project key. The app clears the field on submission or a model change. Clipboard history, extensions and browser tools can still expose secrets. The local demonstrations work without a key.

## Troubleshooting and data

Run `python3 install.py --check` for four local checks without opening a browser window. On Windows substitute `py -3` for `python3`. Expect four PASS lines. Use `--repair` to reinstall dependencies or `--no-open` to copy the URL yourself. To choose a port, pass `--port 8766`. If a Linux browser reports missing OS libraries, install the listed dependencies using your distribution's package manager.

The launcher creates a private environment under `~/.privacyfidelity/environments`. Studio records, including a coordinator-only folder, can persist in `~/.privacyfidelity/artifacts/evaluation`. All tabs on this server share the Studio exercise. Do not share that folder with reviewers. Policy reports and workshop records can contain the full submitted notice. Never use customer data, credentials or a confidential notice. Downloaded files stay in the folder your browser selects.

To uninstall, stop the app and remove the specific environment printed at startup. Review any saved evaluations, downloads or optional credentials before removing them. Other applications may share the Playwright browser cache.

This release is licensed under Apache-2.0. The bundled Vue runtime has its own MIT notice. See LICENSE and Vue-LICENSE.txt in the tester ZIP.
