"""
Security tests for Announce-wrapped activity forgery (see ap_vuln/details.txt).

A remote attacker with any ActivityPub Person can HTTP-sign an Announce whose
inner activity claims any actor.  Only the outer signature is verified, so
process_inbox_request() must not let an arbitrary outer actor vouch for the
inner activity's claimed actor, and must not let an inner actor canonicalize
to a LOCAL user (uppercase host, {"id": ...} dict, or bare-name spelling).

Harness: same approach as test_announce.py - SQLite app from tests/conftest.py,
the network boundary mocked at the app.activitypub.routes module level.  Here
the actor lookup is backed by real database rows (so is_local(), is_moderator()
and is_instance_admin() behave as in production) and forged Announce payloads
are synthesized in-test.

Run from the repo root:

    PYTHONPATH=. pytest tests/activitypub/test_announce_security.py -v
"""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app import db
from app.models import (User, Community, Feed, Blocklist, Instance, InstanceRole,
                        CommunityMember, Post, ActivityPubLog)
from app.activitypub import routes as ap_routes

REPO_ROOT = Path(__file__).resolve().parent.parent.parent

ATTACKER = 'https://evil.test/u/eve'
NEWS = 'https://lemmy.world/c/news'
MOVIES = 'https://piefed.social/c/movies'
ALICE = 'https://lemmy.world/u/alice'
BOB = 'https://lemmy.world/u/bob'
ADMIN = 'https://lemmy.world/u/admin'
CAROL = 'https://localhost/u/carol'
ALICE_POST = 'https://lemmy.world/post/2'


def forged_announce(inner, announce_id, outer=ATTACKER):
    """Wrap an inner activity in an Announce signed (in production) by `outer`."""
    return {
        '@context': ['https://www.w3.org/ns/activitystreams'],
        'id': announce_id,
        'type': 'Announce',
        'actor': outer,
        'to': ['https://www.w3.org/ns/activitystreams#Public'],
        'object': inner,
    }


def make_create(actor, post_id, announce_id):
    return {
        'id': announce_id + '/create',
        'type': 'Create',
        'actor': actor,
        'audience': NEWS,
        'object': {
            'id': post_id,
            'type': 'Page',
            'attributedTo': actor,
            'audience': NEWS,
            'name': 'forged post',
            'content': 'forged content',
        },
    }


def make_update(actor, post_id, announce_id):
    create = make_create(actor, post_id, announce_id)
    create['type'] = 'Update'
    return create


def make_like(actor, object_id, announce_id):
    return {
        'id': announce_id + '/like',
        'type': 'Like',
        'actor': actor,
        'object': object_id,
    }


def make_block(actor, blocked, target, announce_id, remove_data=True):
    return {
        'id': announce_id + '/block',
        'type': 'Block',
        'actor': actor,
        'object': blocked,
        'target': target,
        'removeData': remove_data,
        'summary': 'spam',
    }


@pytest.fixture(scope='module')
def world(app):
    """Persist the actors used by these tests so DB-backed lookups and the real
    model methods (is_local, is_moderator, is_instance_admin) behave as in prod."""
    with app.app_context():
        lemmy = Instance(domain='lemmy.world')
        evil = Instance(domain='evil.test')
        db.session.add_all([lemmy, evil])
        db.session.flush()

        def user(name, url, instance_id):
            u = User(user_name=name, ap_id=url, ap_profile_id=url.lower(),
                     ap_domain=url.split('/')[2], instance_id=instance_id,
                     banned=False, verified=True)
            db.session.add(u)
            return u

        rimu = user('rimu', 'https://s.rimu.geek.nz/users/rimu', evil.id)  # Mastodon booster
        eve = user('eve', ATTACKER, evil.id)
        alice = user('alice', ALICE, lemmy.id)
        bob = user('bob', BOB, lemmy.id)
        admin = user('admin', ADMIN, lemmy.id)
        carol = user('carol', CAROL, 1)          # local (SERVER_NAME = 'localhost')
        db.session.flush()

        def community(name, url, instance_id):
            c = Community(name=name, ap_id=url, ap_profile_id=url.lower(),
                          ap_domain=url.split('/')[2], instance_id=instance_id,
                          local_only=False)
            db.session.add(c)
            return c

        news = community('news', NEWS, lemmy.id)
        movies = community('movies', MOVIES, 1)  # pretend piefed.social is local-ish remote; id only matters
        db.session.flush()
        db.session.add(CommunityMember(user_id=admin.id, community_id=news.id, is_moderator=True))
        db.session.add(InstanceRole(instance_id=lemmy.id, user_id=admin.id, role='admin'))
        db.session.add(Post(user_id=alice.id, community_id=news.id, instance_id=lemmy.id,
                            ap_id=ALICE_POST, title='alice genuine post', body='genuine'))
        db.session.commit()
        return SimpleNamespace(eve=eve, alice=alice, bob=bob, admin=admin, carol=carol,
                               news=news, movies=movies, lemmy=lemmy)


