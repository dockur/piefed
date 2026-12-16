"""Modlog ban entries expose remove_data, matching Lemmy's mod_ban.remove_data.

A ban with purge_content logs a ban_user entry with remove_data=True (previously it only
logged a 'delete_user' row, which the alpha modlog does not expose). Plain bans get
remove_data=False; legacy rows have null.
"""
from unittest.mock import patch


def _ban(client, auth_headers, person_id, purge_content):
    with patch('app.shared.user.task_selector'), \
         patch('app.shared.user.purge_user_then_delete'), \
         patch('app.shared.user.purge_remote_user_then_delete'):
        r = client.post('/api/alpha/user/ban',
                        json={'person_id': person_id, 'ban_ip_address': False,
                              'purge_content': purge_content, 'reason': 'spam'},
                        headers=auth_headers)
    assert r.status_code == 200, r.get_json()


def _modlog_bans(client, auth_headers):
    r = client.get('/api/alpha/modlog', query_string={'type_': 'ModBan'}, headers=auth_headers)
    assert r.status_code == 200
    return r.get_json()['banned']


def test_purge_ban_exposes_remove_data_true(client, app, auth_headers, make_user):
    target = make_user()
    _ban(client, auth_headers, target, purge_content=True)
    entries = [b for b in _modlog_bans(client, auth_headers)
               if b['banned_person'] and b['banned_person']['id'] == target]
    assert len(entries) == 1
    assert entries[0]['mod_ban']['banned'] is True
    assert entries[0]['mod_ban']['remove_data'] is True


def test_plain_ban_exposes_remove_data_false(client, app, auth_headers, make_user):
    target = make_user()
    _ban(client, auth_headers, target, purge_content=False)
    entries = [b for b in _modlog_bans(client, auth_headers)
               if b['banned_person'] and b['banned_person']['id'] == target]
    assert len(entries) == 1
    assert entries[0]['mod_ban']['remove_data'] is False


def test_legacy_entry_remove_data_null(client, app, user_id, auth_headers, make_user):
    """add_to_modlog without remove_data (all pre-existing rows) serialises as null."""
    from app.models import User
    from app.utils import add_to_modlog
    target = make_user()
    with app.app_context():
        actor = User.query.get(user_id)
        add_to_modlog('ban_user', actor=actor, target_user=User.query.get(target), reason='old')
    entries = [b for b in _modlog_bans(client, auth_headers)
               if b['banned_person'] and b['banned_person']['id'] == target]
    assert len(entries) == 1
    assert entries[0]['mod_ban']['remove_data'] is None
