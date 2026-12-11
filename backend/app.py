from pathlib import Path
import importlib.util
import json
import os
import re
import sys
import uuid
import secrets
from urllib.parse import urlencode
from urllib.request import Request as UrlRequest, urlopen
from flask import Flask, jsonify, request, send_from_directory, session, redirect
from werkzeug.exceptions import BadRequest, HTTPException, UnsupportedMediaType
from werkzeug.utils import secure_filename
from werkzeug.middleware.proxy_fix import ProxyFix

# Allow both `python app.py` / `flask --app app` from backend and package imports.
if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "backend"

from .chatbot import ChatError, MAX_MESSAGE_CHARS, conversations, rate_limiter, reply as chatbot_reply
from .database import clear_history, connection, dashboard, init_db, save_analysis, admin_analytics
from .accounts import authenticate, init_accounts, register, chat_history, save_chat_message, clear_chat_history, google_account
from .detector import assess
from .multilingual import identify
from .ocr import extract_text, tesseract_executable
from .vision import analyse_image_with_gemini  # new import for AI vision
from .permission_mapper import PERMISSIONS, analyze as analyze_permissions
from .simulator import SCENARIOS
from .education import ai_chain, ai_scenario, detect_category, classify_detection, fallback_chain, redact

ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIR = ROOT / "frontend"

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent / ".env")
except ImportError:
    pass  # Environment variables can still be configured by the shell/service.

UPLOADS = ROOT / "uploads"
UPLOADS.mkdir(exist_ok=True)
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
secret_key = os.environ.get("CYBERSHIELD_SECRET_KEY")
if os.environ.get("RENDER") == "true" and (not secret_key or secret_key == "local-development-only-change-me"):
    raise RuntimeError("Set a strong CYBERSHIELD_SECRET_KEY in Render before deploying.")
app.config["SECRET_KEY"] = secret_key or "local-development-only-change-me"
if os.environ.get("RENDER") == "true":
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = (
    "None" if os.environ.get("RENDER") == "true" else "Lax"
)
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("RENDER") == "true"
app.config["REQUIRE_LOGIN"] = True
init_db()
init_accounts()

PAGE_ROUTES = {
    "detector": "detector.html",
    "simulator": "simulator.html",
    "visualizer": "visualizer.html",
    "permissions": "permissions.html",
    "learn": "learn.html",
    "dashboard": "dashboard.html",
    "resources": "resources.html",
    "admin": "admin.html",
}

def current_user_id():
    return session.get("user_id") if isinstance(session.get("user_id"), int) else None

def login_required():
    return app.config.get("REQUIRE_LOGIN", True) and not current_user_id()

def current_role():
    if not current_user_id(): return None
    with connection() as db:
        row = db.execute("SELECT role FROM users WHERE id=?", (current_user_id(),)).fetchone()
    return row["role"] if row else None

def admin_required():
    return current_role() == "admin"



# Allowed origins for the Capacitor mobile application.
MOBILE_ALLOWED_ORIGINS = {
    "https://localhost",       # Android
    "capacitor://localhost",   # iOS
}


@app.after_request
def security_headers(response):
    # Existing security headers
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault(
        "Referrer-Policy",
        "strict-origin-when-cross-origin"
    )

    # Mobile app CORS configuration
    origin = request.headers.get("Origin")

    if origin in MOBILE_ALLOWED_ORIGINS:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Access-Control-Allow-Methods"] = (
            "GET, POST, PUT, DELETE, OPTIONS"
        )
        response.headers["Access-Control-Allow-Headers"] = (
            "Content-Type, Authorization"
        )
        response.headers.add("Vary", "Origin")

    return response


@app.before_request
def require_authenticated_api():

    # Allow CORS preflight requests.
    if request.method == "OPTIONS":
        return None

    # Existing API authentication protection.
    if (
        request.path.startswith("/api/")
        and request.path not in {
            "/api/health",
            "/api/auth/login",
            "/api/auth/register",
            "/api/auth/me"
        }
        and login_required()
    ):
        return error("Sign in required.", 401)



@app.get("/")
def home():
    if login_required():
        return send_from_directory(FRONTEND_DIR, "auth.html")
    return send_from_directory(FRONTEND_DIR, "index.html")