@pytest.fixture
def inbox(app, world):
    """process_inbox_request() with the network boundary mocked.

    find_actor_or_create_cached is backed by the test database (with the same
    canonicalization as production: dict unwrapping, lowercasing, bare local names),
    and the privileged handlers are mocked so tests can see whether a forged
    activity reached them."""
    server = app.config['SERVER_NAME']

    def fake_find_actor_or_create_cached(actor, create_if_not_found=True, community_only=False, feed_only=False):
        if isinstance(actor, dict):
            actor = actor.get('id')
        if not isinstance(actor, str):
            return None
        url = actor.strip()
        if url and '/' not in url:  # bare local user name, e.g. 'carol'
            url = f'https://{server}/u/{url}'
        url = url.lower()
        if community_only:
            return db.session.query(Community).filter_by(ap_profile_id=url).first()
        if feed_only:
            return db.session.query(Feed).filter_by(ap_profile_id=url).first()
        for model in (Community, Feed, User, Blocklist):
            obj = db.session.query(model).filter_by(ap_profile_id=url).first()
            if obj:
                return obj
        return None

    with app.app_context(), \
            patch.object(ap_routes, 'find_actor_or_create_cached', side_effect=fake_find_actor_or_create_cached), \
            patch.object(ap_routes, 'process_new_content') as process_new_content, \
            patch.object(ap_routes, 'process_upvote') as process_upvote, \
            patch.object(ap_routes, 'process_downvote') as process_downvote, \
            patch.object(ap_routes, 'resolve_remote_post') as resolve_remote_post, \
            patch.object(ap_routes, 'process_microblog_announce') as process_microblog_announce, \
            patch.object(ap_routes, 'send_post_request'), \
            patch.object(ap_routes, 'ban_user') as ban_user, \
            patch.object(ap_routes, 'unban_user') as unban_user, \
            patch.object(ap_routes, 'add_to_modlog') as add_to_modlog, \
            patch.object(ap_routes, 'community_ban_remove_data') as community_ban_remove_data, \
            patch.object(ap_routes, 'site_ban_remove_data') as site_ban_remove_data, \
            patch.object(ap_routes, 'delete_post_or_comment') as delete_post_or_comment:
        yield SimpleNamespace(
            process_new_content=process_new_content,
            process_upvote=process_upvote,
            process_downvote=process_downvote,
            resolve_remote_post=resolve_remote_post,
            process_microblog_announce=process_microblog_announce,
            ban_user=ban_user,
            unban_user=unban_user,
            add_to_modlog=add_to_modlog,
            community_ban_remove_data=community_ban_remove_data,
            site_ban_remove_data=site_ban_remove_data,
            delete_post_or_comment=delete_post_or_comment,
        )


def run_inbox(payload):
    ap_routes.process_inbox_request(payload, False)


def ap_log_rows(app, activity_id):
    with app.app_context():
        return db.session.query(ActivityPubLog).filter_by(activity_id=activity_id).all()


def assert_rejected(app, inbox, payload):
    """The secure outcome: no privileged handler ran and a failure was logged."""
    inbox.process_new_content.assert_not_called()
    inbox.process_upvote.assert_not_called()
    inbox.process_downvote.assert_not_called()
    inbox.ban_user.assert_not_called()
    inbox.unban_user.assert_not_called()
    inbox.add_to_modlog.assert_not_called()
    inbox.community_ban_remove_data.assert_not_called()
    inbox.site_ban_remove_data.assert_not_called()
    rows = ap_log_rows(app, payload['id'])
    assert rows, 'expected the rejection to be logged'
    assert all(r.result == 'failure' for r in rows)


