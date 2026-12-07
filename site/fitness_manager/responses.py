"""Același context verificat pentru paginile HTML și API-ul React."""
from datetime import date, datetime
from decimal import Decimal

from flask import get_flashed_messages, jsonify, render_template as flask_render_template, request


def serializable(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, dict):
        return {str(serializable(k)): serializable(v) for k, v in value.items()
                if k not in {'parola_hash', 'password', 'password_confirm'}}
    if isinstance(value, (list, tuple)):
        return [serializable(v) for v in value]
    return value


def json_result(data=None, status=200, messages=None):
    return jsonify(data=serializable(data or {}), messages=messages or []), status


def render_template(template, **context):
    if not request.path.startswith('/api/v1/'):
        return flask_render_template(template, **context)
    messages = [{'category': category, 'text': message}
                for category, message in get_flashed_messages(with_categories=True)]
    status = 422 if request.method == 'POST' else 200
    return json_result(context, status, messages)
