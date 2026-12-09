from flask import Blueprint, current_app, jsonify, request
from flask_smorest import Blueprint as ApiBlueprint
from flask_limiter import RateLimitExceeded
from marshmallow import ValidationError
from sqlalchemy.orm.exc import NoResultFound
import sentry_sdk
from werkzeug.exceptions import UnprocessableEntity

# Non-documented routes in swagger UI
bp = Blueprint('api_alpha', __name__)

# Different blueprints to organize different api namespaces
site_bp = ApiBlueprint(
    "Site",
    __name__,
    url_prefix="/api/alpha",
    description="",
)

misc_bp = ApiBlueprint(
    "Misc",
    __name__,
    url_prefix="/api/alpha",
    description="",
)

comm_bp = ApiBlueprint(
    "Community",
    __name__,
    url_prefix="/api/alpha",
    description="",
)

feed_bp = ApiBlueprint(
    "Feed",
    __name__,
    url_prefix="/api/alpha",
    description="",
)

blocklist_bp = ApiBlueprint(
    "Blocklist",
    __name__,
    url_prefix="/api/alpha",
    description="Shared lists of accounts. Subscribing to a blocklist blocks everyone on it, including accounts added later.",
)

topic_bp = ApiBlueprint(
    "Topic",
    __name__,
    url_prefix="/api/alpha",
    description="",
)

user_bp = ApiBlueprint(
    "User",
    __name__,
    url_prefix="/api/alpha",
    description=""
)

reply_bp = ApiBlueprint(
    "Comment",
    __name__,
    url_prefix="/api/alpha",
    description=""
)

post_bp = ApiBlueprint(
    "Post",
    __name__,
    url_prefix="/api/alpha",
    description=""
)

private_message_bp = ApiBlueprint(
    "Private Message",
    __name__,
    url_prefix="/api/alpha",
    description=""
)

upload_bp = ApiBlueprint(
    "Upload",
    __name__,
    url_prefix="/api/alpha",
    description=""
)

admin_bp = ApiBlueprint(
    "Admin",
    __name__,
    url_prefix="/api/alpha",
    description=""
)


# Login/token failure messages clients are expected to match on; these are not
# server bugs, so they are never reported to Sentry
AUTH_ERROR_MESSAGES = ('incorrect_login', 'email_not_verified', 'registration_application_is_pending',
                       'registration_denied', 'site_ban', 'deleted', 'No object found.', 'instance_is_private')


def shared_error_handler(e):
    """Shared error handler for all API blueprints"""
    from app.utils import ApiAuthError
    if isinstance(e, ApiAuthError):
        # missing/invalid/revoked token or unusable account: tell apps to sign in again
        response = {"code": 401, "message": str(e), "status": "Unauthorized"}
        return jsonify(response), 401
    elif isinstance(e, RateLimitExceeded):
        response = {"code": 429, "message": str(e), "status": "Bad Request"}
        return jsonify(response), 429
    elif isinstance(e, NoResultFound):
        response = {"code": 400, "message": str(e), "status": "Not found"}
        return jsonify(response), 400
    elif isinstance(e, BlockingIOError):
        response = {"code": 400, "message": str(e), "status": "Bad credentials"}
        return jsonify(response), 400
    elif isinstance(e, ValidationError):
        # Response schema validation failed - a server-side bug, worth reporting
        current_app.logger.exception("API response validation failed")
        if current_app.config['SENTRY_DSN']:
            sentry_sdk.capture_exception(e)
        response = {"code": 500, "message": "Response validation failed", "status": e.messages}
        return jsonify(response), 500
    elif isinstance(e, UnprocessableEntity):
        # Request validation failed - a client-side bug, not reported to Sentry
        response = {"code": 400, "message": "Validation failed", "status": e.data['messages']}
        return jsonify(response), 400
    else:
        if str(e) not in AUTH_ERROR_MESSAGES:
            current_app.logger.exception("API exception")
            if current_app.config['SENTRY_DSN']:
                sentry_sdk.capture_exception(e)
        response = {"code": 400, "message": str(e), "status": "Bad Request"}
        return jsonify(response), 400


def _get_provided_value(field):
    """Helper function to extract the provided value for a field from request data"""
    try:
        # Check different request data sources
        if request.json and field in request.json:
            return request.json[field]
        elif request.form and field in request.form:
            return request.form[field]
        elif request.args and field in request.args:
            return request.args[field]
        return None
    except Exception:
        return None


# Register the shared error handler for all blueprints
blueprints = [
    site_bp,
    misc_bp,
    comm_bp,
    feed_bp,
    blocklist_bp,
    topic_bp,
    user_bp,
    reply_bp,
    post_bp,
    private_message_bp,
    upload_bp,
    admin_bp,
]
for blueprint in blueprints:
    blueprint.errorhandler(Exception)(shared_error_handler)

from app.api.alpha import routes
