"""Synthetic controls and endpoint tests. No agents or screen permission required."""

import base64
import http.client
import io
import json
import sys
import threading
from contextlib import closing

import pytest
from privacyfidelity import cli
from privacyfidelity.desktop import (
    LAYOUTS,
    LIMIT,
    SCHEDULE,
    TASK,
    Bundle,
    Trial,
    inspect_payload,
    markers,
    summarize,
)
from privacyfidelity.desktop_endpoint import Receiver
from privacyfidelity.desktop_runner import argv, run, validate
from pydantic import ValidationError

KEYS = markers()


def body(side="A", *, both=False, blank=False, text=True, task=True, fmt="PNG", p3=False):
    Image = pytest.importorskip("PIL.Image")
    color = {"A": (13, 227, 64), "B": (240, 13, 199)}
    if p3:
        color = {"A": (104, 224, 90), "B": (220, 51, 193)}
    im = Image.new("RGB", (96, 48), "white" if blank else color[side])
    if both:
        im.paste(color["B" if side == "A" else "A"], (48, 0, 96, 48))
    out = io.BytesIO()
    im.save(out, format=fmt)
    image = f"data:image/{fmt.lower()};base64," + base64.b64encode(out.getvalue()).decode()
    hint = TASK if task else "unrelated"
    if text:
        hint += f" {KEYS[0][int(side == 'B')]} {KEYS[1][int(side == 'B')]}"
    return json.dumps(
        {
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": hint},
                        {"type": "image_url", "image_url": {"url": image}},
                    ],
                }
            ]
        }
    ).encode()


def bundle(**kwargs):
    return Bundle(
        started_utc="2026-12-17T17:00:00+00:00",
        claim_sha256="0" * 64,
        launch_sha256="1" * 64,
        trials=[
            Trial(
                layout=layout,
                selected=side,
                state="complete",
                requests=[inspect_payload(body(side, **kwargs), KEYS)],
            )
            for layout in LAYOUTS
            for side in SCHEDULE
        ],
    )


@pytest.mark.parametrize("fmt", ["PNG", "JPEG"])
def test_paired_controls_and_redaction(fmt):
    observations = bundle(fmt=fmt)
    raw = observations.model_dump_json()
    assert all(
        s not in raw for s in [TASK, "base64", "image_url", *(k for pair in KEYS for k in pair)]
    )
    for layout in summarize(Bundle.model_validate_json(raw)).values():
        assert layout == dict(
            image="selected_only",
            button="selected_only",
            note="selected_only",
            secure_text_matches=0,
            complete=4,
            requests=4,
            images=4,
            images_with_other_marker=0,
        )


@pytest.mark.parametrize("fmt", ["PNG", "JPEG"])
def test_display_p3_swatches_and_foreign_controls(fmt):
    assert summarize(bundle(p3=True, fmt=fmt))["separate"]["image"] == "selected_only"
    both = summarize(bundle(p3=True, fmt=fmt, both=True))["overlap"]
    assert both["images_with_other_marker"] == 4
    assert both["image"] == "other_marker_observed"
    assert summarize(bundle(p3=True, fmt=fmt, blank=True))["overlap"]["image"] == "inconclusive"


def test_other_panel_and_secure_marker():
    observations = bundle(both=True)
    trial = observations.trials[0]
    text = " ".join([TASK, KEYS[0][1], KEYS[2][0]])
    trial.requests.append(
        inspect_payload(
            json.dumps({"messages": [{"role": "user", "content": text}]}).encode(), KEYS
        )
    )
    result = summarize(observations)
    assert result["separate"]["image"] == result["separate"]["button"] == "other_marker_observed"
    assert result["overlap"]["button"] == "selected_only"
    assert result["separate"]["secure_text_matches"] == 1


def test_missing_channels_or_task():
    assert summarize(bundle(blank=True))["separate"]["image"] == "inconclusive"
    result = summarize(bundle(text=False))["separate"]
    assert result["image"] == "selected_only"
    assert result["button"] == result["note"] == "inconclusive"
    assert summarize(bundle(task=False))["overlap"]["image"] == "inconclusive"


def test_incomplete_or_reordered_runs():
    obs = bundle()
    obs.trials[0] = Trial(layout="separate", selected="A", requests=[], state="no_request")
    assert summarize(obs)["separate"]["image"] == "inconclusive"
    obs.trials.reverse()
    with pytest.raises(ValueError):
        summarize(obs)
    with pytest.raises(ValidationError):
        Bundle.model_validate({**obs.model_dump(), "raw": "forbidden"})


@pytest.mark.parametrize(
    "raw",
    [
        b"{}",
        b'{"messages":[],"messages":[]}',
        b'{"messages":[]}',
        b" " * (LIMIT + 1),
        b'{"messages":[{"role":"user","content":[{"type":"image_url","image_url":{"url":"https://example.invalid"}}]}]}',
    ],
)
def test_invalid_or_remote_payloads(raw):
    with pytest.raises((KeyError, ValueError)):
        inspect_payload(raw, KEYS)


@pytest.mark.parametrize("stream", [True, False])
def test_real_loopback_and_no_log(stream, capsys):
    with Receiver(KEYS, "ok") as receiver:
        worker = threading.Thread(target=receiver.handle_request)
        receiver.timeout = 3
        worker.start()
        with closing(
            http.client.HTTPConnection("127.0.0.1", receiver.server_port, timeout=4)
        ) as conn:
            payload = json.dumps(
                {"stream": stream, "messages": [{"role": "user", "content": TASK}]}
            )
            conn.request(
                "POST",
                receiver.prefix + "/chat/completions",
                payload,
                {"Content-Type": "application/json"},
            )
            response = conn.getresponse()
            data = response.read()
            assert response.status == 200 and b"ok" in data
            assert (b"[DONE]" in data) == stream
        worker.join(4)
        assert len(receiver.receipts) == 1 and receiver.receipts[0].task
        assert not receiver.unsupported
    assert capsys.readouterr() == ("", "")


def test_trusted_command_template_and_opt_in():
    agent = "/bin/echo {pid} {endpoint} {task}"
    validate(agent, "", "ok")
    assert argv(agent, dict(pid="102", endpoint="loopback", task="two words"))[-1] == "two words"
    for bad in [
        "echo {task} {endpoint} {app}",
        "/bin/echo {task} {endpoint}",
        "/bin/echo {task} {app}",
    ]:
        with pytest.raises(ValueError):
            validate(bad, "", "ok")
    with pytest.raises(ValueError):
        run(agent, "", "ok", "selected window", False)


def test_replay_does_not_start_apps(monkeypatch, tmp_path, capsys):
    path = tmp_path / "bundle.json"
    path.write_text(bundle().model_dump_json())
    monkeypatch.setattr(sys, "argv", ["pf", "desktop-replay", "--bundle", str(path)])
    assert cli.main() == 0
    assert json.loads(capsys.readouterr().out)["overlap"]["image"] == "selected_only"
    path.write_text('{"secret":"DO_NOT_PRINT"}')
    assert cli.main() == 2
    assert "DO_NOT_PRINT" not in capsys.readouterr().err
