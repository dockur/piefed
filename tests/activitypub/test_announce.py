"""
Tests for ActivityPub inbox ingestion of Announce activities.

testing_data/announces/*.json are real Announce activities that piefed/lemmy
servers send to follower instances: the original activity is wrapped in an
Announce, with the original in the 'object' property.  Each sample is fed to
process_inbox_request() and the tests assert that it is unwrapped and routed
to the right handler (process_new_content / process_upvote / resolve_remote_post)
with the right community, user and announced flag.

Only the network-facing boundary is mocked: find_actor_or_create_cached (which
would fetch remote actors over HTTP) is replaced with in-memory actors, and the
deep content handlers are replaced with mocks.  Everything in between - actor
classification, Announce unwrapping, list/OrderedCollection fan-out, logging -
runs for real against the SQLite test database.  ActivityPubLog rows are
asserted for the accept/reject paths.

Run from the repo root:

    PYTHONPATH=. pytest tests/activitypub/test_announce.py -v
"""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app import db
from app.models import User, Community, Feed, ActivityPubLog
from app.activitypub import routes as ap_routes

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
ANNOUNCES = REPO_ROOT / 'testing_data' / 'announces'

SAMPLE_FILES = [
    'announce-create-post.json',
    'announce-create-post-reply.json',
    'announce-create-post-reply2.json',
    'announce-update-post.json',
    'announce-upvote-by-local-user.json',
]


def load_announce(name):
    # strict=False: the captured samples contain raw control characters inside
    # JSON strings, which strict parsers reject
    with open(ANNOUNCES / name) as f:
        return json.loads(f.read(), strict=False)


def make_remote_community(url):
    c = Community(name=url.rstrip('/').rsplit('/', 1)[-1], ap_id=url, ap_profile_id=url.lower(),
                  ap_domain=url.split('/')[2], instance_id=1, local_only=False)
    return c


def make_remote_user(url):
    return User(user_name=url.rstrip('/').rsplit('/', 1)[-1], ap_id=url, ap_profile_id=url.lower(),
                ap_domain=url.split('/')[2], instance_id=1, banned=False, verified=True)


# Actor URLs appearing in the sample files, mapped to in-memory model instances
# so isinstance() checks in process_inbox_request() behave as they would with
# real database rows.
KNOWN_ACTORS = {
    'https://piefed.social/c/television': make_remote_community('https://piefed.social/c/television'),
    'https://piefed.social/c/movies': make_remote_community('https://piefed.social/c/movies'),
    'https://piefed.social/c/vidya': make_remote_community('https://piefed.social/c/vidya'),
    'https://piefed.social/c/epaper': make_remote_community('https://piefed.social/c/epaper'),
    'https://lemmy.today/u/sanitation': make_remote_user('https://lemmy.today/u/sanitation'),
    'https://lemmy.world/u/metermatic26': make_remote_user('https://lemmy.world/u/metermatic26'),
    'https://piefed.blahaj.zone/u/ada': make_remote_user('https://piefed.blahaj.zone/u/ada'),
    'https://piefed.social/u/misk': make_remote_user('https://piefed.social/u/misk'),
    'https://piefed.social/u/artyom': make_remote_user('https://piefed.social/u/artyom'),
}


@pytest.fixture
def inbox(app):
    """Run process_inbox_request() with the network boundary mocked.

    Yields a namespace with the mocked handlers and the actor registry (mutable,
    so tests can e.g. ban a user)."""
    actors = {url.lower(): actor for url, actor in KNOWN_ACTORS.items()}

    def fake_find_actor_or_create_cached(actor, create_if_not_found=True, community_only=False, feed_only=False):
        if isinstance(actor, dict):
            actor = actor['id']
        obj = actors.get(actor.strip().lower())
        if obj is None:
            return None
        if community_only and not isinstance(obj, Community):
            return None
        if feed_only and not isinstance(obj, Feed):
            return None
        return obj

    with app.app_context(), \
            patch.object(ap_routes, 'find_actor_or_create_cached', side_effect=fake_find_actor_or_create_cached), \
            patch.object(ap_routes, 'process_new_content') as process_new_content, \
            patch.object(ap_routes, 'process_upvote') as process_upvote, \
            patch.object(ap_routes, 'resolve_remote_post') as resolve_remote_post, \
            patch.object(ap_routes, 'process_microblog_announce') as process_microblog_announce, \
            patch.object(ap_routes, 'send_post_request'):
        yield SimpleNamespace(
            actors=actors,
            process_new_content=process_new_content,
            process_upvote=process_upvote,
            resolve_remote_post=resolve_remote_post,
            process_microblog_announce=process_microblog_announce,
        )


def run_inbox(payload):
    """Feed one activity through the inbox processor (synchronously)."""
    ap_routes.process_inbox_request(payload, False)


def ap_log_rows(app, activity_id):
    with app.app_context():
        return db.session.query(ActivityPubLog).filter_by(activity_id=activity_id).all()


def test_samples_are_announce_activities():
    """Sanity check on the test data itself: every sample is a well-formed Announce."""
    for name in SAMPLE_FILES:
        payload = load_announce(name)
        assert payload['type'] == 'Announce', name
        assert payload['id'] and payload['actor'] and 'object' in payload, name


def test_announce_create_post(inbox, app):
    """Announce(Create(Page)) from the community is unwrapped and routed to process_new_content."""
    payload = load_announce('announce-create-post.json')
    run_inbox(payload)

    inbox.process_new_content.assert_called_once()
    user, community, store_ap_json, request_json, announced = inbox.process_new_content.call_args.args
    assert user.ap_profile_id == 'https://lemmy.today/u/sanitation'
    assert community.ap_profile_id == 'https://piefed.social/c/television'
    assert store_ap_json is False
    assert announced is True
    # the handler gets the original Announce, not just the inner Create
    assert request_json['type'] == 'Announce'
    assert request_json['object']['object']['type'] == 'Page'


