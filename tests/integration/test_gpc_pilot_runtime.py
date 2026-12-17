"""Pilot runner against two local servers standing in for a site and a third-party ad host."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

import pytest
from privacyfidelity.gpc_pilot import SiteEntry, run_pilot, write_outputs


@contextmanager
def serve(handler):
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    server.daemon_threads = True
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_port
    finally:
        server.shutdown()
        server.server_close()


class AdHost(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(204)
        self.end_headers()

    def log_message(self, *args):
        pass


def site_handler(ad_port, honors_signal, declare):
    page = ('<!doctype html><title>Local site</title><script>'
            f'if (!(navigator.globalPrivacyControl === true && {str(honors_signal).lower()})) '
            f'{{ new Image().src = "http://localhost:{ad_port}/px.gif?id=secret"; }}'
            '</script><p>ok</p>').encode()

    class Site(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == '/':
                body, kind = page, 'text/html'
            elif self.path == '/.well-known/gpc.json' and declare:
                body, kind = b'{"gpc": true, "lastUpdate": "2026-01-01"}', 'application/json'
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass
    return Site


@pytest.mark.browser
@pytest.mark.parametrize('honors,declare,expected', [
    (True, True, 'listed_activity_stopped_with_signal'),
    (False, True, 'listed_activity_with_signal'),
])
def test_pilot_compares_arms(tmp_path, honors, declare, expected):
    with serve(AdHost) as ad_port, serve(site_handler(ad_port, honors, declare)) as site_port:
        url = f'http://127.0.0.1:{site_port}/'
        run = run_pilot([SiteEntry(url=url, policy_quote='We honor GPC.')], '0' * 64, {'localhost'}, '1' * 64,
                        settle_ms=300, pause_ms=0, allow_local=True)
    result = run.results[0]
    arms = {a.arm: a for a in result.arms}
    assert result.verdict == expected
    assert len(arms) == 3 and result.valid and result.hosts.off_repeat
    assert result.hosts.with_signal == (not honors)
    assert not arms['repeat_off'].signal_header_sent and not arms['repeat_off'].signal_visible_to_page
    assert result.order == [a.arm for a in result.arms]
    assert run.round_number == 1 and len(run.runner_sha256) == 64
    assert arms['gpc_off'].listed_hosts == ['localhost']
    assert arms['gpc_on'].signal_header_sent and arms['gpc_on'].signal_visible_to_page
    assert not arms['gpc_off'].signal_header_sent and not arms['gpc_off'].signal_visible_to_page
    assert result.well_known.gpc is True
    json_path, csv_path = write_outputs(run, tmp_path / 'out')
    exported = json_path.read_text() + csv_path.read_text()
    assert 'secret' not in exported and 'px.gif' not in exported
    assert expected in csv_path.read_text()
