import os
import re
import subprocess
import urllib.parse
import webbrowser
from datetime import datetime
from typing import Any, Dict, Optional

from backend import database

# Strict allowlist of desktop applications permitted to launch
ALLOWED_APPS = {
    "chrome": {
        "display": "Google Chrome",
        "commands": ["chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe", r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"],
        "url_fallback": "https://www.google.com",
    },
    "notepad": {
        "display": "Notepad",
        "commands": ["notepad.exe"],
    },
    "calculator": {
        "display": "Calculator",
        "commands": ["calc.exe"],
    },
    "youtube": {
        "display": "YouTube",
        "url": "https://www.youtube.com",
    },
}


def _launch_app(app_key: str) -> Dict[str, Any]:
    spec = ALLOWED_APPS.get(app_key)
    if not spec:
        return {"ok": False, "message": "Action is not in the safe allowlist."}

    if "url" in spec:
        webbrowser.open(spec["url"])
        return {"ok": True, "action": f"open_{app_key}", "display": spec["display"], "detail": spec["url"]}

    for cmd in spec.get("commands", []):
        try:
            if os.name == "nt":
                if os.path.isabs(cmd) and not os.path.exists(cmd):
                    continue
                subprocess.Popen([cmd], shell=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return {"ok": True, "action": f"open_{app_key}", "display": spec["display"], "detail": cmd}
            else:
                return {"ok": False, "message": f"Launching {spec['display']} is supported on Windows."}
        except FileNotFoundError:
            continue
        except Exception as exc:
            return {"ok": False, "message": f"Could not open {spec['display']}: {exc}"}

    if "url_fallback" in spec:
        webbrowser.open(spec["url_fallback"])
        return {"ok": True, "action": f"open_{app_key}", "display": spec["display"], "detail": spec["url_fallback"]}

    return {"ok": False, "message": f"{spec['display']} was not found on this laptop."}


def _reply_for_lang(lang: str, en: str, ta: str, tg: str) -> str:
    if lang == "tamil":
        return ta
    if lang == "tanglish":
        return tg
    return en


def parse_and_execute(text: str, lang: str, dry_run: bool = False) -> Optional[Dict[str, Any]]:
    """
    Match user message against the strict allowlisted local command system.
    Never executes arbitrary shell commands from AI text.
    Returns None if the message is a normal conversation rather than a laptop command.
    """
    raw = (text or "").strip()
    lower = raw.lower()

    # 1. Sensitive action safeguard: delete files / system settings
    if any(k in lower for k in ("delete file", "remove file", "format disk", "shutdown", "restart laptop", "uninstall")):
        return {
            "handled": True,
            "requires_confirmation": True,
            "action": "sensitive_blocked",
            "preview": f"Sensitive system action requested: '{raw}'",
            "reply": _reply_for_lang(
                lang,
                "For your safety, EDITH requires explicit manual confirmation before deleting files or changing critical system settings, and will not run arbitrary shell commands automatically.",
                "உங்கள் பாதுகாப்பிற்காக, கோப்புகளை நீக்குவது அல்லது முக்கிய அமைப்புகளை மாற்றுவது போன்ற செயல்களை EDITH தானாக செய்யாது. தயவுசெய்து கைமுறையாக உறுதிப்படுத்தவும்.",
                "Unga safety-kaaga file delete panrathu illa important settings mathura maari sensitive actions-ah EDITH automatic-ah pannadhu. Please manual-ah confirm pannunga.",
            ),
        }

    # 2. Time query
    if any(p in lower for p in ("what time", "time enna", "current time", "ippo time", "நேரம் என்ன", "மணி என்ன")):
        now_time = datetime.now().strftime("%I:%M %p")
        return {
            "handled": True,
            "action": "get_time",
            "preview": f"Read system clock -> {now_time}",
            "reply": _reply_for_lang(
                lang,
                f"The current time is {now_time}.",
                f"தற்போதைய நேரம் {now_time}.",
                f"Ippo time {now_time}.",
            ),
        }

    # 3. Date query
    if any(p in lower for p in ("what date", "today's date", "inniku enna date", "innaiku enna date", "current date", "date enna", "இன்று என்ன தேதி", "தேதி என்ன")):
        now_date = datetime.now().strftime("%A, %d %B %Y")
        return {
            "handled": True,
            "action": "get_date",
            "preview": f"Read system date -> {now_date}",
            "reply": _reply_for_lang(
                lang,
                f"Today is {now_date}.",
                f"இன்று {now_date}.",
                f"Inniku date {now_date}.",
            ),
        }

    # 4. Open YouTube
    if "youtube" in lower and any(v in lower for v in ("open", "pannu", "launch", "start", "திற")):
        if not dry_run:
            res = _launch_app("youtube")
            if not res["ok"]:
                return {"handled": True, "action": "open_youtube", "error": True, "reply": res["message"]}
        return {
            "handled": True,
            "action": "open_youtube",
            "preview": "Opening YouTube (https://www.youtube.com)",
            "reply": _reply_for_lang(
                lang,
                "Opening YouTube in your browser.",
                "உங்கள் உலாவியில் YouTube திறக்கப்படுகிறது.",
                "Browser-la YouTube open panren.",
            ),
        }

    # 5. Open Chrome
    if "chrome" in lower and any(v in lower for v in ("open", "pannu", "launch", "start", "திற")):
        if not dry_run:
            res = _launch_app("chrome")
            if not res["ok"]:
                return {"handled": True, "action": "open_chrome", "error": True, "reply": res["message"]}
        return {
            "handled": True,
            "action": "open_chrome",
            "preview": "Opening Google Chrome (allowlisted app)",
            "reply": _reply_for_lang(
                lang,
                "Opening Google Chrome for you.",
                "உங்களுக்காக Google Chrome திறக்கப்படுகிறது.",
                "Unakaga Google Chrome open panren.",
            ),
        }

    # 6. Open Notepad
    if "notepad" in lower and any(v in lower for v in ("open", "pannu", "launch", "start", "திற")):
        if not dry_run:
            res = _launch_app("notepad")
            if not res["ok"]:
                return {"handled": True, "action": "open_notepad", "error": True, "reply": res["message"]}
        return {
            "handled": True,
            "action": "open_notepad",
            "preview": "Opening Notepad (notepad.exe)",
            "reply": _reply_for_lang(
                lang,
                "Opening Notepad.",
                "Notepad திறக்கப்படுகிறது.",
                "Notepad open panren.",
            ),
        }

    # 7. Open Calculator
    if any(w in lower for w in ("calculator", "calc")) and any(v in lower for v in ("open", "pannu", "launch", "start", "திற")):
        if not dry_run:
            res = _launch_app("calculator")
            if not res["ok"]:
                return {"handled": True, "action": "open_calculator", "error": True, "reply": res["message"]}
        return {
            "handled": True,
            "action": "open_calculator",
            "preview": "Opening Calculator (calc.exe)",
            "reply": _reply_for_lang(
                lang,
                "Opening Calculator on your laptop.",
                "உங்கள் கணினியில் Calculator திறக்கப்படுகிறது.",
                "Un laptop-la Calculator open panren.",
            ),
        }

    # 8. Google search command (e.g., "Google la Python tutorial search pannu")
    google_match = (
        re.search(r"google\s+(?:la|for|on)?\s*(.+?)\s*(?:search\s+pannu|search|thedu|தேடு)", lower)
        or re.search(r"search\s+(?:google\s+for\s+)?(.+)", lower)
    )
    if google_match:
        query = google_match.group(1).strip(" .?!\"'")
        if query and query not in ("google", "la"):
            url = f"https://www.google.com/search?q={urllib.parse.quote_plus(query)}"
            if not dry_run:
                webbrowser.open(url)
            return {
                "handled": True,
                "action": "google_search",
                "preview": f"Opening Google Search for '{query}'",
                "reply": _reply_for_lang(
                    lang,
                    f"Searching Google for '{query}'.",
                    f"Google-இல் '{query}' தேடப்படுகிறது.",
                    f"Google-la '{query}' search panren.",
                ),
            }

    # 9. Reminder creation (e.g., "Enaku oru reminder create pannu: drink water")
    if "reminder" in lower or "remind me" in lower or "நினைவூட்டல்" in lower:
        reminder_text = raw
        if ":" in raw:
            reminder_text = raw.split(":", 1)[1].strip()
        else:
            reminder_text = re.sub(
                r"(enaku|enakku|oru|create|pannu|set|a|add|reminder|remind|me|to|please|போடு|உருவாக்கு)",
                "",
                lower,
                flags=re.IGNORECASE,
            ).strip(" .?!-")
        if not reminder_text:
            reminder_text = "General reminder"
        created = database.add_reminder(reminder_text) if not dry_run else {"text": reminder_text}
        return {
            "handled": True,
            "action": "create_reminder",
            "preview": f"Saving reminder: '{created['text']}'",
            "reminder": created,
            "reply": _reply_for_lang(
                lang,
                f"Got it! Reminder saved: \"{created['text']}\".",
                f"சரி! நினைவூட்டல் சேமிக்கப்பட்டது: \"{created['text']}\".",
                f"Done! Reminder save panniten: \"{created['text']}\".",
            ),
        }

    return None
