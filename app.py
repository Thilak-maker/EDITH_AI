import hmac
import sqlite3
import time
from functools import wraps

from flask import Flask, jsonify, render_template, request, session

from backend import ai_service, commands, database, language, web_search
from backend.config import Config

app = Flask(__name__)
app.secret_key = Config.SESSION_SECRET
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="None" if Config.CROSS_SITE_COOKIES else "Lax",
    SESSION_COOKIE_SECURE=Config.CROSS_SITE_COOKIES,
)


@app.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin", "")
    if origin and origin in Config.ALLOWED_ORIGINS:
        response.vary.add("Origin")
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "GET,POST,DELETE,OPTIONS"
    return response


@app.route("/api/<path:_subpath>", methods=["OPTIONS"])
def api_preflight(_subpath):
    return ("", 204)

database.init_db()


@app.route("/health", methods=["GET"])
def health():
    try:
        database.health_check()
    except sqlite3.Error:
        app.logger.exception("Health check failed.")
        return jsonify({"ok": False, "status": "unavailable"}), 503
    return jsonify({"ok": True, "status": "ok"})


def _is_authenticated() -> bool:
    if not session.get("authenticated"):
        return False
    last_active = session.get("last_active", 0)
    timeout_seconds = Config.AUTO_LOCK_MINUTES * 60
    if time.time() - last_active > timeout_seconds:
        session.clear()
        return False
    session["last_active"] = time.time()
    return True


def require_auth(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not _is_authenticated():
            return jsonify({"ok": False, "error": "Authentication required", "locked": True}), 401
        return fn(*args, **kwargs)
    return wrapper


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/auth/status", methods=["GET"])
def auth_status():
    authed = _is_authenticated()
    return jsonify({
        "authenticated": authed,
        "config": Config.public_status(),
    })


@app.route("/api/auth/login", methods=["POST"])
def auth_login():
    data = request.get_json(silent=True) or {}
    pin = str(data.get("pin", "")).strip()
    if not pin:
        return jsonify({"ok": False, "error": "Please enter your PIN."}), 400

    # Constant-time comparison so PIN is never leaked via timing
    if hmac.compare_digest(pin, Config.EDITH_PIN):
        session.clear()
        session["authenticated"] = True
        session["last_active"] = time.time()
        return jsonify({
            "ok": True,
            "message": "EDITH unlocked.",
            "config": Config.public_status(),
        })

    return jsonify({"ok": False, "error": "Incorrect PIN. Access denied."}), 401


@app.route("/api/auth/logout", methods=["POST"])
def auth_logout():
    session.clear()
    return jsonify({"ok": True, "message": "EDITH locked and logged out."})


@app.route("/api/chat", methods=["POST"])
@require_auth
def chat():
    data = request.get_json(silent=True) or {}
    user_text = str(data.get("message", "")).strip()
    dry_run = bool(data.get("dry_run", False))
    if not user_text:
        return jsonify({"ok": False, "error": "Message cannot be empty."}), 400

    lang = language.detect_language(user_text)
    user_msg = database.add_message("user", user_text, language=lang)

    # First check safe allowlisted laptop commands
    cmd_result = commands.parse_and_execute(user_text, lang, dry_run=dry_run)
    if cmd_result:
        action_info = cmd_result.get("preview", "")
        bot_msg = database.add_message("assistant", cmd_result["reply"], language=lang, action_info=action_info)
        return jsonify({
            "ok": True,
            "language": lang,
            "user_message": user_msg,
            "reply": bot_msg,
            "action": cmd_result.get("action"),
            "preview": action_info,
            "requires_confirmation": bool(cmd_result.get("requires_confirmation")),
            "source": "local_command",
        })

    # Otherwise use AI conversation backend with history context
    history = database.get_messages(limit=20)
    ai_res = ai_service.generate_reply(history, user_text, lang)
    bot_msg = database.add_message("assistant", ai_res["reply"], language=lang)

    return jsonify({
        "ok": True,
        "language": lang,
        "user_message": user_msg,
        "reply": bot_msg,
        "source": ai_res.get("source"),
        "warning": ai_res.get("warning"),
    })


@app.route("/api/history", methods=["GET"])
@require_auth
def history():
    return jsonify({"ok": True, "messages": database.get_messages(limit=60)})


@app.route("/api/history/clear", methods=["POST"])
@require_auth
def history_clear():
    database.clear_messages()
    return jsonify({"ok": True, "message": "Chat history cleared."})


@app.route("/api/reminders", methods=["GET"])
@require_auth
def list_reminders():
    return jsonify({"ok": True, "reminders": database.get_reminders()})


@app.route("/api/reminders/<int:reminder_id>", methods=["DELETE"])
@require_auth
def remove_reminder(reminder_id: int):
    deleted = database.delete_reminder(reminder_id)
    if not deleted:
        return jsonify({"ok": False, "error": "Reminder not found."}), 404
    return jsonify({"ok": True, "deleted": reminder_id})


@app.route("/api/search", methods=["POST"])
@require_auth
def api_search():
    data = request.get_json(silent=True) or {}
    query = str(data.get("query", "")).strip()
    return jsonify(web_search.search_web(query))


@app.route("/api/settings", methods=["GET", "POST"])
@require_auth
def api_settings():
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        for key in ("voice_name", "voice_rate", "speech_lang", "auto_speak", "auto_lock_minutes"):
            if key in data:
                database.set_setting(key, str(data[key]))
        return jsonify({"ok": True})

    return jsonify({
        "ok": True,
        "settings": {
            "voice_name": database.get_setting("voice_name", ""),
            "voice_rate": database.get_setting("voice_rate", "1.0"),
            "speech_lang": database.get_setting("speech_lang", "en-IN"),
            "auto_speak": database.get_setting("auto_speak", "true"),
            "auto_lock_minutes": database.get_setting("auto_lock_minutes", str(Config.AUTO_LOCK_MINUTES)),
        },
        "config": Config.public_status(),
    })


if __name__ == "__main__":
    print(f"EDITH running at http://{Config.HOST}:{Config.PORT}")
    app.run(host=Config.HOST, port=Config.PORT, debug=Config.DEBUG)
