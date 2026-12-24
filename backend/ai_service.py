import json
import urllib.error
import urllib.request
from datetime import datetime
from typing import Any, Dict, List

from backend.config import Config
from backend.language import language_label
from backend.web_search import search_web

SYSTEM_PROMPT = """You are EDITH (Even Dead, I'm The Hero), a smart, friendly, Tony Stark inspired personal AI assistant.
Rules:
1. Always understand Tamil, Tanglish (Tamil written in English letters, including informal spelling mistakes), and English.
2. Always reply in the SAME language the user used (or explicitly requested).
3. Keep answers natural, concise, practical, and helpful — never robotic template replies.
4. Never claim to execute arbitrary shell commands, access passwords, or read private files without permission.
5. Maintain context across the conversation.
"""


def _build_gemini_request(messages: List[Dict[str, str]], lang: str) -> Dict[str, Any]:
    contents = []
    for msg in messages[-16:]:
        role = "user" if msg["role"] == "user" else "model"
        contents.append({"role": role, "parts": [{"text": msg["content"]}]})
    return {
        "system_instruction": {
            "parts": [{"text": SYSTEM_PROMPT + f"\nDetected reply language: {language_label(lang)}."}]
        },
        "contents": contents,
    }


def _call_gemini(messages: List[Dict[str, str]], lang: str) -> str:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{Config.AI_MODEL}:generateContent?key={Config.AI_API_KEY}"
    )
    payload = json.dumps(_build_gemini_request(messages, lang)).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    candidates = data.get("candidates", [])
    if not candidates:
        raise RuntimeError("Empty response from Gemini API.")
    parts = candidates[0].get("content", {}).get("parts", [])
    return "".join(p.get("text", "") for p in parts).strip()


