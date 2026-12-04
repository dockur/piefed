"""
Test harness for the signature classes in app/activitypub/signature.py
(HttpSignature and LDSignature).

It reproduces the LD-signature forgery described in ap_vuln_fix/
(security.pdf / details.txt / repro.txt): PyLD's jsonld.normalize()
silently drops JSON-LD statements whose subject or object IRI contains
whitespace (still true on PyLD 3.3.0; scheme-less IRIs are instead
resolved against the base IRI, which changes the hash) and properties
that are undefined terms.  LDSignature.verify_signature() hashes only
the surviving canonical graph, so a FORGED document whose surviving
graph is identical to a victim's genuine signed activity verified with
the victim's real signature, and routes.py then processed the raw
(forged) JSON.

Run from the repo root:

    pytest tests/test_ld_signature_forgery.py -v

These are regression tests for the now-fixed vulnerability: the forgery
tests assert the SECURE behaviour (the forged document must be rejected)
and currently PASS because of the fixes in app/activitypub/signature.py
(id whitespace stripping) and app/activitypub/routes.py (processing the
rebuilt verified document).  On the pre-fix code the forgery tests FAILED
("DID NOT RAISE"), which was the reproduction.  The honest / tampered /
wrong-key controls must pass at all times, and
test_forged_graph_equals_signed_graph documents the underlying mechanism
(it compares canonical hashes directly and passes regardless of the fixes).

The harness is hermetic.  A static PyLD document loader serves minimal local
copies of the ActivityStreams and security/v1 contexts, and a bare Flask app
context satisfies the current_app lookup in the @context validation.
"""

import copy
import json
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from flask import Flask, Request
from pyld import jsonld
from werkzeug.test import EnvironBuilder

from app.activitypub.signature import (
    HttpSignature,
    LDSignature,
    RsaKeys,
    VerificationError,
    VerificationFormatError,
    http_date,
)

AS_URL = "https://www.w3.org/ns/activitystreams"
SEC_V1_URL = "https://w3id.org/security/v1"
AS = "https://www.w3.org/ns/activitystreams#"

# Minimal local stand-ins for the remote contexts, served by the static
# document loader below so the tests never touch the network.
AS_CONTEXT = {
    "@context": {
        "id": "@id",
        "type": "@type",
        "Create": AS + "Create",
        "Note": AS + "Note",
        "Delete": AS + "Delete",
        "Follow": AS + "Follow",
        "Like": AS + "Like",
        "Block": AS + "Block",
        "Undo": AS + "Undo",
        "Announce": AS + "Announce",
        "actor": {"@id": AS + "actor", "@type": "@id"},
        "object": {"@id": AS + "object", "@type": "@id"},
        "generator": AS + "generator",
        "instrument": AS + "instrument",
        "content": AS + "content",
        "summary": AS + "summary",
        "sensitive": AS + "sensitive",
        "inReplyTo": {"@id": AS + "inReplyTo", "@type": "@id"},
        "attributedTo": {"@id": AS + "attributedTo", "@type": "@id"},
        "published": AS + "published",
        "to": {"@id": AS + "to", "@type": "@id"},
        "cc": {"@id": AS + "cc", "@type": "@id"},
    }
}

SEC_CONTEXT = {
    "@context": {
        "sec": "https://w3id.org/security#",
        "signature": {"@id": "sec:signature", "@type": "@id"},
        "signatureValue": "sec:signatureValue",
        "creator": {"@id": "sec:creator", "@type": "@id"},
        "created": "sec:created",
        "expires": "sec:expires",
        "RsaSignature2017": "sec:RsaSignature2017",
    }
}

VICTIM = "https://victim.example/users/alice"
KEY_ID = VICTIM + "#main-key"
ACTIVITY_ID = VICTIM + "/statuses/1/activity"
OBJECT_ID = VICTIM + "/statuses/1"


def _static_document_loader(url, options):
    if url == AS_URL:
        document = AS_CONTEXT
    elif url == SEC_V1_URL:
        document = SEC_CONTEXT
    else:
        raise jsonld.JsonLdError("test loader", "loading document failed", "loading document failed")
    return {"contextUrl": None, "documentUrl": url, "document": document}


