"""POST /api/alpha/user/ban accepts an optional expires_at, stored in User.banned_until.

Omitting expires_at (or passing null) keeps the ban permanent (banned_until stays null).
A past expires_at is rejected. Unbanning clears banned_until.
"""
from datetime import datetime, timedelta
from unittest.mock import patch

from app.models import User


def _ban(client, auth_headers, person_id, expires_at=None):
    payload = {'person_id': person_id, 'ban_ip_address': False,
               'purge_content': False, 'reason': 'spam'}
    if expires_at is not None:
        payload['expires_at'] = expires_at
    with patch('app.shared.user.task_selector'):
        return client.post('/api/alpha/user/ban', json=payload, headers=auth_headers)


def _banned_until(app, person_id):
    with app.app_context():
        return User.query.get(person_id).banned_until


def test_ban_with_expires_at_sets_banned_until(client, app, auth_headers, make_user):
    from app.api.alpha.schema import parse_datetime_string
    target = make_user()
    expires = (datetime.now() + timedelta(days=7)).isoformat(timespec='microseconds') + 'Z'
    r = _ban(client, auth_headers, target, expires_at=expires)
    assert r.status_code == 200, r.get_json()
    banned_until = _banned_until(app, target)
    assert banned_until is not None
    assert banned_until == parse_datetime_string(expires)


def test_ban_without_expires_at_is_permanent(client, app, auth_headers, make_user):
    target = make_user()
    r = _ban(client, auth_headers, target)
    assert r.status_code == 200, r.get_json()
    assert _banned_until(app, target) is None


def test_ban_with_null_expires_at_is_permanent(client, app, auth_headers, make_user):
    target = make_user()
    r = _ban(client, auth_headers, target, expires_at=None)
    # expires_at=None means the key is omitted; send explicit null instead
    with patch('app.shared.user.task_selector'):
        r = client.post('/api/alpha/user/ban',
                        json={'person_id': target, 'ban_ip_address': False,
                              'purge_content': False, 'reason': 'spam', 'expires_at': None},
                        headers=auth_headers)
    assert r.status_code == 200, r.get_json()
    assert _banned_until(app, target) is None


def test_ban_with_past_expires_at_rejected(client, app, auth_headers, make_user):
    target = make_user()
    past = (datetime.now() - timedelta(days=1)).isoformat(timespec='microseconds') + 'Z'
    r = _ban(client, auth_headers, target, expires_at=past)
    assert r.status_code != 200
    assert _banned_until(app, target) is None


def test_unban_clears_banned_until(client, app, auth_headers, make_user):
    target = make_user()
    expires = (datetime.now() + timedelta(days=7)).isoformat(timespec='microseconds') + 'Z'
    assert _ban(client, auth_headers, target, expires_at=expires).status_code == 200
    assert _banned_until(app, target) is not None
    with patch('app.shared.user.task_selector'):
        r = client.post('/api/alpha/user/unban', json={'person_id': target}, headers=auth_headers)
    assert r.status_code == 200, r.get_json()
    with app.app_context():
        user = User.query.get(target)
        assert user.banned is False
        assert user.banned_until is None
