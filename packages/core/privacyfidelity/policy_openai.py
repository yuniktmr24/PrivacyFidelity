"""Opt-in Responses API. No client-side provider calls or executable model tools."""
from __future__ import annotations

import http.client
import json
import math
import socket
import sqlite3
import threading
import time
from typing import Any

from pydantic import SecretStr

from .contracts import digest
from .openai_config import BUDGET, api_key, budget_limit, valid_key
from .policy_contracts import ModelRun, PolicyAnalysis, PolicySnapshot
from .policy_fetch import _PinnedConnection, resolve_public
from .policy_model import (
    MAX_RESPONSE,
    PROMPT_VERSION,
    SYSTEM_PROMPT,
    ModelError,
    extraction_schema,
    model_input,
    validate_extraction,
)

# Standard USD / million tokens. Cached input conservatively full price.
RATES: dict[str, tuple[float, float]] = {
    'gpt-5.4-mini': (0.75, 4.50), 'gpt-5.4-nano': (0.20, 1.25), 'gpt-5.4': (2.50, 15.0),
}
SNAPSHOTS = {'gpt-5.4-mini': 'gpt-5.4-mini-2026-03-17',
             'gpt-5.4-nano': 'gpt-5.4-nano-2026-03-17',
             'gpt-5.4': 'gpt-5.4-2026-03-05'}
PRICING_VERSION = 'openai-standard-2026-12-17'
MAX_INPUT = 100_000
OUTPUT_TOKENS = 4096
REQUEST_SECONDS = 90.0
_SLOT = threading.Lock()


def status() -> dict[str, Any]:
    try:
        used, limit = BUDGET.used(), budget_limit()
        try:
            api_key()
        except ModelError:
            return {'available': False, 'model': 'gpt-5.4-mini', 'models': list(RATES),
                    'detail': 'No usable saved key. Use a one-time API key in this local app.',
                    'budget_limit_usd': limit / 1_000_000, 'budget_reserved_usd': used / 1_000_000}
        available = used < limit
        detail = ('Key configured locally; API access is not yet verified. Paid external processing.'
                  if available else 'Local budget ceiling reached; review usage before increasing it.')
    except (ModelError, OSError, sqlite3.Error) as exc:
        available, used = False, 0
        limit = 1_000_000
        detail = str(exc) if isinstance(exc, ModelError) else 'Local OpenAI configuration/accounting is unavailable.'
    return {'available': available, 'model': 'gpt-5.4-mini', 'models': list(RATES), 'detail': detail,
            'budget_limit_usd': limit / 1_000_000, 'budget_reserved_usd': used / 1_000_000}


def _request(payload: dict[str, Any], key: str) -> dict[str, Any]:
    deadline = time.monotonic() + REQUEST_SECONDS
    connection: _PinnedConnection | None = None
    response: http.client.HTTPResponse | None = None

    def abort() -> None:
        sock = connection.wire_socket if connection else None
        if sock is not None:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    timer = threading.Timer(REQUEST_SECONDS, abort)
    timer.daemon = True
    timer.start()
    try:
        address = resolve_public('api.openai.com', 443, deadline)[0]
        connection = _PinnedConnection('api.openai.com', 443, address, True, deadline)
        connection.request('POST', '/v1/responses',
                           body=json.dumps(payload, ensure_ascii=False).encode(),
                           headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json',
                                    'Accept-Encoding': 'identity', 'Connection': 'close'})
        response = connection.getresponse()
        if response.status != 200:
            message = {401:'OpenAI rejected the API key. Check your project key before trying again.',
                       403:'OpenAI denied access to this model or project.',
                       429:'OpenAI quota or rate limit reached. Check API billing and limits.'}.get(
                           response.status, 'OpenAI request failed. Check model access and retry manually.')
            raise ModelError(message)
        if response.getheader('Content-Encoding', 'identity') not in {'identity', ''}:
            raise ModelError('Unsupported OpenAI response encoding.')
        raw = response.read(MAX_RESPONSE + 1)
        if len(raw) > MAX_RESPONSE:
            raise ModelError('OpenAI response exceeded the size limit; no report was created.')
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise ModelError('OpenAI returned an invalid response.')
        return result
    except (OSError, http.client.HTTPException, ValueError) as exc:
        if isinstance(exc, ModelError):
            raise
        raise ModelError('OpenAI connection failed, timed out or returned invalid data. '
                         'No automatic retry was made; the cost reservation remains held.') from None
    finally:
        timer.cancel()
        if response is not None:
            response.close()
        if connection is not None:
            connection.close()
            if connection.wire_socket is not None:
                connection.wire_socket.close()


def cost_micros(model: str, input_tokens: int, output_tokens: int) -> int:
    rate_in, rate_out = RATES[model]
    return math.ceil(input_tokens * rate_in + output_tokens * rate_out)