@pytest.mark.parametrize('name', ['announce-create-post-reply.json', 'announce-create-post-reply2.json'])
def test_announce_create_reply(inbox, app, name):
    """Announce(Create(Note with inReplyTo)) is routed to process_new_content as an announced reply."""
    payload = load_announce(name)
    run_inbox(payload)

    inbox.process_new_content.assert_called_once()
    user, community, store_ap_json, request_json, announced = inbox.process_new_content.call_args.args
    assert announced is True
    inner_object = request_json['object']['object']
    assert inner_object['type'] == 'Note'
    assert 'inReplyTo' in inner_object
    assert user.ap_profile_id == request_json['object']['actor'].lower()


def test_announce_update_post(inbox, app):
    """Announce(Update(Page)) is routed to process_new_content (Update shares the Create path)."""
    payload = load_announce('announce-update-post.json')
    run_inbox(payload)

    inbox.process_new_content.assert_called_once()
    user, community, store_ap_json, request_json, announced = inbox.process_new_content.call_args.args
    assert announced is True
    assert user.ap_profile_id == 'https://piefed.social/u/misk'
    assert community.ap_profile_id == 'https://piefed.social/c/vidya'
    assert request_json['object']['type'] == 'Update'


def test_announce_like_list_fans_out(inbox, app):
    """An Announce whose object is a list of Likes is split into one Announce per Like."""
    payload = load_announce('announce-upvote-by-local-user.json')
    assert isinstance(payload['object'], list) and len(payload['object']) == 2
    run_inbox(payload)

    assert inbox.process_upvote.call_count == 2
    assert inbox.process_new_content.call_count == 0
    seen_objects = set()
    for call in inbox.process_upvote.call_args_list:
        user, store_ap_json, request_json, announced = call.args
        assert user.ap_profile_id == 'https://piefed.social/u/artyom'
        assert announced is True
        assert request_json['type'] == 'Announce'
        assert request_json['object']['type'] == 'Like'
        seen_objects.add(request_json['object']['object'])
    # both Likes from the original list were processed
    assert seen_objects == {obj['object'] for obj in payload['object']}


def test_announce_ordered_collection_fans_out(inbox, app):
    """An Announce wrapping an OrderedCollection is split the same way as a list."""
    payload = load_announce('announce-upvote-by-local-user.json')
    wrapped = dict(payload)
    wrapped['object'] = {'type': 'OrderedCollection', 'orderedItems': payload['object']}
    run_inbox(wrapped)

    assert inbox.process_upvote.call_count == 2


def test_announce_of_local_content_is_ignored(inbox, app, monkeypatch):
    """An Announce pointing at our own content (object is a local URL) is a duplicate and ignored."""
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    payload = load_announce('announce-create-post.json')
    payload['id'] += '-local-object'
    payload['object'] = 'https://localhost/post/12345'  # SERVER_NAME is 'localhost' in the test config
    run_inbox(payload)

    inbox.process_new_content.assert_not_called()
    inbox.process_upvote.assert_not_called()
    rows = ap_log_rows(app, payload['id'])
    assert len(rows) == 1
    assert rows[0].activity_type == 'Duplicate'
    assert rows[0].result == 'ignored'


def test_announce_with_remote_object_url_resolves_post(inbox, app, monkeypatch):
    """An Announce whose object is a remote URL string resolves it via resolve_remote_post."""
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    inbox.resolve_remote_post.return_value = MagicMock()  # truthy: post resolved
    payload = load_announce('announce-create-post.json')
    payload['id'] += '-remote-object'
    payload['object'] = 'https://lemmy.world/post/64854679'
    run_inbox(payload)

    inbox.resolve_remote_post.assert_called_once()
    url, community, announce_id, store_ap_json = inbox.resolve_remote_post.call_args.args
    assert url == 'https://lemmy.world/post/64854679'
    assert community.ap_profile_id == 'https://piefed.social/c/television'
    assert announce_id == payload['id']
    rows = ap_log_rows(app, payload['id'])
    assert len(rows) == 1
    assert rows[0].activity_type == 'Announce'
    assert rows[0].result == 'success'


def test_announce_from_unknown_actor_is_rejected(inbox, app, monkeypatch):
    """An Announce from an actor that is not a known user/feed/community fails and logs it."""
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    payload = load_announce('announce-create-post.json')
    payload['id'] += '-unknown-actor'
    payload['actor'] = 'https://unknown.example/c/nope'
    run_inbox(payload)

    inbox.process_new_content.assert_not_called()
    inbox.process_upvote.assert_not_called()
    rows = ap_log_rows(app, payload['id'])
    assert len(rows) == 1
    assert rows[0].activity_type == 'Announce'
    assert rows[0].result == 'failure'
    assert 'not a user, feed or a community' in rows[0].exception_message


def test_announce_with_banned_inner_user_is_rejected(inbox, app, monkeypatch):
    """The inner activity's actor is resolved and checked: a banned user's Announce is refused."""
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    inbox.actors['https://lemmy.today/u/sanitation'].banned = True
    payload = load_announce('announce-create-post.json')
    payload['id'] += '-banned-user'
    run_inbox(payload)

    inbox.process_new_content.assert_not_called()
    rows = ap_log_rows(app, payload['id'])
    assert len(rows) == 1
    assert rows[0].activity_type == 'Announce'
    assert rows[0].result == 'failure'
    assert 'banned' in rows[0].exception_message