@pytest.fixture(autouse=True)
def hermetic_jsonld():
    """Serve contexts locally so canonicalisation never hits the network."""
    previous = jsonld.get_document_loader()
    jsonld.set_document_loader(_static_document_loader)
    yield
    jsonld.set_document_loader(previous)


@pytest.fixture(autouse=True)
def flask_app_context():
    """Bare app context for the current_app lookup in @context validation.

    is_invalid_get_request_uri is @cache.memoize'd, so the cache extension
    must be initialised too; SimpleCache keeps it in-memory and offline.
    """
    from app import cache

    app = Flask("signature-test")
    app.config["CACHE_TYPE"] = "SimpleCache"
    cache.init_app(app)
    with app.app_context():
        yield


@pytest.fixture(scope="module")
def keypair():
    """(private_pem, public_pem) of the victim."""
    return RsaKeys.generate_keypair()


def genuine_activity():
    """A genuine Create by the victim, shaped like a relayed Mastodon activity."""
    return {
        "@context": [AS_URL, SEC_V1_URL],
        "id": ACTIVITY_ID,
        "type": "Create",
        "actor": VICTIM,
        "published": "2026-11-21T06:50:38Z",
        "to": [AS + "Public"],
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


def signed_activity(keypair):
    doc = genuine_activity()
    doc["signature"] = LDSignature.create_signature(doc, keypair[0], KEY_ID)
    return doc


def forged_space_id_activity(signed):
    """Forgery form 1 (report case std-B-O1-space / ext-D-create-space).

    The outer forged activity's ids end in a space, so PyLD silently drops
    every statement about it; the victim's genuine signed activity is nested
    under "generator" and is the only graph that survives canonicalisation.
    """
    genuine = {k: v for k, v in signed.items() if k not in ("@context", "signature")}
    return {
        "@context": [AS_URL, SEC_V1_URL],
        "id": VICTIM + "/statuses/999/activity ",  # trailing space
        "type": "Create",
        "actor": VICTIM,
        "published": "2026-11-21T07:00:00Z",
        "object": {
            "id": VICTIM + "/statuses/999 ",  # trailing space
            "type": "Note",
            "attributedTo": VICTIM,
            "content": "<p>FORGED: alice never wrote this</p>",
        },
        "generator": genuine,
        "signature": copy.deepcopy(signed["signature"]),
    }


def forged_schemeless_id_activity(signed):
    """Forgery form 1 with scheme-less ids instead of trailing spaces."""
    forged = forged_space_id_activity(signed)
    forged["id"] = forged["id"].strip().replace("https://", "")
    forged["object"]["id"] = forged["object"]["id"].strip().replace("https://", "")
    return forged


def forged_dropped_subtree_activity(signed):
    """Forgery form 2 (report cases ext-X-hide-cw-space / ext-X-hide-reply-space).

    The signed graph is kept identical, but in the raw JSON the object's
    summary/sensitive live only in a second description of the same node,
    nested under a statement whose object IRI is invalid (trailing space)
    and therefore dropped.  PieFed reads the first description of the
    object, so the content warning / sensitive flag (or inReplyTo) is lost.
    """
    return {
        "@context": [AS_URL, SEC_V1_URL],
        "id": ACTIVITY_ID,
        "type": "Create",
        "actor": VICTIM,
        "published": "2026-11-21T06:50:38Z",
        "to": [AS + "Public"],
        "cc": [VICTIM + "/followers"],
        "object": {
            "id": OBJECT_ID,
            "type": "Note",
            "attributedTo": VICTIM,
            "content": "<p>genuine post by alice</p>",
            "published": "2026-11-21T06:50:38Z",
            # summary / sensitive deliberately absent from this description ...
            "instrument": [
                {
                    "id": OBJECT_ID + "#hidden-o ",  # invalid IRI: statement dropped
                    "generator": {  # ... but this node survives canonicalisation
                        "id": OBJECT_ID,
                        "summary": "CW: lab",
                        "sensitive": True,
                    },
                }
            ],
        },
        "signature": copy.deepcopy(signed["signature"]),
    }


def verify(doc, public_pem):
    # verify_signature pops "signature" out of the dict it is given, so always hand it a copy
    return LDSignature.verify_signature(copy.deepcopy(doc), public_pem)


# ---------------------------------------------------------------------------
# LDSignature: controls (must pass before AND after a fix)
# ---------------------------------------------------------------------------

def test_ld_honest_activity_verifies(keypair):
    signed = signed_activity(keypair)
    assert verify(signed, keypair[1]) is None


def test_ld_tampered_content_is_rejected(keypair):
    signed = signed_activity(keypair)
    signed["object"]["content"] = "<p>tampered</p>"
    with pytest.raises(VerificationError):
        verify(signed, keypair[1])


def test_ld_wrong_key_is_rejected(keypair):
    signed = signed_activity(keypair)
    _, other_pub = RsaKeys.generate_keypair()
    with pytest.raises(VerificationError):
        verify(signed, other_pub)


def test_ld_caret_id_control_is_rejected(keypair):
    # '^' in an id is not whitespace: the statement survives, the hash
    # changes, so this forgery is already rejected today (lab control).
    signed = signed_activity(keypair)
    forged = forged_space_id_activity(signed)
    forged["id"] = forged["id"].replace(" ", "^")
    forged["object"]["id"] = forged["object"]["id"].replace(" ", "^")
    with pytest.raises(VerificationError):
        verify(forged, keypair[1])


def test_forged_graph_equals_signed_graph(keypair):
    # Documents the mechanism: the canonical hash of the forged document
    # is IDENTICAL to the victim's genuine signed activity, which is why
    # the victim's signature verifies the forgery on vulnerable code.
    signed = signed_activity(keypair)
    forged = forged_space_id_activity(signed)
    genuine_doc = {k: v for k, v in signed.items() if k != "signature"}
    forged_doc = {k: v for k, v in forged.items() if k != "signature"}
    assert LDSignature.normalized_hash(forged_doc) == LDSignature.normalized_hash(genuine_doc)


# ---------------------------------------------------------------------------
# LDSignature: the forgeries (must be REJECTED; on vulnerable code these
# tests FAIL because verify_signature accepts the forged documents)
# ---------------------------------------------------------------------------

def test_ld_forged_activity_with_whitespace_ids_is_rejected(keypair):
    signed = signed_activity(keypair)
    forged = forged_space_id_activity(signed)
    with pytest.raises(VerificationError):
        verify(forged, keypair[1])


def test_ld_forged_activity_with_schemeless_ids_is_rejected(keypair):
    signed = signed_activity(keypair)
    forged = forged_schemeless_id_activity(signed)
    with pytest.raises(VerificationError):
        verify(forged, keypair[1])


def test_ld_dropped_subtree_hides_cw_is_rejected(keypair):
    signed = signed_activity(keypair)
    forged = forged_dropped_subtree_activity(signed)
    with pytest.raises(VerificationError):
        verify(forged, keypair[1])


def test_ld_forged_activity_with_internal_space_id_is_rejected(keypair):
    # whitespace anywhere in an id (not just at the ends) makes PyLD silently
    # drop the statements; the fix removes all whitespace from ids, so this
    # forgery is rejected too
    signed = signed_activity(keypair)
    forged = forged_space_id_activity(signed)
    forged["id"] = VICTIM + "/statuses/9 99/activity"
    forged["object"]["id"] = VICTIM + "/statuses/9 99"
    with pytest.raises(VerificationError):
        verify(forged, keypair[1])


def test_ld_content_whitespace_is_preserved(keypair):
    # the fix must normalise only id/@id values, never content strings: an
    # honest document whose content has leading/trailing whitespace must
    # still verify against its signature
    doc = genuine_activity()
    doc["object"]["content"] = "  padded content  "
    doc["signature"] = LDSignature.create_signature(doc, keypair[0], KEY_ID)
    assert verify(doc, keypair[1]) is None


# ---------------------------------------------------------------------------
# LDSignature.verified_document: process only the verified graph (idea 3)
# ---------------------------------------------------------------------------

def _as_list(value):
    return value if isinstance(value, list) else [value]


def _verify_and_rebuild(doc, public_pem):
    """Mirror the routes.py LD-fallback flow: verify, then rebuild."""
    working = copy.deepcopy(doc)
    LDSignature.verify_signature(working, public_pem)  # pops signature, strips ids in place
    return LDSignature.verified_document(working)


def test_verified_document_roundtrip_honest(keypair):
    signed = signed_activity(keypair)
    rebuilt = _verify_and_rebuild(signed, keypair[1])
    assert rebuilt["id"] == ACTIVITY_ID
    assert "Create" in _as_list(rebuilt["type"])
    assert rebuilt["actor"] == VICTIM
    obj = rebuilt["object"]
    assert obj["id"] == OBJECT_ID
    assert obj["content"] == "<p>genuine post by alice</p>"
    assert obj["summary"] == "CW: lab"
    # minimal test context doesn't coerce sensitive to a boolean, so compaction
    # may leave the typed value object; either way it must represent true
    assert obj["sensitive"] is True or obj["sensitive"] == {"@value": "true", "type": "http://www.w3.org/2001/XMLSchema#boolean"}
    # the rebuilt document is exactly the verified graph, so it re-verifies
    rebuilt["signature"] = copy.deepcopy(signed["signature"])
    assert verify(rebuilt, keypair[1]) is None


def test_verified_document_drops_undefined_terms(keypair):
    # an undefined property is silently dropped by expansion, so verification
    # still passes -- but the rebuilt document must not contain the forged data
    signed = signed_activity(keypair)
    signed["xForged"] = {"id": OBJECT_ID, "type": "Note", "content": "FORGED via undefined term"}
    assert verify(signed, keypair[1]) is None  # verification passes: xForged is not in the signed graph
    rebuilt = _verify_and_rebuild(signed, keypair[1])
    assert "xForged" not in rebuilt
    assert "FORGED" not in json.dumps(rebuilt)


def test_verified_document_drops_invalid_iri_node(keypair):
    # a node whose id contains whitespace is dropped by expansion; its content
    # must not survive into the rebuilt document. (In the routes.py flow the id
    # has already been stripped by verify_signature, which makes the document
    # fail verification instead -- see the forgery tests above. This test
    # exercises the rebuild itself, without prior stripping.)
    signed = signed_activity(keypair)
    doc = {k: v for k, v in signed.items() if k != "signature"}
    doc["generator"] = [{"id": OBJECT_ID + "#evil ", "content": "FORGED via invalid IRI"}]
    rebuilt = LDSignature.verified_document(doc)
    assert "FORGED" not in json.dumps(rebuilt)


# ---------------------------------------------------------------------------
# LDSignature: expires support (fix idea 4, part 1)
# ---------------------------------------------------------------------------

def test_ld_signature_with_expires_verifies(keypair):
    # Mastodon >= 4.7 style: the options document carries "expires", and it is
    # part of the hashed options, so the signature must verify
    doc = genuine_activity()
    doc["signature"] = LDSignature.create_signature(doc, keypair[0], KEY_ID, expires="2030-01-01T00:00:00Z")
    assert verify(doc, keypair[1]) is None


def test_ld_expired_signature_is_rejected(keypair):
    doc = genuine_activity()
    doc["signature"] = LDSignature.create_signature(doc, keypair[0], KEY_ID, expires="2020-01-01T00:00:00Z")
    with pytest.raises(VerificationError, match="expired"):
        verify(doc, keypair[1])


def test_ld_expires_is_covered_by_the_signature_hash(keypair):
    # adding "expires" to a signature block that was signed WITHOUT it must
    # break the hash -- otherwise an attacker could extend any old signature
    doc = genuine_activity()
    doc["signature"] = LDSignature.create_signature(doc, keypair[0], KEY_ID)
    doc["signature"]["expires"] = "2030-01-01T00:00:00Z"
    with pytest.raises(VerificationError):
        verify(doc, keypair[1])


def test_ld_forged_activity_with_expires_carrying_signature_is_rejected(keypair):
    # expires support must not reopen the forgery: a forged document carrying
    # the victim's (unexpired) expires-bearing signature is still rejected,
    # because the canonicalisation fixes make the hashes differ
    doc = genuine_activity()
    doc["signature"] = LDSignature.create_signature(doc, keypair[0], KEY_ID, expires="2030-01-01T00:00:00Z")
    forged = forged_space_id_activity(doc)
    with pytest.raises(VerificationError):
        verify(forged, keypair[1])


# ---------------------------------------------------------------------------
# LDSignature.verified_document: root check + shape repair (researcher feedback)
# ---------------------------------------------------------------------------

UNDO_ID = VICTIM + "/activities/undo-1"
ANNOUNCE_ID = VICTIM + "/activities/announce-1"


def signed_undo_activity(keypair):
    """A genuine signed Undo whose object is an embedded Announce (a boost)."""
    doc = {
        "@context": [AS_URL, SEC_V1_URL],
        "id": UNDO_ID,
        "type": "Undo",
        "actor": VICTIM,
        "object": {
            "id": ANNOUNCE_ID,
            "type": "Announce",
            "actor": VICTIM,
            "object": OBJECT_ID,
        },
    }
    doc["signature"] = LDSignature.create_signature(doc, keypair[0], KEY_ID)
    return doc


def test_verified_document_undo_stays_rooted_at_undo(keypair):
    signed = signed_undo_activity(keypair)
    assert verify(signed, keypair[1]) is None
    rebuilt = _verify_and_rebuild(signed, keypair[1])
    assert rebuilt["id"] == UNDO_ID
    assert "Undo" in _as_list(rebuilt["type"])
    assert rebuilt["object"]["id"] == ANNOUNCE_ID
    assert "Announce" in _as_list(rebuilt["object"]["type"])


def test_verified_document_rejects_rerooted_activity(keypair):
    # re-root the signed Undo at the inner Announce: the canonical graph
    # changes, so verification must reject it. (The rebuild's own root guard
    # covers graphs that are re-rooted but still multi-node -- see
    # test_check_graph_root_rejects_multiple_sources.)
    signed = signed_undo_activity(keypair)
    announce = signed["object"]
    rerooted = {
        "@context": [AS_URL, SEC_V1_URL],
        "id": ANNOUNCE_ID,
        "type": announce["type"],
        "actor": announce["actor"],
        "object": announce["object"],
        "signature": copy.deepcopy(signed["signature"]),
    }
    with pytest.raises(VerificationError):
        verify(rerooted, keypair[1])


def test_check_graph_root_rejects_multiple_sources():
    # synthetic verified graphs, no raw JSON needed
    as_actor = AS + "actor"
    single = [
        {"@id": "https://x/a", "@type": ["https://x/T"], as_actor: [{"@id": "https://x/b"}]},
        {"@id": "https://x/b", as_actor: [{"@id": "https://x/a"}]},  # b references a -> a still sole source? no: a has incoming
    ]
    # a -> b edge only: a is the unique source
    tree = [
        {"@id": "https://x/a", as_actor: [{"@id": "https://x/b"}]},
        {"@id": "https://x/b"},
    ]
    LDSignature._check_graph_root({n["@id"]: n for n in tree}, "https://x/a")  # ok
    with pytest.raises(VerificationError):
        LDSignature._check_graph_root({n["@id"]: n for n in tree}, "https://x/b")  # wrong root
    with pytest.raises(VerificationError):
        LDSignature._check_graph_root({n["@id"]: n for n in tree}, "https://x/missing")
    two_sources = tree + [{"@id": "https://x/c"}]
    with pytest.raises(VerificationError):
        LDSignature._check_graph_root({n["@id"]: n for n in two_sources}, "https://x/a")


def test_verified_document_preserves_consumer_shapes(keypair):
    # compaction must not scalarise audience lists, term-ify the Public IRI,
    # or leave "sensitive" as a truthy value object (inbox code tests
    # 'https://...#Public' in to and reads sensitive by truthiness)
    signed = signed_activity(keypair)
    rebuilt = _verify_and_rebuild(signed, keypair[1])
    assert rebuilt["to"] == [AS + "Public"]
    assert rebuilt["cc"] == [VICTIM + "/followers"]
    assert rebuilt["object"]["sensitive"] is True


# ---------------------------------------------------------------------------
# LDSignature: max age on "created" (fix idea 4, part 2): up to 4 days,
# any age when current_app.debug is True
# ---------------------------------------------------------------------------

def _utcnow_in_the_future(monkeypatch, **delta):
    future = datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(**delta)
    monkeypatch.setattr("app.activitypub.signature.utcnow", lambda naive=True: future)


def test_ld_created_within_4_days_verifies(keypair, monkeypatch):
    signed = signed_activity(keypair)
    _utcnow_in_the_future(monkeypatch, days=3)
    assert verify(signed, keypair[1]) is None


def test_ld_created_just_under_4_days_verifies(keypair, monkeypatch):
    # note: created is truncated to whole seconds at signing time, so an
    # exact 4-day boundary is already a hair over -- test just inside it
    signed = signed_activity(keypair)
    _utcnow_in_the_future(monkeypatch, days=3, hours=23)
    assert verify(signed, keypair[1]) is None


def test_ld_created_older_than_4_days_is_rejected(keypair, monkeypatch):
    signed = signed_activity(keypair)
    _utcnow_in_the_future(monkeypatch, days=5)
    with pytest.raises(VerificationError, match="too old"):
        verify(signed, keypair[1])


def test_ld_very_old_created_allowed_in_debug_mode(keypair, monkeypatch):
    from app import cache

    signed = signed_activity(keypair)
    _utcnow_in_the_future(monkeypatch, days=3650)
    debug_app = Flask("debug-mode-test")
    debug_app.debug = True
    debug_app.config["CACHE_TYPE"] = "SimpleCache"
    cache.init_app(debug_app)
    with debug_app.app_context():
        assert verify(signed, keypair[1]) is None


# ---------------------------------------------------------------------------
# HttpSignature: request-signing round trips (the class named in the task;
# these exercise the HTTP-signature path that routes.py tries first)
# ---------------------------------------------------------------------------

def _make_request(body: bytes, headers: dict) -> Request:
    builder = EnvironBuilder(
        method="POST", path="/inbox", data=body,
        content_type="application/activity+json", headers=headers,
    )
    return Request(builder.get_environ())


def _signed_request(keypair, body: dict, key_id=KEY_ID) -> Request:
    body_bytes = json.dumps(body).encode("utf8")
    headers = {
        "Date": http_date(),
        "Digest": HttpSignature.calculate_digest(body_bytes),
        "Content-Type": "application/activity+json",
    }
    signed_header_names = ["(request-target)", "host", "date", "digest", "content-type"]
    cleartext = HttpSignature.headers_from_request(_make_request(body_bytes, headers), signed_header_names)
    private_key = HttpSignature._get_private_key_instance(keypair[0])
    signature = private_key.sign(cleartext.encode("ascii"), padding.PKCS1v15(), hashes.SHA256())
    headers["Signature"] = HttpSignature.compile_signature({
        "keyid": key_id,
        "headers": signed_header_names,
        "signature": signature,
        "algorithm": "rsa-sha256",
    })
    return _make_request(body_bytes, headers)


def test_http_signature_roundtrip(keypair):
    request = _signed_request(keypair, {"type": "Create", "actor": VICTIM})
    assert HttpSignature.verify_request(request, keypair[1]) is True
    HttpSignature.precheck(request)  # digest and date are consistent


def test_http_signature_wrong_key_is_rejected(keypair):
    request = _signed_request(keypair, {"type": "Create", "actor": VICTIM})
    _, other_pub = RsaKeys.generate_keypair()
    with pytest.raises(VerificationError):
        HttpSignature.verify_request(request, other_pub)


def test_http_signature_tampered_body_is_rejected(keypair):
    request = _signed_request(keypair, {"type": "Create", "content": "original"})
    tampered_body = json.dumps({"type": "Create", "content": "tampered"}).encode("utf8")
    tampered = _make_request(tampered_body, dict(request.headers))
    with pytest.raises(VerificationFormatError):
        HttpSignature.precheck(tampered)  # digest no longer matches the body