def infer_openai(document: PolicySnapshot, model: str, *, allow_external: bool,
                 once: SecretStr | None, prompt: str, version: str, name: str,
                 schema: dict[str, Any], content_in: str) -> tuple[str, ModelRun]:
    if not allow_external:
        raise ModelError('Confirm sending this policy text to OpenAI and incurring API usage charges.')
    if model not in RATES:
        raise ModelError('Unsupported OpenAI model.')
    document = PolicySnapshot.model_validate(document.model_dump())
    if len(document.normalized_text.encode('utf-8')) > MAX_INPUT:
        raise ModelError('OpenAI extraction supports up to 100,000 characters/UTF-8 bytes. Use rules or a shorter excerpt.')
    key = api_key() if once is None else valid_key(once.get_secret_value())
    if key in document.normalized_text or key in content_in:
        raise ModelError('Remove the API key from the policy text before analyzing.')
    if not _SLOT.acquire(blocking=False):
        raise ModelError('An OpenAI analysis is already running. Wait and retry.')
    started = time.monotonic()
    try:
        payload = {
            'model': SNAPSHOTS[model], 'store': False, 'stream': False,
            'service_tier': 'default', 'reasoning': {'effort': 'none'},
            'max_output_tokens': OUTPUT_TOKENS, 'truncation': 'disabled',
            'input': [{'role':'system', 'content':prompt},
                      {'role':'user', 'content':content_in}],
            'text': {'format': {'type':'json_schema', 'name':name, 'strict':True, 'schema':schema}},
        }
        # UTF-8 byte count is a conservative token bound for these byte-based tokenizers;
        # include the entire JSON payload plus 1024 framing tokens as headroom.
        input_bound = len(json.dumps(payload, ensure_ascii=False).encode()) + 1024
        reservation = BUDGET.reserve(cost_micros(model, input_bound, OUTPUT_TOKENS))
        result = _request(payload, key)
        usage = result.get('usage')
        tokens_in = usage.get('input_tokens') if isinstance(usage, dict) else None
        tokens_out = usage.get('output_tokens') if isinstance(usage, dict) else None
        if (type(tokens_in) is not int or type(tokens_out) is not int
                or tokens_in < 0 or tokens_out < 0):
            raise ModelError('OpenAI usage metadata is missing or invalid. The reservation remains held.')
        actual = cost_micros(model, tokens_in, tokens_out)
        BUDGET.settle(reservation, actual)
        if tokens_in > input_bound or tokens_out > OUTPUT_TOKENS:
            raise ModelError('OpenAI usage exceeded the expected bounds. Review usage before retrying.')
        if result.get('status') != 'completed' or result.get('model') != SNAPSHOTS[model]:
            raise ModelError('OpenAI returned incomplete output or an unexpected model; no report was created.')
        outputs = result.get('output')
        if not isinstance(outputs, list) or len(outputs) != 1:
            raise ModelError('OpenAI returned unexpected output; no report was created.')
        message = outputs[0]
        if not isinstance(message, dict) or message.get('type') != 'message' or message.get('role') != 'assistant':
            raise ModelError('OpenAI returned a non-message output; no report was created.')
        content = message.get('content')
        if not isinstance(content, list) or len(content) != 1 or not isinstance(content[0], dict):
            raise ModelError('OpenAI returned unexpected message content.')
        if content[0].get('type') == 'refusal':
            raise ModelError('OpenAI declined this extraction. No report was created.')
        text = content[0].get('text')
        if content[0].get('type') != 'output_text' or not isinstance(text, str):
            raise ModelError('OpenAI returned unsupported content.')
        run = ModelRun(provider='openai', model=SNAPSHOTS[model], model_digest=None,
                       runtime_version='responses-api-v1', prompt_version=version,
                       prompt_sha256=digest(prompt), context_tokens=None, seed=None,
                       temperature=None, input_characters=len(document.normalized_text),
                       elapsed_seconds=round(time.monotonic()-started,3),
                       input_tokens=tokens_in, output_tokens=tokens_out,
                       estimated_cost_usd=actual / 1_000_000, pricing_version=PRICING_VERSION)
        if key in text:
            raise ModelError('Unsafe response discarded. No report was created.')
        return text, run
    except (OSError, sqlite3.Error):
        raise ModelError('Local OpenAI usage accounting is unavailable. No automatic retry was made.') from None
    finally:
        _SLOT.release()


def analyze_with_openai(document: PolicySnapshot, model: str = 'gpt-5.4-mini',
                        *, allow_external: bool = False, once: SecretStr | None = None) -> PolicyAnalysis:
    text, run = infer_openai(document, model, allow_external=allow_external, once=once,
                             prompt=SYSTEM_PROMPT, version=PROMPT_VERSION, name='privacy_commitments',
                             schema=extraction_schema(), content_in=model_input(document))
    report = validate_extraction(document, text, run)
    report.limitations.append('Policy text was sent to OpenAI. store=false was requested; '
                              'provider retention policies still apply. Cost is an estimate, not an invoice.')
    return report
