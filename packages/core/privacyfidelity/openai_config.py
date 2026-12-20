"""Local server-only credentials and persistent conservative usage accounting."""
from __future__ import annotations

import getpass
import math
import os
import re
import sqlite3
import stat
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from pydantic import SecretStr

from .policy_model import ModelError

_checkout = Path(__file__).resolve().parents[3]
PRIVATE = (_checkout if (_checkout / 'packages/core/privacyfidelity').resolve() == Path(__file__).resolve().parent
           else Path.home() / '.privacyfidelity') / '.private'


def private_directory() -> Path:
    if os.name != 'posix':
        raise ModelError('Local OpenAI key storage and accounting require macOS or Linux.')
    if PRIVATE.is_symlink():
        raise ModelError('OpenAI private configuration directory must not be a symbolic link.')
    PRIVATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    if PRIVATE.stat().st_uid != os.getuid():
        raise ModelError('OpenAI private directory must belong to this user.')
    PRIVATE.chmod(0o700)
    return PRIVATE


def valid_key(value: str) -> str:
    if not (value.startswith('sk-') and 20 <= len(value) <= 512
            and value.isascii() and all(33 <= ord(c) <= 126 for c in value)):
        raise ModelError('The OpenAI API key has an invalid format. Configure it locally again.')
    return value


def one_run_key(raw: object) -> SecretStr:
    """Validate an explicit key before queueing. Never fall back to a different account."""
    if (not isinstance(raw, str) or not re.fullmatch(r'sk-[a-zA-Z0-9_-]{17,509}', raw)
            or raw.startswith('sk-admin-')):
        raise ModelError('Use an OpenAI project API key for this request.')
    return SecretStr(raw)


def api_key() -> str:
    value = os.environ.get('OPENAI_API_KEY')
    if value:
        return valid_key(value)
    path = PRIVATE / 'openai-key'
    if os.name != 'posix':
        raise ModelError('Local OpenAI key storage and accounting require macOS or Linux.')
    if PRIVATE.is_symlink():
        raise ModelError('OpenAI private configuration directory must not be a symbolic link.')
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd, 'r') as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077
                    or info.st_uid != os.getuid() or info.st_size > 512):
                raise ModelError('OpenAI key file must be an owner-only regular file.')
            return valid_key(stream.read(513).strip())
    except FileNotFoundError:
        raise ModelError('Run privacyfidelity configure-openai in a local terminal, then refresh provider status.') from None
    except OSError:
        raise ModelError('Unable to read the local OpenAI credential file.') from None


def configure_key() -> None:
    if not sys.stdin.isatty():
        raise ModelError('Run configure-openai in an interactive terminal; hidden input is required.')
    value = valid_key(getpass.getpass('OpenAI API key (hidden; do not paste into chat): ').strip())
    directory = private_directory()
    temporary = directory / ('key-' + uuid4().hex)
    fd = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        with os.fdopen(fd, 'w') as stream:
            stream.write(value)
        os.replace(temporary, directory / 'openai-key')
    finally:
        temporary.unlink(missing_ok=True)
    print('Key saved locally with owner-only permissions. Refresh provider status in the UI.')
    print(f'Stored as plaintext in {directory / "openai-key"}. No API call was made.')
    if os.environ.get('OPENAI_API_KEY'):
        print('Note: OPENAI_API_KEY in the server environment takes precedence over this file.')


def budget_limit() -> int:
    try:
        value = float(os.environ.get('PF_OPENAI_BUDGET_USD', '1'))
        if not math.isfinite(value) or not 0 <= value <= 100:
            raise ValueError
        return int(value * 1_000_000)
    except ValueError:
        raise ModelError('PF_OPENAI_BUDGET_USD must be between 0 and 100 dollars.') from None


class Budget:
    """Reserve worst-case token cost before network; retain reservations on uncertain failures."""
    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        path = private_directory() / 'openai-usage.sqlite3'
        fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        os.close(fd)
        connection = sqlite3.connect(path, timeout=5)
        try:
            with connection:
                connection.execute('CREATE TABLE IF NOT EXISTS calls (id TEXT PRIMARY KEY, micros INTEGER NOT NULL CHECK(micros >= 0))')
                yield connection
        finally:
            connection.close()

    def used(self) -> int:
        if not (PRIVATE / 'openai-usage.sqlite3').exists():
            return 0
        with self._connect() as connection:
            value = connection.execute('SELECT COALESCE(SUM(micros), 0) FROM calls').fetchone()[0]
            return int(value)

    def reserve(self, micros: int) -> str:
        if micros <= 0:
            raise ModelError('Invalid OpenAI cost reservation.')
        with self._connect() as connection:
            connection.execute('BEGIN IMMEDIATE')
            used = int(connection.execute('SELECT COALESCE(SUM(micros), 0) FROM calls').fetchone()[0])
            if used + micros > budget_limit():
                raise ModelError('OpenAI local budget ceiling reached. Review usage before increasing PF_OPENAI_BUDGET_USD.')
            identifier = uuid4().hex
            connection.execute('INSERT INTO calls VALUES (?,?)', (identifier, micros))
            return identifier

    def settle(self, identifier: str, micros: int) -> None:
        if micros < 0:
            raise ModelError('Invalid OpenAI token accounting.')
        with self._connect() as connection:
            connection.execute('UPDATE calls SET micros=? WHERE id=?', (micros, identifier))


BUDGET = Budget()
