from datetime import datetime
from urllib.parse import urlsplit

from flask import redirect, url_for, flash, request, make_response, session
from markupsafe import Markup
from flask_babel import _
from flask_login import login_user
from sqlalchemy import func

from app import db, cache
from app.auth.util import get_country
from app.constants import *
from app.ldap_utils import sync_user_to_ldap
from app.models import IpBan, User, utcnow
from app.utils import ip_address, user_ip_banned, user_cookie_banned, banned_ip_addresses


# function can be shared between WEB and API (only API calls it for now)
def log_user_in(input, src):
    ip = ip_address()
    country = get_country(ip)
    if src == SRC_WEB:
        username = input.user_name.data.lower().strip()
        password = input.password.data.strip()
        user = db.session.query(User).filter_by(user_name=username, ap_id=None).first()
    elif src == SRC_API:
        username = input['username'].lower().strip()
        password = input['password'].strip()
        
        user = db.session.query(User).filter(func.lower(User.user_name) == func.lower(username)).filter_by(ap_id=None).first()

        if not user:
            # user is None if no match was found
            user = db.session.query(User).filter(func.lower(User.email) == func.lower(username)).filter_by(ap_id=None).first()

        if not user:
            # No match for username or email was found
            raise Exception('incorrect_login')
    else:
        return None

    if src == SRC_WEB:
        if user is None or user.deleted:
            flash(_('No account exists with that user name.'), 'error')
            return redirect(url_for('auth.login'))

    if not user.check_password(password):
        if src == SRC_WEB:
            if user.password_hash is None:
                message = Markup(_('Invalid password. Please <a href="/auth/reset_password_request">reset your password</a>.'))
                flash(message, 'error')
                return redirect(url_for('auth.login'))
            flash(_('Invalid password'))
            return redirect(url_for('auth.login'))
        elif src == SRC_API:
            raise Exception('incorrect_login')

    if user.id != 1 and (user.banned or user_ip_banned() or user_cookie_banned()):
        # Detect if a banned user tried to log in from a new IP address
        if user.banned and not user_ip_banned():
            # If so, ban their new IP address as well
            new_ip_ban = IpBan(ip_address=ip_address(), notes=user.user_name + ' used new IP address')
            db.session.add(new_ip_ban)
            db.session.commit()
            cache.delete_memoized(banned_ip_addresses)

            if src == SRC_WEB:
                flash(_('You have been banned.'), 'error')

                response = make_response(redirect(url_for('auth.login')))

                # Set a cookie so we have another way to track banned people
                response.set_cookie('sesion', '17489047567495', expires=datetime(year=2099, month=12, day=30))
                return response

        if src == SRC_API and user.banned:
            raise Exception('site_ban')

    if src == SRC_API:
        if user.deleted:
            raise Exception('deleted')
        if user.verified is False:
            raise Exception('email_not_verified')
        if user.waiting_for_approval():
            raise Exception('registration_application_is_pending')

    if src == SRC_WEB:
        if user.waiting_for_approval():
            return redirect(url_for('auth.please_wait'))
        login_user(user, remember=True)
        session['ui_language'] = user.interface_language

    user.last_seen = utcnow()
    user.ip_address = ip
    user.ip_address_country = country
    db.session.commit()

    try:
        sync_user_to_ldap(user.user_name, user.email, password.strip())
    except Exception:
        ...

    if src == SRC_WEB:
        next_page = request.args.get('next')
        if not next_page or urlsplit(next_page).netloc != '':
            if len(user.communities()) == 0:
                next_page = url_for('auth.filter_selection')
            else:
                next_page = url_for('main.index')
        response = make_response(redirect(next_page))
        if input.low_bandwidth_mode.data:
            response.set_cookie('low_bandwidth', '1', expires=datetime(year=2099, month=12, day=30))
        else:
            response.set_cookie('low_bandwidth', '0', expires=datetime(year=2099, month=12, day=30))
        return response
    elif src == SRC_API:
        login_json = {'jwt': user.encode_jwt_token()}
        return login_json