def _call_openai_compatible(messages: List[Dict[str, str]], lang: str) -> str:
    base_url = Config.AI_BASE_URL.rstrip("/") if Config.AI_BASE_URL else "https://api.openai.com/v1"
    url = f"{base_url}/chat/completions"
    formatted = [{"role": "system", "content": SYSTEM_PROMPT + f"\nDetected reply language: {language_label(lang)}."}]
    for msg in messages[-16:]:
        formatted.append({"role": "user" if msg["role"] == "user" else "assistant", "content": msg["content"]})

    payload = json.dumps({"model": Config.AI_MODEL, "messages": formatted}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {Config.AI_API_KEY}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    choices = data.get("choices", [])
    if not choices:
        raise RuntimeError("Empty response from AI API.")
    return choices[0]["message"]["content"].strip()


def _smart_fallback(user_text: str, lang: str, reason: str = "") -> str:
    """Natural, helpful fallback when no API key is configured or internet is down."""
    lower = user_text.lower()
    note = ""
    if reason == "no_key":
        note = "\n\n(Note: Set `AI_API_KEY` in `.env` for full live AI responses.)"
    elif reason == "offline":
        note = "\n\n(Note: AI service is currently unreachable — running in offline mode.)"

    if any(p in lower for p in ("enna panra", "how are you", "epdi iruka", "என்ன பண்ற")):
        if lang == "tanglish":
            return "Naan ready-ah iruken, Boss! Unga laptop tasks, Python doubts, search, reminders ellam help panna waiting. Enna seiyalam?" + note
        if lang == "tamil":
            return "நான் தயாராக இருக்கிறேன்! உங்கள் கணினி பணிகள், கேள்விகள், தேடல் மற்றும் நினைவூட்டல்களுக்கு உதவலாம். என்ன செய்யலாம்?" + note
        return "I'm online and ready to assist you! I can open safe apps, check date/time, save reminders, search the web, and answer questions." + note

    if "python" in lower and any(w in lower for w in ("kathukudu", "learn", "tutorial", "teach", "explain", "கற்றுக்கொடு")):
        if lang == "tanglish":
            return (
                "Super choice! Python start panna 3 simple steps:\n"
                "1. **Variables & Data Types**: `name = 'Thilak'`, `age = 20`\n"
                "2. **Conditions & Loops**: `if age >= 18: print('Adult')`, `for i in range(5): print(i)`\n"
                "3. **Functions**: `def greet(n): return f'Vanakkam {n}'`\n"
                "Practice: Oru simple calculator script ezhuthi paarunga. Doubt irundha kelunga!"
            ) + note
        if lang == "tamil":
            return (
                "அருமையான தேர்வு! Python தொடங்க 3 எளிய படிகள்:\n"
                "1. **Variables**: `name = 'Thilak'`, `age = 20`\n"
                "2. **Conditions & Loops**: `if` மற்றும் `for` சுழல்கள்\n"
                "3. **Functions**: `def greet(n): return f'வணக்கம் {n}'`\n"
                "முதலில் ஒரு எளிய calculator நிரல் எழுதிப் பயிற்சி செய்யுங்கள்."
            ) + note
        return (
            "Great choice! Here's a quick Python starter:\n"
            "1. **Variables**: `name = 'EDITH'`, `level = 1`\n"
            "2. **Control Flow**: `if level > 0: print('Ready')` and `for i in range(5): print(i)`\n"
            "3. **Functions**: `def greet(n): return f'Hello, {n}!'`\n"
            "Ask me any topic next (lists, loops, APIs, or building a mini project)."
        ) + note

    if any(p in lower for p in ("what can you do", "help", "enna panna mudiyum", "capabilities")):
        if lang == "tanglish":
            return (
                "EDITH-ala enna panna mudiyum:\n"
                "• Chrome, Notepad, Calculator, YouTube open pannalam\n"
                "• Google search pannalam & reminders save pannalam\n"
                "• Time/date sollalam, Tamil/Tanglish/English-la pesalam\n"
                "• Panna mudiyathadhu: unga permission illama file delete panrathu, passwords paakuradhu, unsafe commands run panrathu."
            ) + note
        if lang == "tamil":
            return (
                "EDITH செய்யக்கூடியவை:\n"
                "• Chrome, Notepad, Calculator, YouTube திறக்கலாம்\n"
                "• Google தேடல் & நினைவூட்டல்கள் சேமிக்கலாம்\n"
                "• நேரம்/தேதி சொல்லலாம், தமிழ்/Tanglish/English-இல் உரையாடலாம்\n"
                "• செய்யாதவை: அனுமதியின்றி கோப்பு நீக்குதல், கடவுச்சொல் அணுகல்."
            ) + note
        return (
            "Here's what I can do:\n"
            "• Open allowlisted apps: Chrome, Notepad, Calculator, YouTube\n"
            "• Run Google searches and save local reminders\n"
            "• Report live time/date and chat in Tamil, Tanglish, or English\n"
            "• Safety limits: I never run arbitrary shell commands, access passwords, or delete files without confirmation."
        ) + note

    if any(p in lower for p in ("hi", "hello", "vanakkam", "hey", "வணக்கம்")):
        now = datetime.now().strftime("%I:%M %p")
        if lang == "tanglish":
            return f"Vanakkam! EDITH ready ({now}). Solla vendiyadha kelunga." + note
        if lang == "tamil":
            return f"வணக்கம்! EDITH தயார் ({now}). உங்களுக்கு என்ன உதவி வேண்டும்?" + note
        return f"Hello! EDITH is online ({now}). How can I help you today?" + note

    # Try safe web search for factual queries if requested or looks like a question
    if "?" in user_text or lower.startswith(("who ", "what ", "where ", "when ", "define ")):
        res = search_web(user_text)
        if res.get("ok") and res.get("abstract"):
            return f"**{res['heading']}**: {res['abstract']}\nSource: {res['url']}"

    if lang == "tanglish":
        return f"Unga message purinjidhu: \"{user_text}\". Live AI key `.env` la add panna innum detailed, natural answers tharuven. Ippo time, date, Chrome/Notepad/Calculator/YouTube open, Google search, reminders ellam use pannalam." + note
    if lang == "tamil":
        return f"உங்கள் செய்தி புரிந்தது: \"{user_text}\". முழுமையான AI பதில்களுக்கு `.env` கோப்பில் `AI_API_KEY` அமைக்கவும். இப்போது நேரம், தேதி, செயலிகள் திறப்பு மற்றும் நினைவூட்டல்களைப் பயன்படுத்தலாம்." + note
    return f"I heard you: \"{user_text}\". Add your `AI_API_KEY` in `.env` for full conversational AI answers. Meanwhile, I can handle allowlisted laptop commands, reminders, time/date, and web lookups." + note


def generate_reply(history: List[Dict[str, str]], user_text: str, lang: str) -> Dict[str, Any]:
    """Generate an AI reply using the configured provider, with graceful fallback."""
    if not Config.AI_API_KEY:
        return {
            "reply": _smart_fallback(user_text, lang, reason="no_key"),
            "source": "fallback_no_key",
        }

    try:
        if Config.AI_PROVIDER == "gemini":
            text = _call_gemini(history, lang)
        else:
            text = _call_openai_compatible(history, lang)
        return {"reply": text, "source": Config.AI_PROVIDER}
    except urllib.error.URLError:
        return {
            "reply": _smart_fallback(user_text, lang, reason="offline"),
            "source": "fallback_offline",
            "warning": "AI service unreachable (check internet connection).",
        }
    except Exception as exc:
        return {
            "reply": _smart_fallback(user_text, lang, reason="offline"),
            "source": "fallback_error",
            "warning": f"AI service error: {exc}",
        }
