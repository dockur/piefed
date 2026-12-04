"""
Characterization ("golden") tests for PyLD, pinned to the canonicalisation
behaviour of the currently installed version (PyLD 3.3.0, requirements.txt).

Purpose: app/activitypub/signature.py verifies RsaSignature2017 LD
signatures by hashing jsonld.normalize(document, URDNA2015) -- the same
canonicalisation Mastodon uses.  If PyLD is upgraded again, these tests
tell us whether the upgrade changed canonicalisation output, which would
silently break (or change) LD-signature verification against the rest of
the fediverse.

Run from the repo root:

    pytest tests/test_pyld_characterization.py -v

The expected values below were generated with PyLD 2.0.4 and verified
unchanged on 3.3.0 (the 2.0.4 -> 3.3.0 upgrade did not alter them).  After
any future PyLD upgrade, run this file again: if it fails, the upgrade
changed jsonld.normalize/expand behaviour and signature compatibility must
be reviewed before shipping (if the change is intended and verified against
real Mastodon signatures, regenerate the goldens deliberately -- do not just
update them blindly).

Hermetic like tests/test_ld_signature_forgery.py: a static document loader
serves local copies of the remote contexts, so no network is needed.
"""

import hashlib
import json

import pytest
from pyld import jsonld

from app.activitypub.signature import LDSignature
from tests.test_ld_signature_forgery import (
    AS_URL,
    SEC_V1_URL,
    ACTIVITY_ID,
    KEY_ID,
    OBJECT_ID,
    VICTIM,
    _static_document_loader,
)

NORMALIZE_OPTIONS = {"algorithm": "URDNA2015", "format": "application/n-quads"}

# --- golden values, generated with PyLD 2.0.4, still valid on 3.3.0 ---------

ACTIVITY_NQUADS = (
    '<https://victim.example/users/alice/statuses/1/activity> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <https://www.w3.org/ns/activitystreams#Create> .\n'
    '<https://victim.example/users/alice/statuses/1/activity> <https://www.w3.org/ns/activitystreams#actor> <https://victim.example/users/alice> .\n'
    '<https://victim.example/users/alice/statuses/1/activity> <https://www.w3.org/ns/activitystreams#cc> <https://victim.example/users/alice/followers> .\n'
    '<https://victim.example/users/alice/statuses/1/activity> <https://www.w3.org/ns/activitystreams#object> <https://victim.example/users/alice/statuses/1> .\n'
    '<https://victim.example/users/alice/statuses/1/activity> <https://www.w3.org/ns/activitystreams#published> "2026-11-21T06:50:38Z" .\n'
    '<https://victim.example/users/alice/statuses/1/activity> <https://www.w3.org/ns/activitystreams#to> <https://www.w3.org/ns/activitystreams#Public> .\n'
    '<https://victim.example/users/alice/statuses/1> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <https://www.w3.org/ns/activitystreams#Note> .\n'
    '<https://victim.example/users/alice/statuses/1> <https://www.w3.org/ns/activitystreams#attributedTo> <https://victim.example/users/alice> .\n'
    '<https://victim.example/users/alice/statuses/1> <https://www.w3.org/ns/activitystreams#content> "<p>genuine post by alice</p>" .\n'
    '<https://victim.example/users/alice/statuses/1> <https://www.w3.org/ns/activitystreams#published> "2026-11-21T06:50:38Z" .\n'
    '<https://victim.example/users/alice/statuses/1> <https://www.w3.org/ns/activitystreams#sensitive> "true"^^<http://www.w3.org/2001/XMLSchema#boolean> .\n'
    '<https://victim.example/users/alice/statuses/1> <https://www.w3.org/ns/activitystreams#summary> "CW: lab" .\n'
)
ACTIVITY_HASH = 'd3ffcdaab1813072ecb785e5064bc282cc0b37c9a747a3e059f853e669f75ccb'
OPTIONS_HASH = '6a1a13ad91a581f79ee5a6b9c1c8e0bfcf45634f57f7795790f148256f0ba0cf'
BLANK_NODE_NQUADS = (
    '<https://victim.example/users/alice/statuses/1/activity> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <https://www.w3.org/ns/activitystreams#Create> .\n'
    '<https://victim.example/users/alice/statuses/1/activity> <https://www.w3.org/ns/activitystreams#actor> <https://victim.example/users/alice> .\n'
    '<https://victim.example/users/alice/statuses/1/activity> <https://www.w3.org/ns/activitystreams#object> _:c14n0 .\n'
    '_:c14n0 <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> <https://www.w3.org/ns/activitystreams#Note> .\n'
    '_:c14n0 <https://www.w3.org/ns/activitystreams#content> "no id here" .\n'
)
EXPAND_HASH = '294c97f653460917a21e83db0f37d17ee1f16f6906be25dcc66d881940f024a6'


@pytest.fixture(autouse=True)
def hermetic_jsonld():
    previous = jsonld.get_document_loader()
    jsonld.set_document_loader(_static_document_loader)
    yield
    jsonld.set_document_loader(previous)


def activity_document():
    return {
        "@context": [AS_URL, SEC_V1_URL],
        "id": ACTIVITY_ID,
        "type": "Create",
        "actor": VICTIM,
        "published": "2026-11-21T06:50:38Z",
        "to": ["https://www.w3.org/ns/activitystreams#Public"],
        "cc": [VICTIM + "/followers"],
        "object": {
            "id": OBJECT_ID,
            "type": "Note",
            "attributedTo": VICTIM,
            "content": "<p>genuine post by alice</p>",
            "summary": "CW: lab",
            "sensitive": True,
            "published": "2026-11-21T06:50:38Z",
        },
    }


def options_document():
    # the exact shape LDSignature.verify_signature / create_signature hash
    return {
        "@context": SEC_V1_URL,
        "creator": KEY_ID,
        "created": "2026-11-21T06:59:50Z",
    }


def test_normalize_activity_nquads_golden():
    nquads = jsonld.normalize(activity_document(), NORMALIZE_OPTIONS)
    assert nquads == ACTIVITY_NQUADS


def test_normalized_hash_activity_golden():
    # this is exactly the value LDSignature feeds into the RSA verify
    assert LDSignature.normalized_hash(activity_document()).decode() == ACTIVITY_HASH


def test_normalized_hash_options_document_golden():
    assert LDSignature.normalized_hash(options_document()).decode() == OPTIONS_HASH


def test_normalize_blank_node_labels_golden():
    doc = {
        "@context": [AS_URL],
        "id": ACTIVITY_ID,
        "type": "Create",
        "actor": VICTIM,
        "object": {"type": "Note", "content": "no id here"},
    }
    nquads = jsonld.normalize(doc, NORMALIZE_OPTIONS)
    assert nquads == BLANK_NODE_NQUADS


def test_expand_shape_golden():
    expanded = jsonld.expand(activity_document())
    digest = hashlib.sha256(json.dumps(expanded, sort_keys=True).encode()).hexdigest()
    assert digest == EXPAND_HASH


def test_normalize_is_deterministic_across_calls():
    # URDNA2015 must produce identical output on repeated runs; an upgrade
    # that makes it nondeterministic would break signature verification
    doc = activity_document()
    doc["object"]["tag"] = [{"type": "Hashtag", "name": "#pyld"}, {"name": "second"}]
    first = jsonld.normalize(doc, NORMALIZE_OPTIONS)
    second = jsonld.normalize(json.loads(json.dumps(doc)), NORMALIZE_OPTIONS)
    assert first == second