@app.get("/<page>")
def feature_page(page):
    clean = page[:-5] if page.endswith(".html") else page
    if page in {"auth.css", "auth.js", "language.js"}:
        return send_from_directory(FRONTEND_DIR, page)
    if page == "voice.js":
        return send_from_directory(FRONTEND_DIR, page)
    if login_required():
        return redirect("/")
    if clean == "admin" and not admin_required(): return error("Administrator access required.", 403)
    if clean in PAGE_ROUTES:
        return send_from_directory(FRONTEND_DIR, PAGE_ROUTES[clean])
    if page in {"style.css", "script.js", "chatbot.css", "chatbot.js", "auth.css", "auth.js", "voice.js"}:
        return send_from_directory(FRONTEND_DIR, page)
    return error("Not found.", 404)


@app.get("/assets/<path:asset>")
def frontend_assets(asset):
    target = (FRONTEND_DIR / "assets" / asset).resolve()
    assets_root = (FRONTEND_DIR / "assets").resolve()
    if assets_root not in target.parents or not target.is_file():
        return error("Not found.", 404)
    return send_from_directory(assets_root, asset)


def error(message, status=400):
    return jsonify({"error": message}), status

@app.post("/api/auth/register")
def auth_register():
    data, failure = json_body()
    if failure: return failure
    try:
        user_id = register(data.get("name"), data.get("age"), data.get("language"), data.get("email"), data.get("password"))
    except ValueError as exc:
        return error(str(exc))
    session.clear(); session["user_id"] = user_id
    return jsonify({"ok": True, "user": {"id": user_id, "name": data["name"].strip(), "language": data["language"]}}), 201

@app.post("/api/auth/login")
def auth_login():
    data, failure = json_body()
    if failure: return failure
    user = authenticate(data.get("email"), data.get("password"))
    if not user: return error("Email or password is incorrect.", 401)
    session.clear(); session["user_id"] = user["id"]
    return jsonify({"ok": True, "user": user})

@app.post("/api/auth/logout")
def auth_logout():
    session.clear(); return jsonify({"ok": True})

@app.get("/api/auth/me")
def auth_me():
    if not current_user_id(): return error("Sign in required.", 401)
    return jsonify({"id": current_user_id(), "role": current_role()})

