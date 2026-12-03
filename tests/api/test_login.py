"""Tests for POST /api/alpha/user/login failure messages and for the status code
of rejected bearer tokens on authenticated endpoints.

Login failures answer 400 with a Lemmy-compatible message so apps can show the
right thing: incorrect_login, email_not_verified,
registration_application_is_pending, site_ban, deleted. A rejected token on any
other endpoint answers 401.
"""
import uuid

import pytest

from app import db
from app.models import IpBan, User, UserRegistration

PASSWORD = 'correct horse battery staple'


@pytest.fixture
def make_login_user(app):
    """Create a local user with a known password; returns (user_id, user_name)."""
    def _make(**kwargs):
        uid = uuid.uuid4().hex[:12]
        kwargs.setdefault('user_name', f'user{uid}')
        kwargs.setdefault('verified', True)
        kwargs.setdefault('instance_id', 1)
        with app.app_context():
            u = User(**kwargs)
            u.set_password(PASSWORD)
            db.session.add(u)
            db.session.commit()
            return u.id, u.user_name
    return _make


def _login(client, username, password=PASSWORD):
    return client.post('/api/alpha/user/login', json={'username': username, 'password': password})


def test_login_success(client, make_login_user):
    _, name = make_login_user()
    r = _login(client, name)
    assert r.status_code == 200
    assert 'jwt' in r.get_json()


def test_login_wrong_password(client, make_login_user):
    _, name = make_login_user()
    r = _login(client, name, password='wrong')
    assert r.status_code == 400
    assert r.get_json()['message'] == 'incorrect_login'


def test_login_unknown_user(client):
    r = _login(client, 'no_such_user_zzz')
    assert r.status_code == 400
    assert r.get_json()['message'] == 'incorrect_login'


def test_login_unverified_email_rejected(client, make_login_user):
    _, name = make_login_user(verified=False)
    r = _login(client, name)
    assert r.status_code == 400
    assert r.get_json()['message'] == 'email_not_verified'


def test_login_pending_application_rejected(client, app, make_login_user):
    user_id, name = make_login_user()
    with app.app_context():
        db.session.add(UserRegistration(user_id=user_id, answer='please', status=0))
        db.session.commit()
    r = _login(client, name)
    assert r.status_code == 400
    assert r.get_json()['message'] == 'registration_application_is_pending'
    # and the token that would have been issued is not: no jwt in the response
    assert 'jwt' not in r.get_json()


def test_login_banned_user_rejected(client, app, make_login_user):
    _, name = make_login_user(banned=True)
    r = _login(client, name)
    assert r.status_code == 400
    assert r.get_json()['message'] == 'site_ban'
    # logging in as a banned user from a new IP records an IpBan for the test IP;
    # remove it so it cannot leak into other tests via user_ip_banned()
    with app.app_context():
        db.session.query(IpBan).filter_by(ip_address='127.0.0.1').delete()
        db.session.commit()


def test_login_deleted_user_rejected(client, make_login_user):
    _, name = make_login_user(deleted=True)
    r = _login(client, name)
    assert r.status_code == 400
    assert r.get_json()['message'] == 'deleted'


def test_missing_token_is_401(client):
    r = client.get('/api/alpha/user/me')
    assert r.status_code == 401
    assert r.get_json()['message'] == 'incorrect_login'


def test_garbage_token_is_401(client):
    r = client.get('/api/alpha/user/me', headers={'Authorization': 'Bearer not.a.token'})
    assert r.status_code == 401
    assert 'incorrect_login' in r.get_json()['message']


def test_malformed_auth_header_is_401(client):
    r = client.get('/api/alpha/user/me', headers={'Authorization': 'Token abc'})
    assert r.status_code == 401
    assert r.get_json()['message'] == 'incorrect_login'


def test_token_of_unverified_user_is_401(client, app, make_login_user, make_auth_headers):
    user_id, _ = make_login_user(verified=False)
    r = client.get('/api/alpha/user/me', headers=make_auth_headers(user_id))
    assert r.status_code == 401
    assert r.get_json()['message'] == 'email_not_verified'


def test_token_of_pending_user_is_401(client, app, make_login_user, make_auth_headers):
    user_id, _ = make_login_user()
    with app.app_context():
        db.session.add(UserRegistration(user_id=user_id, answer='please', status=0))
        db.session.commit()
    r = client.get('/api/alpha/user/me', headers=make_auth_headers(user_id))
    assert r.status_code == 401
    assert r.get_json()['message'] == 'registration_application_is_pending'


def test_token_of_banned_user_is_401(client, make_login_user, make_auth_headers):
    user_id, _ = make_login_user(banned=True)
    r = client.get('/api/alpha/user/me', headers=make_auth_headers(user_id))
    assert r.status_code == 401
    assert r.get_json()['message'] == 'site_ban'