# --- Controls: legitimate traffic must keep working (pass before AND after) ---

def test_control_community_announce_create_dispatched(inbox, app):
    payload = forged_announce(make_create(ALICE, 'https://lemmy.world/post/900001',
                                         'https://lemmy.world/a/control-create'), 
                             'https://lemmy.world/announce/control-create', outer=NEWS)
    run_inbox(payload)
    inbox.process_new_content.assert_called_once()
    user, community, store_ap_json, request_json, announced = inbox.process_new_content.call_args.args
    assert user.ap_profile_id == ALICE
    assert community.ap_profile_id == NEWS
    assert announced is True


def test_control_community_announce_like_dispatched(inbox, app):
    payload = forged_announce(make_like(ALICE, ALICE_POST, 'https://lemmy.world/a/control-like'),
                             'https://lemmy.world/announce/control-like', outer=NEWS)
    run_inbox(payload)
    inbox.process_upvote.assert_called_once()
    user, store_ap_json, request_json, announced = inbox.process_upvote.call_args.args
    assert user.ap_profile_id == ALICE
    assert announced is True


def test_control_community_announce_update_same_community_dispatched(inbox, app):
    """Announced Update of content in the announcing community is allowed."""
    payload = forged_announce(make_update(ALICE, ALICE_POST, 'https://lemmy.world/a/control-update'),
                             'https://lemmy.world/announce/control-update', outer=NEWS)
    run_inbox(payload)
    inbox.process_new_content.assert_called_once()
    _, community, _, _, announced = inbox.process_new_content.call_args.args
    assert community.ap_profile_id == NEWS
    assert announced is True


def test_control_person_announce_of_url_object_still_resolved(inbox, app, monkeypatch):
    """Mastodon-style boost whose object is a plain URL: no actor is vouched for
    (the content is fetched from its origin), so a Person outer actor is fine here."""
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    inbox.process_microblog_announce.return_value = MagicMock()  # truthy: resolved
    payload = forged_announce('https://mastodon.social/notes/123', 'https://evil.test/announce/boost-url')
    run_inbox(payload)
    inbox.process_microblog_announce.assert_called_once()
    inbox.process_new_content.assert_not_called()
    inbox.process_upvote.assert_not_called()
    rows = ap_log_rows(app, payload['id'])
    assert len(rows) == 1
    assert rows[0].activity_type == 'Announce'
    assert rows[0].result == 'success'


def test_control_mastodon_boost_announce_still_resolved(inbox, app, monkeypatch):
    """A real Mastodon boost (testing_data/announces/announce-mastodon-boost.json):
    outer actor is a Person but object is a URL string, so no inner actor is
    vouched for - the status is fetched from its origin and still processed."""
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    inbox.process_microblog_announce.return_value = MagicMock()  # truthy: resolved
    path = REPO_ROOT / 'testing_data' / 'announces' / 'announce-mastodon-boost.json'
    with open(path) as f:
        payload = json.load(f)
    assert isinstance(payload['object'], str)  # Mastodon boosts reference the status by URL
    run_inbox(payload)
    inbox.process_microblog_announce.assert_called_once()
    inbox.process_new_content.assert_not_called()
    inbox.process_upvote.assert_not_called()
    rows = ap_log_rows(app, payload['id'])
    assert len(rows) == 1
    assert rows[0].activity_type == 'Announce'
    assert rows[0].result == 'success'


def test_control_announced_delete_from_other_community_still_rejected(inbox, app, monkeypatch):
    """Existing guard (announced Delete must come from the content's own community)."""
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    inner = {'id': 'https://lemmy.world/a/control-delete', 'type': 'Delete',
             'actor': ALICE, 'object': ALICE_POST}
    payload = forged_announce(inner, 'https://piefed.social/announce/control-delete', outer=MOVIES)
    run_inbox(payload)
    inbox.delete_post_or_comment.assert_not_called()
    rows = ap_log_rows(app, payload['id'])
    assert len(rows) == 1
    assert rows[0].activity_type == 'Delete'
    assert rows[0].result == 'failure'
    assert 'different community' in rows[0].exception_message


# --- Security tests: forged Announce must be rejected (FAIL on vulnerable code) ---

