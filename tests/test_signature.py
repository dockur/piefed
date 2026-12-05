"""Tests for HttpSignature digest calculation and signature parse/compile round-trip."""
from pathlib import Path

from app.activitypub.signature import HttpSignature
from app.utils import file_get_contents

REPO_ROOT = Path(__file__).resolve().parent.parent
TESTING_DATA = REPO_ROOT / 'testing_data'


def _read(name):
    return file_get_contents(str(TESTING_DATA / name))


def test_digest_matches_stored_values():
    for i in (1, 2, 3):
        body = _read(f'body_{i}.json')
        expected_digest = _read(f'digest_{i}')
        assert expected_digest == HttpSignature.calculate_digest(body.encode())


def test_signature_parse_compile_roundtrip():
    for i in (1, 2, 3):
        signature = _read(f'signature_{i}')
        parsed = HttpSignature.parse_signature(signature)
        original = sorted(signature.split(','))
        processed = sorted(HttpSignature.compile_signature(parsed).split(','))
        assert original == processed