@app.get("/auth/google")
def auth_google():
    client_id = os.environ.get("GOOGLE_CLIENT_ID")
    if not client_id: return error("Google sign-in is not configured. Set Google OAuth credentials before enabling it.", 503)
    state = secrets.token_urlsafe(24); session["google_state"] = state
    callback = request.url_root.rstrip("/") + "/auth/google/callback"
    return redirect("https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({"client_id":client_id,"redirect_uri":callback,"response_type":"code","scope":"openid email profile","state":state}))

@app.get("/auth/google/callback")
def auth_google_callback():
    # Validate the state token to protect against CSRF attacks
    if request.args.get("state") != session.pop("google_state", None):
        return error("Invalid Google sign-in state.", 400)
    # Extract required parameters
    code = request.args.get("code")
    client_id = os.environ.get("GOOGLE_CLIENT_ID")
    client_secret = os.environ.get("GOOGLE_CLIENT_SECRET")
    if not code or not client_id or not client_secret:
        return error("Google sign-in is not configured.", 503)
    try:
        # Exchange authorization code for access token
        callback_url = request.url_root.rstrip('/') + '/auth/google/callback'
        token_payload = urlencode({
            "code": code,
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": callback_url,
            "grant_type": "authorization_code",
        }).encode()
        token_req = UrlRequest(
            "https://oauth2.googleapis.com/token",
            data=token_payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )
        token_resp = json.loads(urlopen(token_req, timeout=10).read())
        access_token = token_resp.get("access_token")
        if not access_token:
            raise ValueError("Missing access token in token response")
        # Retrieve user info using the access token
        user_req = UrlRequest(
            "https://openidconnect.googleapis.com/v1/userinfo",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        user_info = json.loads(urlopen(user_req, timeout=10).read())
        # Basic validation of the received profile
        if not user_info.get("email_verified") or not user_info.get("sub") or not user_info.get("email"):
            raise ValueError("Incomplete user info received from Google")
        # Create or fetch a local user linked to this Google identity
        user = google_account(
            user_info["sub"],
            user_info["email"],
            user_info.get("name", "Google user"),
        )
        session.clear()
        session["user_id"] = user["id"]
        return redirect("/dashboard")
    except Exception as exc:
        # Log the exception for debugging purposes
        app.logger.exception("Google OAuth callback failed")
        return error("Google sign-in could not be completed. Please try again.", 502)


def json_body():
    if not request.is_json:
        return None, error("Send this request as application/json.", 415)
    try:
        data = request.get_json()
    except (BadRequest, UnsupportedMediaType):
        return None, error("Request body is not valid JSON.")
    if not isinstance(data, dict):
        return None, error("JSON body must be an object.")
    return data, None


@app.errorhandler(413)
def too_large(_):
    return error("Upload exceeds the 8 MB limit.", 413)


@app.errorhandler(Exception)
def unexpected_error(exc):
    if isinstance(exc, HTTPException):
        return error(exc.description, exc.code or 500)
    app.logger.exception("Unhandled request error")
    if request.path.startswith("/api/"):
        return error("The server could not complete this request. Check the Flask server log for details.", 500)
    return error("The server could not complete this request.", 500)


@app.get("/api/health")
def health():
    return jsonify({
        "ok": True,
        "service": "CyberShield local awareness API",
        "capabilities": {
            "ocr_python_dependencies": all(importlib.util.find_spec(name) is not None for name in ("cv2", "pytesseract")),
            "tesseract_available": tesseract_executable() is not None,
            "groq_sdk_available": importlib.util.find_spec("groq") is not None,
            "groq_configured": bool(os.environ.get("GROQ_API_KEY", "").strip()),
        },
    })


@app.post("/api/analyze/message")
def message_analysis():
    data, failure = json_body()
    if failure:
        return failure
    text = data.get("text", "")
    if not isinstance(text, str) or len(text) > 10000:
        return error("Message must be text no longer than 10,000 characters.")
    language_choice = data.get("language", "auto")
    if not isinstance(language_choice, str) or language_choice not in {"auto", "en", "hi", "kn"}:
        return error("Language must be auto, en, hi, or kn.")
    try:
        result = assess(text)
    except ValueError as e:
        return error(str(e))
    language = identify(text, language_choice)
    result.update({
        "language": language,
        "explanation": "We matched visible wording against common scam signals. No external service received your message.",
    })
    result["id"] = save_analysis("message", text, language, result["score"], result["category"], current_user_id(), classify_detection(text), result.get("indicators"))
    return jsonify(result)


@app.post("/api/analyze/vision")
def vision_analysis():
    """Accept an image upload and run it through the Gemini vision model.
    Returns the JSON that the Gemini CLI produces (description, objects, detected text, etc.)."""
    f = request.files.get("image")
    if not f or not f.filename:
        return error("Choose an image file first.", 400)
    if Path(f.filename).suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
        return error("Supported formats: PNG, JPG, JPEG, WEBP, BMP.", 400)
    tmp_path = UPLOADS / ("vision_" + uuid.uuid4().hex + "_" + secure_filename(f.filename))
    try:
        f.save(tmp_path)
        result = analyse_image_with_gemini(tmp_path)
        return jsonify(result)
    except RuntimeError as e:
        return error(str(e), 503)
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass

@app.post("/api/analyze/screenshot")
def screenshot_analysis():
    f = request.files.get("image")
    if not f or not f.filename:
        return error("Choose a screenshot image first.")
    if Path(f.filename).suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
        return error("Supported formats: PNG, JPG, JPEG, WEBP, BMP.")
    path = UPLOADS / ("scan_" + uuid.uuid4().hex + "_" + (secure_filename(f.filename) or "image"))
    try:
        f.save(path)
        text = extract_text(path)
        if len(text) < 4:
            return error("No readable text was found. Try a clearer screenshot with larger text.")
        result = assess(text)
        language = identify(text)
        result.update({
            "text": text,
            "language": language,
            "explanation": "OCR extracted visible text, then the local rule-based detector checked for common warning patterns.",
        })
        result["id"] = save_analysis("screenshot", text, language, result["score"], result["category"], current_user_id(), classify_detection(text), result.get("indicators"))
        return jsonify(result)
    except ValueError as e:
        return error(str(e))
    except RuntimeError as e:
        return error(str(e), 503)
    finally:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass


@app.get("/api/simulator/scenarios")
def scenarios():
    return jsonify(SCENARIOS)


@app.post("/api/simulator/progress")
def simulator_progress():
    data, failure = json_body()
    if failure:
        return failure
    scenario = data.get("scenario")
    score = data.get("score")
    attempt_id = data.get("attempt_id")
    predefined = isinstance(scenario,str) and scenario in {s["id"] for s in SCENARIOS}
    custom = isinstance(scenario,str) and bool(re.fullmatch(r"custom-[a-f0-9]{16}",scenario))
    if not isinstance(score, int) or isinstance(score, bool) or not 0 <= score <= 100 or not (predefined or custom):
        return error("Provide a valid scenario and score from 0 to 100.")
    with connection() as db:
        if custom:
            attempt = db.execute("SELECT id FROM simulator_attempts WHERE id=? AND user_id IS ? AND scenario=? AND completed_at IS NULL",(attempt_id,current_user_id(),scenario)).fetchone()
            if not attempt: return error("Start the personalized scenario before saving its score.")
        db.execute("INSERT INTO simulator_progress(scenario,score,user_id) VALUES(?,?,?)", (scenario, score, current_user_id()))
        if isinstance(attempt_id,int) and not isinstance(attempt_id,bool):
            db.execute("UPDATE simulator_attempts SET completed_at=CURRENT_TIMESTAMP,score=? WHERE id=? AND user_id IS ?",(score,attempt_id,current_user_id()))
    return jsonify({"saved": True})


@app.post("/api/simulator/attempt")
def simulator_attempt():
    data, failure=json_body()
    if failure: return failure
    scenario=data.get("scenario");difficulty=data.get("difficulty","Beginner")
    if (not isinstance(scenario,str) or not (scenario in {s["id"] for s in SCENARIOS} or re.fullmatch(r"custom-[a-f0-9]{16}",scenario))) or not isinstance(difficulty,str) or difficulty not in {"Beginner","Intermediate","Advanced"}: return error("Provide a valid scenario and difficulty.")
    with connection() as db:
        cur=db.execute("INSERT INTO simulator_attempts(user_id,scenario,difficulty) VALUES(?,?,?)",(current_user_id(),scenario,difficulty))
        return jsonify({"attempt_id":cur.lastrowid}),201


@app.post("/api/simulator/generate")
def generate_scenario():
    limited = _chat_rate_check()
    if limited: return limited
    data, failure = json_body()
    if failure: return failure
    description = data.get("description", "")
    difficulty = data.get("difficulty", "Beginner")
    if not isinstance(description,str) or not description.strip() or len(description)>2000: return error("Describe a situation in 1–2,000 characters.")
    if not isinstance(difficulty,str) or difficulty not in {"Beginner","Intermediate","Advanced"}: return error("Choose a supported difficulty.")
    cleaned = redact(description.strip())
    base = detect_category(cleaned)
    steps = ai_scenario(cleaned,base,difficulty) or base["steps"]
    scenario = {"id":"custom-"+uuid.uuid4().hex[:16],"title":"Personalized safety practice","category":base["category"],"difficulty":difficulty,"duration":"3 min","summary":cleaned[:500],"steps":steps,"source":"AI-generated" if steps != base["steps"] else "Safety template"}
    return jsonify({"scenario":scenario,"safe_context":cleaned,"source":scenario["source"],"notice":"Education only. Do not enter passwords, OTPs, PINs, or financial credentials."})


@app.get("/api/attack-chain")
def attack_chain():
    data = {
        "phishing": [
            ("Initial contact", "An unexpected message, email, or call arrives.", "Unknown sender or unexpected attachment", "Pause; do not open links.", "Low", "“Your parcel delivery failed — reschedule at http://bit.ly/...”"),
            ("Social pressure", "The message creates urgency, fear, or an attractive promise.", "Threats, deadlines, secrecy", "Slow down and check independently.", "Elevated", "“Act within 2 hours or your service will be suspended.”"),
            ("Interaction", "A person may reply, tap a link, or install a file.", "Unfamiliar domain or unusual request", "Use the official app or known website.", "Medium", "A lookalike sign-in page mimics your bank or email portal."),
            ("Information exposure", "Credentials or personal details may be requested.", "OTP, password, PIN requests", "Never share authentication codes.", "High", "The form asks for your password and 6-digit OTP."),
            ("Account or financial risk", "Exposed details may enable account misuse.", "Unrequested sign-in or transaction alerts", "Contact the bank via its official channel.", "Critical", "Unauthorized sign-in or transfer alert arrives."),
            ("Impact", "Money, privacy, or access may be affected.", "Unexpected loss or account changes", "Report promptly and preserve evidence.", "Critical", "Call 1930 and file a complaint at cybercrime.gov.in."),
        ],
        "kyc": [
            ("Unexpected KYC alert", "A message claims verification is urgently required.", "Account-block threat", "Open the bank's official app directly.", "Low", "“Dear customer, your bank KYC has expired today.”"),
            ("Urgency", "A short deadline pushes a rushed decision.", "Immediate suspension warning", "Pause and contact the institution independently.", "Elevated", "“Update within 30 minutes to avoid permanent freeze.”"),
            ("Link or form", "The message may direct you to a lookalike form.", "Misspelled or unfamiliar domain", "Do not use the message link.", "Medium", "A shortened URL opens a cloned web form."),
            ("Data request", "Sensitive details may be requested.", "OTP, PIN, or password request", "Never disclose credentials.", "High", "A caller asks for an OTP to complete KYC."),
            ("Misuse risk", "Details can put an account at risk.", "Unrecognized activity", "Call your bank using a trusted number.", "Critical", "Account login or debit happens without consent."),
            ("Response", "A rushed action can lead to loss.", "Pressure to pay a fee", "Report suspected financial fraud quickly.", "Critical", "Preserve SMS/call logs and call 1930 immediately."),
        ],
        "arrest": [
            ("Threatening call", "A caller claims to be an authority.", "Unverified identity or case", "End the call; verify independently.", "Low", "“This is Police Cyber Cell; your Aadhaar is in a parcel case.”"),
            ("Fear and isolation", "The caller may demand secrecy or constant video contact.", "Threats, isolation, no time to think", "Speak with someone you trust.", "Elevated", "“Stay on Skype/WhatsApp video and tell nobody.”"),
            ("Demand", "Money or personal information may be demanded.", "Transfer to clear your name", "Do not transfer money or share codes.", "High", "“Move funds to an RBI verification account now.”"),
            ("Coercion", "Pressure can prevent independent checking.", "Instructions to stay on call", "Disconnect and use official contacts.", "High", "Caller displays fake badges or forged warrant PDFs."),
            ("Financial risk", "Payments may be difficult to recover.", "Urgent transfer request", "Contact your bank if money was sent.", "Critical", "Victim feels forced into sending UPI or RTGS transfer."),
            ("Report", "Preserved evidence supports reporting.", "Call records or payment details", "In India, call 1930 promptly for cyber financial fraud.", "Critical", "Report immediately at cybercrime.gov.in with UTR & call logs."),
        ],
    }
    kind = request.args.get("type", "phishing")
    if kind not in data:
        scenario = next((s for s in SCENARIOS if s["id"] == kind), None)
        if not scenario: return error("Unknown attack-chain type.")
        return jsonify(fallback_chain(scenario))
    return jsonify([
        {"title": a, "explanation": b, "warning": c, "prevention": d, "risk_level": e, "example": f}
        for a, b, c, d, e, f in data[kind]
    ])


@app.post("/api/attack-chain/analyze")
def analyze_attack_chain():
    limited = _chat_rate_check()
    if limited: return limited
    payload, failure = json_body()
    if failure: return failure
    description = payload.get("description", "")
    if not isinstance(description,str) or not description.strip() or len(description)>2000: return error("Describe a situation in 1–2,000 characters.")
    clean = redact(description.strip())
    scenario = detect_category(clean)
    generated = ai_chain(clean,scenario)
    chain = generated or fallback_chain(scenario)
    detected_stage = None
    low = clean.lower()
    if any(x in low for x in ("sent money","transferred","paid","shared otp","gave my password","approved")): detected_stage = 5
    elif any(x in low for x in ("clicked","tapped","scanned","installed","replied")): detected_stage = 2
    elif any(x in low for x in ("shared","entered","typed my","sent my details")): detected_stage = 3
    with connection() as db:
        db.execute("INSERT INTO attack_chain_interactions(user_id,category,current_risk_stage,source) VALUES(?,?,?,?)",(current_user_id(),scenario["title"],detected_stage,"AI-generated" if generated else "Safety template"))
    return jsonify({"category":scenario["title"],"chain":chain,"safe_context":clean,"current_risk_stage":detected_stage,"assessment":"AI-generated assessment; not a confirmed diagnosis." if generated else "Automated safety-template assessment; not a confirmed diagnosis.","source":"AI-generated" if generated else "Safety template","immediate_actions":["Stop responding and do not approve additional requests.","Contact your bank or service through its official channel if account or payment details may be exposed.","Preserve relevant messages and transaction references; report suspected financial fraud promptly."] if detected_stage is not None else []})


@app.get("/api/permissions")
def permission_list():
    return jsonify(PERMISSIONS)


@app.post("/api/permissions/analyze")
def permission_analysis():
    data, failure = json_body()
    if failure:
        return failure
    ids = data.get("permissions", [])
    valid_ids = {p["id"] for p in PERMISSIONS}
    if not isinstance(ids, list) or any(not isinstance(p, str) or p not in valid_ids for p in ids):
        return error("Permissions must be a list of supported permission IDs.")
    ids = list(dict.fromkeys(ids))
    result = analyze_permissions(ids)
    with connection() as db:
        db.execute("INSERT INTO permission_reviews(permissions,risk,user_id) VALUES(?,?,?)", (json.dumps(ids), result["risk"], current_user_id()))
    return jsonify(result)


QUIZ = [
    {
        "topic": "OTP Safety",
        "q": "A caller asks you to read out an OTP to stop an account block. What should you do?",
        "options": ["Share it if they know your name", "Do not share it; contact the bank using its official channel", "Send a screenshot of the OTP"],
        "answer": 1,
        "why": "Banks and legitimate services do not need you to disclose your OTP.",
    },
    {
        "topic": "Digital Arrest",
        "q": "A message threatens arrest unless you transfer money immediately. What is safest?",
        "options": ["Transfer a small amount first", "Stay on the call and comply", "End contact, tell someone you trust, and verify independently"],
        "answer": 2,
        "why": "Urgency, fear, secrecy, and payment demands are strong warning signs.",
    },
    {
        "topic": "App Permissions",
        "q": "An app requests location access all the time, but only shows a calculator. What should you do?",
        "options": ["Allow it because all apps need location", "Deny it and review whether the app is trustworthy", "Give it contacts too"],
        "answer": 1,
        "why": "Permissions should fit the app's purpose. A permission alone does not prove malicious intent.",
    },
    {
        "topic": "Suspicious Links",
        "q": "A familiar contact sends an unexpected link. What is a good first step?",
        "options": ["Open it quickly", "Verify with them through another channel", "Forward it to a group"],
        "answer": 1,
        "why": "Accounts can be compromised. Verify unexpected links without redistributing them.",
    },
]


@app.get("/api/quiz")
def quiz():
    return jsonify([{k: v for k, v in q.items() if k != "answer"} for q in QUIZ])


@app.post("/api/quiz/submit")
def quiz_submit():
    data, failure = json_body()
    if failure:
        return failure
    answers = data.get("answers")
    if not isinstance(answers, list) or len(answers) != len(QUIZ) or any(not isinstance(x, int) or isinstance(x, bool) or x not in (0, 1, 2) for x in answers):
        return error("Submit one valid choice for every quiz question.")
    score = sum(a == q["answer"] for a, q in zip(answers, QUIZ))
    with connection() as db:
        db.execute("INSERT INTO quiz_results(score,total,user_id) VALUES(?,?,?)", (score, len(QUIZ), current_user_id()))
        db.executemany("INSERT INTO quiz_answer_results(user_id,topic,correct) VALUES(?,?,?)",[(current_user_id(),q["topic"],int(answer==q["answer"])) for answer,q in zip(answers,QUIZ)])
    return jsonify({
        "score": score,
        "total": len(QUIZ),
        "percent": round(100 * score / len(QUIZ)),
        "feedback": [{"correct": a == q["answer"], "why": q["why"]} for a, q in zip(answers, QUIZ)],
    })


@app.get("/api/dashboard")
def dashboard_api():
    return jsonify(dashboard(current_user_id()))


@app.post("/api/reports")
def submit_scam_report():
    data, failure = json_body()
    if failure: return failure
    allowed_categories = {s["category"] for s in SCENARIOS} | {s["title"] for s in SCENARIOS} | {"Other"}
    category, channel = data.get("category"), data.get("channel")
    description = data.get("description", "")
    if not isinstance(category,str) or category not in allowed_categories or not isinstance(channel,str) or channel not in {"Email","SMS","WhatsApp","Phone call","Social media","Website or app","Other"}:
        return error("Choose a listed category and communication channel.")
    if not isinstance(description,str) or not 10 <= len(description.strip()) <= 2000: return error("Describe the incident in 10–2,000 characters.")
    report_date = data.get("incident_date") or None
    if report_date and (not isinstance(report_date,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",report_date)):
        return error("Use a valid incident date.")
    anonymous=data.get("anonymous",False)
    if not isinstance(anonymous,bool): return error("Anonymous must be true or false.")
    with connection() as db:
        db.execute("INSERT INTO scam_reports(user_id,anonymous,category,channel,description,incident_date) VALUES(?,?,?,?,?,?)",(None if anonymous else current_user_id(),int(anonymous),category,channel,redact(description.strip()),report_date))
    return jsonify({"submitted":True,"notice":"This report is for CyberShield awareness analytics. It is not an official police or government complaint."}),201


@app.get("/api/admin/analytics")
def admin_analytics_api():
    if not admin_required(): return error("Administrator access required.",403)
    start,end=request.args.get("start"),request.args.get("end")
    for value in (start,end):
        if value and not re.fullmatch(r"\d{4}-\d{2}-\d{2}",value): return error("Dates must use YYYY-MM-DD.")
    if start and end and start>end: return error("Start date must be on or before end date.")
    return jsonify(admin_analytics(start,end,request.args.get("category"),request.args.get("risk"),request.args.get("activity")))


@app.post("/api/dashboard/reset")
def dashboard_reset():
    clear_history(current_user_id())
    return jsonify({"cleared": True, "dashboard": dashboard(current_user_id())})


LESSON_IDS = {"phishing", "digital-arrest", "fake-kyc", "links", "credentials", "mobile-apps"}


@app.post("/api/learning/progress")
def learning_progress():
    data, failure = json_body()
    if failure:
        return failure
    lesson = data.get("lesson")
    if lesson not in LESSON_IDS:
        return error("Choose a supported learning lesson.")
    with connection() as db:
        if current_user_id() is None:
            db.execute("INSERT OR IGNORE INTO learning_progress(lesson,user_id) VALUES(?,?)", (lesson, None))
        else:
            db.execute("INSERT OR IGNORE INTO user_learning_progress(user_id,lesson) VALUES(?,?)", (current_user_id(), lesson))
    return jsonify({"saved": True, "lesson": lesson})


def _chat_rate_check():
    limit = int(app.config.get("CHAT_RATE_LIMIT_PER_MINUTE", 20))
    allowed, retry_after = rate_limiter.allow(request.remote_addr or "unknown", limit=limit)
    if not allowed:
        response = jsonify({"success": False, "error": "Chat request limit reached. Please wait a minute and try again.", "code": "rate_limited"})
        response.status_code = 429
        response.headers["Retry-After"] = str(retry_after)
        return response
    return None


def _chat_context(value):
    if value is None:
        return None
    if not isinstance(value, dict):
        raise ValueError("Context must be an object.")
    allowed = {"kind", "score", "category", "language", "risk", "indicators", "reasons", "actions", "permissions"}
    clean = {}
    for key, item in value.items():
        if key not in allowed:
            continue
        if key in {"score", "risk"}:
            if isinstance(item, (int, float)) and not isinstance(item, bool):
                clean[key] = max(0, min(100, item))
        elif isinstance(item, str):
            clean[key] = item[:300]
        elif isinstance(item, list):
            clean[key] = [str(entry)[:300] for entry in item[:8] if isinstance(entry, (str, int, float))]
    if len(json.dumps(clean, ensure_ascii=False)) > 3500:
        raise ValueError("Context exceeds the 3,500-character limit.")
    return clean


def _valid_uuid(value, field):
    try:
        return str(uuid.UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        raise ValueError(f"{field} must be a valid UUID.")


@app.post("/api/chat")
def chat_api():
    limited = _chat_rate_check()
    if limited:
        return limited
    data, failure = json_body()
    if failure:
        return failure
    message = data.get("message")
    if not isinstance(message, str) or not message.strip():
        return jsonify({"success": False, "error": "Please enter a message before sending.", "code": "empty_message"}), 400
    message = message.strip()
    if len(message) > MAX_MESSAGE_CHARS:
        return jsonify({"success": False, "error": f"Message must be {MAX_MESSAGE_CHARS} characters or fewer.", "code": "message_too_long"}), 413
    language = data.get("language", "auto")
    if not isinstance(language, str) or language not in {"auto", "en", "kn", "hi"}:
        return jsonify({"success": False, "error": "Language must be auto, en, kn, or hi.", "code": "invalid_language"}), 400
    try:
        conversation_id = _valid_uuid(data.get("conversation_id") or uuid.uuid4(), "conversation_id")
        request_id = _valid_uuid(data.get("request_id") or uuid.uuid4(), "request_id")
        context = _chat_context(data.get("context"))
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc), "code": "invalid_request"}), 400
    user_id = current_user_id()
    cached = None if user_id else conversations.cached(conversation_id, request_id)
    if cached:
        return jsonify(cached)
    if user_id:
        stored = chat_history(user_id)
        history = [{"role": item["role"], "content": item["content"]} for item in stored]
        prior_language = next((item["language"] for item in reversed(stored) if item["language"]), "")
    else:
        history, prior_language = conversations.get(conversation_id)
    try:
        result = chatbot_reply(message, language, history, context=context, prior_language=prior_language)
    except ChatError as exc:
        return jsonify({"success": False, "error": exc.message, "code": exc.code, "conversation_id": conversation_id}), exc.status
    response = {
        "success": True,
        "response": result["response"],
        "language": result["language"],
        "conversation_id": conversation_id,
        "request_id": request_id,
        "source": result["source"],
        "model": result.get("model"),
    }
    if result.get("notice"):
        response["notice"] = result["notice"]
    next_history = history + [{"role": "user", "content": message}, {"role": "assistant", "content": result["response"]}]
    if user_id:
        save_chat_message(user_id, "user", message, result["language"])
        save_chat_message(user_id, "assistant", result["response"], result["language"])
    else:
        conversations.save(conversation_id, next_history, result["language"], request_id, response)
    return jsonify(response)


@app.post("/api/chat/reset")
def chat_reset_api():
    limited = _chat_rate_check()
    if limited:
        return limited
    data, failure = json_body()
    if failure:
        return failure
    try:
        conversation_id = _valid_uuid(data.get("conversation_id"), "conversation_id")
    except ValueError as exc:
        return jsonify({"success": False, "error": str(exc), "code": "invalid_request"}), 400
    if current_user_id(): clear_chat_history(current_user_id())
    else: conversations.reset(conversation_id)
    return jsonify({"success": True, "conversation_id": conversation_id, "cleared": True})

@app.get("/api/chat/history")
def chat_history_api():
    if not current_user_id(): return jsonify([])
    return jsonify(chat_history(current_user_id()))


if __name__ == "__main__":
    # Listen on all interfaces so external browsers can connect
    app.run(host="0.0.0.0", port=5000, debug=False, use_reloader=False)