def test_person_outer_actor_cannot_announce_create(inbox, app, monkeypatch):
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    payload = forged_announce(make_create(ALICE, 'https://lemmy.world/post/900002',
                                          'https://evil.test/a/create'),
                             'https://evil.test/announce/create')
    run_inbox(payload)
    assert_rejected(app, inbox, payload)


def test_person_outer_actor_cannot_announce_update(inbox, app, monkeypatch):
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    payload = forged_announce(make_update(ALICE, ALICE_POST, 'https://evil.test/a/update'),
                             'https://evil.test/announce/update')
    run_inbox(payload)
    assert_rejected(app, inbox, payload)


def test_person_outer_actor_cannot_announce_like(inbox, app, monkeypatch):
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    payload = forged_announce(make_like(ALICE, ALICE_POST, 'https://evil.test/a/like'),
                             'https://evil.test/announce/like')
    run_inbox(payload)
    assert_rejected(app, inbox, payload)


def test_person_outer_actor_cannot_announce_community_ban(inbox, app, monkeypatch):
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    payload = forged_announce(make_block(ADMIN, BOB, NEWS, 'https://evil.test/a/block'),
                             'https://evil.test/announce/block')
    run_inbox(payload)
    assert_rejected(app, inbox, payload)


def test_announced_site_ban_is_refused(inbox, app, monkeypatch):
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    payload = forged_announce(make_block(ADMIN, ALICE, 'https://lemmy.world/', 'https://evil.test/a/siteban'),
                             'https://evil.test/announce/siteban')
    run_inbox(payload)
    assert_rejected(app, inbox, payload)
    with app.app_context():
        alice = db.session.query(User).filter_by(ap_profile_id=ALICE).one()
        assert alice.banned in (False, None)


@pytest.mark.parametrize('inner_actor', [
    'https://LOCALHOST/u/carol',                 # uppercase host
    {'id': 'https://localhost/u/carol'},        # dict form
    'carol',                                     # bare local name
])
def test_local_inner_actor_spellings_rejected(inbox, app, monkeypatch, inner_actor):
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    payload = forged_announce(make_update(inner_actor, 'https://localhost/post/1',
                                          'https://evil.test/a/local'),
                             f'https://evil.test/announce/local-{json.dumps(inner_actor)[:20]}')
    run_inbox(payload)
    assert_rejected(app, inbox, payload)


def test_announced_create_must_name_announcing_community(inbox, app, monkeypatch):
    """A community may not Announce creation of content in a different community."""
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    payload = forged_announce(make_create(ALICE, 'https://lemmy.world/post/900003',
                                          'https://piefed.social/a/create'),
                             'https://piefed.social/announce/create', outer=MOVIES)
    run_inbox(payload)
    assert_rejected(app, inbox, payload)


def test_announced_update_of_other_community_content_rejected(inbox, app, monkeypatch):
    """Announced edit of a post that lives in another community is rejected."""
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    payload = forged_announce(make_update(ALICE, ALICE_POST, 'https://piefed.social/a/update'),
                             'https://piefed.social/announce/update', outer=MOVIES)
    run_inbox(payload)
    assert_rejected(app, inbox, payload)


def test_announced_like_of_other_community_content_rejected(inbox, app, monkeypatch):
    """Announced vote on content in another community is rejected."""
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    payload = forged_announce(make_like(ALICE, ALICE_POST, 'https://piefed.social/a/like'),
                             'https://piefed.social/announce/like', outer=MOVIES)
    run_inbox(payload)
    assert_rejected(app, inbox, payload)


def test_announced_like_as_local_user_dict_actor_rejected(inbox, app, monkeypatch):
    monkeypatch.setitem(app.config, 'LOG_ACTIVITYPUB_TO_DB', True)
    payload = forged_announce(make_like({'id': CAROL}, ALICE_POST, 'https://lemmy.world/a/like-local'),
                             'https://lemmy.world/announce/like-local', outer=NEWS)
    run_inbox(payload)
    # the Like must not be recorded as the local user carol
    for call in inbox.process_upvote.call_args_list:
        user = call.args[0]
        assert not user.is_local(), 'vote recorded as a local user via forged Announce'
    rows = ap_log_rows(app, payload['id'])
    assert rows and all(r.result == 'failure' for r in rows)
