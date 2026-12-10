import base64
import io
import shutil
from pathlib import Path

from PIL import Image, ImageDraw


def test_health_and_frontend_are_served(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.get_json()["ok"] is True
    assert b"CyberShield" in client.get("/").data
    home = client.get("/").data
    assert b"chatPanel" in home and b"CyberShield AI" in home and b"chatLanguage" in home
    assert b"API_CONFIG" in client.get("/script.js").data
    assert client.get("/unknown.css").status_code == 404


def test_message_analysis_english_hindi_kannada_and_mixed(client):
    messages = [
        ("Your bank account will be blocked today. Share OTP now at https://example.invalid", "auto", "English"),
        ("आज ही KYC करें नहीं तो आपका खाता बंद हो जाएगा। अपना OTP साझा करें।", "auto", "Hindi"),
        ("ಇಂದೇ KYC ಮಾಡಿ ಇಲ್ಲದಿದ್ದರೆ ನಿಮ್ಮ ಖಾತೆ ನಿರ್ಬಂಧಿಸಲಾಗುತ್ತದೆ. OTP ಹಂಚಿಕೊಳ್ಳಿ.", "auto", "Kannada"),
        ("ಇಂದೇ KYC ಮಾಡಿ and share your OTP now", "auto", "Kannada"),
        ("आज KYC update करें और OTP share करें", "auto", "Hindi"),
        ("Unexpected bank alert, please verify", "kn", "Kannada"),
    ]
    for text, language, expected in messages:
        response = client.post("/api/analyze/message", json={"text": text, "language": language})
        assert response.status_code == 200
        result = response.get_json()
        assert result["language"] == expected
        assert 0 <= result["score"] <= 100
        assert result["category"] in {"Low", "Medium", "High", "Critical"}
        assert result["reasons"] and result["actions"] and result["disclaimer"]
    assert client.post("/api/analyze/message", json={"text": "Please share your OTP now", "language": "auto"}).get_json()["indicators"]
    rich = client.post("/api/analyze/message", json={"text": "Verify KYC at https://example.invalid and share your OTP now", "language": "auto"}).get_json()
    assert "https://example.invalid" in rich["urls"]
    assert rich["matched_terms"] and rich["rule_matches"]


def test_ocr_short_link_and_reward_lure_variants_are_detected(client):
    # Tesseract can read bit.ly as bit.1y; retain that useful scam signal.
    text = "You've been specially selected for a limited-time reward. Hurry! Click bit.1y/QuickReward7 and get ₹500 in your UPI account."
    result = client.post("/api/analyze/message", json={"text": text, "language": "auto"})
    assert result.status_code == 200
    body = result.get_json()
    assert body["score"] >= 55
    assert "suspicious link" in body["indicators"]
    assert "reward or job lure" in body["indicators"]
    assert "bit.1y/QuickReward7" in body["urls"]


def test_message_validation_and_json_errors(client):
    assert client.post("/api/analyze/message", json={"text": ""}).status_code == 400
    assert client.post("/api/analyze/message", json={"text": "long enough", "language": "xx"}).status_code == 400
    assert client.post("/api/analyze/message", data="{bad", content_type="application/json").get_json()["error"] == "Request body is not valid JSON."
    assert client.post("/api/analyze/message", data="{}", content_type="text/plain").status_code == 415
    assert client.post("/api/analyze/message", json=["not", "object"]).status_code == 400


def test_screenshot_input_validation_and_ocr_dependency_message(client):
    assert client.post("/api/analyze/screenshot").status_code == 400
    unsupported = client.post("/api/analyze/screenshot", data={"image": (io.BytesIO(b"x"), "bad.txt")})
    assert unsupported.status_code == 400
    image = Image.new("RGB", (800, 180), "white")
    ImageDraw.Draw(image).text((20, 50), "Your bank account will be blocked. Share OTP now.", fill="black")
    content = io.BytesIO(); image.save(content, format="PNG"); content.seek(0)
    response = client.post("/api/analyze/screenshot", data={"image": (content, "message.png")})
    from backend.ocr import tesseract_executable
    if tesseract_executable():
        assert response.status_code in (200, 503)  # 503 is a clear missing language-pack/setup diagnostic.
        if response.status_code == 200:
            assert "blocked" in response.get_json()["text"].lower()
    else:
        assert response.status_code == 503
        assert "Tesseract" in response.get_json()["error"] or "dependencies are missing" in response.get_json()["error"]
    assert not list((Path(__file__).resolve().parents[2] / "uploads").glob("scan_*"))

    oversized = client.post("/api/analyze/screenshot", data={"image": (io.BytesIO(b"x" * (8 * 1024 * 1024 + 10)), "big.png")})
    assert oversized.status_code == 413
    assert "8 MB" in oversized.get_json()["error"]


def test_screenshot_success_saves_real_extracted_text(client, monkeypatch):
    from backend import app as app_module
    monkeypatch.setattr(app_module, "extract_text", lambda path: "Your bank account will be blocked. Share OTP immediately.")
    image = io.BytesIO()
    Image.new("RGB", (100, 100), "white").save(image, format="PNG")
    image.seek(0)
    result = client.post("/api/analyze/screenshot", data={"image": (image, "message.png")})
    assert result.status_code == 200
    assert "OTP" in result.get_json()["text"]
    dashboard = client.get("/api/dashboard").get_json()
    assert dashboard["screenshots"] == 1
    assert dashboard["history"][0]["kind"] == "screenshot"


def test_vision_service_missing_reports_error_and_removes_upload(client, monkeypatch):
    from backend import vision
    def missing(*args, **kwargs):
        raise FileNotFoundError("missing executable")
    monkeypatch.setattr(vision.subprocess, "run", missing)
    response = client.post("/api/analyze/vision", data={"image": (io.BytesIO(b"example"), "sample.png")})
    assert response.status_code == 503
    assert "not configured" in response.get_json()["error"]
    assert not list((Path(__file__).resolve().parents[2] / "uploads").glob("vision_*"))


def test_simulator_scenarios_progress_and_persistence(client, monkeypatch):
    from backend import app as app_module
    monkeypatch.setattr(app_module, "ai_scenario", lambda *args, **kwargs: None)
    monkeypatch.setattr(app_module, "ai_chain", lambda *args, **kwargs: None)
    scenarios = client.get("/api/simulator/scenarios").get_json()
    assert len(scenarios) >= 25
    assert {"kyc", "arrest", "whatsapp", "app"}.issubset({s["id"] for s in scenarios})
    assert all(len(s["steps"]) == 3 and all(any(o["safe"] for o in step["options"]) for step in s["steps"]) for s in scenarios)
    for scenario in scenarios:
        assert client.post("/api/simulator/progress", json={"scenario": scenario["id"], "score": 100}).status_code == 200
    assert client.post("/api/simulator/progress", json={"scenario": "bogus", "score": 100}).status_code == 400
    assert client.get("/api/dashboard").get_json()["scenarios"] == len(scenarios)
    generated = client.post("/api/simulator/generate", json={"description":"A bank SMS says my account will be blocked unless I update KYC."})
    assert generated.status_code == 200
    custom = generated.get_json()["scenario"]
    assert len(custom["steps"]) == 3 and custom["id"].startswith("custom-")
    attempt = client.post("/api/simulator/attempt", json={"scenario":custom["id"],"difficulty":"Beginner"})
    assert attempt.status_code == 201
    assert client.post("/api/simulator/progress", json={"scenario":custom["id"],"score":100,"attempt_id":attempt.get_json()["attempt_id"]}).status_code == 200


def test_all_attack_chains_and_navigation_data(client, monkeypatch):
    from backend import app as app_module
    monkeypatch.setattr(app_module, "ai_chain", lambda *args, **kwargs: None)
    for kind in ("phishing", "kyc", "arrest"):
        response = client.get(f"/api/attack-chain?type={kind}")
        assert response.status_code == 200
        stages = response.get_json()
        assert len(stages) == 6
        assert all(stage["title"] and stage["warning"] and stage["prevention"] for stage in stages)
    assert client.get("/api/attack-chain?type=unknown").status_code == 400
    assert len(client.get("/api/attack-chain?type=upi-fraud").get_json()) == 6
    custom = client.post("/api/attack-chain/analyze", json={"description":"A caller asks for my bank OTP"})
    assert custom.status_code == 200 and len(custom.get_json()["chain"]) == 6


def test_reports_and_admin_authorization(client, monkeypatch):
    response=client.post("/api/reports",json={"category":"Other","channel":"SMS","description":"A suspicious message asked me to pay an unexpected fee.","anonymous":True})
    assert response.status_code == 201
    assert client.get("/api/admin/analytics").status_code == 403
    from backend import accounts
    monkeypatch.setenv("CYBERSHIELD_ADMIN_EMAILS","admin@example.com")
    accounts.init_accounts()
    accounts.register("Admin",21,"en","admin@example.com","a secure test password")
    assert client.post("/api/auth/login",json={"email":"admin@example.com","password":"a secure test password"}).status_code == 200
    assert client.get("/admin").status_code == 200
    analytics=client.get("/api/admin/analytics").get_json()
    assert analytics["kpis"]["scam_reports"] == 1


def test_all_permissions_and_invalid_permissions(client):
    permissions = client.get("/api/permissions").get_json()
    assert len(permissions) == 9
    all_ids = [p["id"] for p in permissions]
    result = client.post("/api/permissions/analyze", json={"permissions": all_ids + [all_ids[0]]})
    assert result.status_code == 200
    body = result.get_json()
    assert len(body["permissions"]) == 9
    assert 0 <= body["risk"] <= 100 and body["disclaimer"]
    assert body["combination_warnings"]
    assert client.post("/api/permissions/analyze", json={"permissions": ["unknown"]}).status_code == 400
    assert client.post("/api/permissions/analyze", json={"permissions": "camera"}).status_code == 400


def test_quiz_validation_scoring_and_dashboard_history(client):
    quiz = client.get("/api/quiz").get_json()
    assert len(quiz) == 4
    assert client.post("/api/quiz/submit", json={"answers": [1, 2, 1, 1]}).get_json()["score"] == 4
    result = client.post("/api/quiz/submit", json={"answers": [0, 0, 0, 0]}).get_json()
    assert result["score"] == 0 and len(result["feedback"]) == 4
    assert client.post("/api/quiz/submit", json={"answers": [1]}).status_code == 400
    client.post("/api/analyze/message", json={"text": "Verify your bank now and share OTP"})
    dash = client.get("/api/dashboard").get_json()
    assert dash["messages"] == 1 and dash["quizzes"] == 2
    assert dash["quiz_average"] == 50 and dash["history"][0]["kind"] == "message"
    assert client.post("/api/learning/progress", json={"lesson": "phishing"}).status_code == 200
    assert client.post("/api/learning/progress", json={"lesson": "phishing"}).status_code == 200
    assert client.post("/api/learning/progress", json={"lesson": "made-up"}).status_code == 400
    dash = client.get("/api/dashboard").get_json()
    assert dash["lessons_completed"] == 1 and dash["lessons_total"] == 6
    assert any(activity["kind"] == "lesson" for activity in dash["activities"])
    # Reinitializing connections and reading again verifies committed SQLite state.
    from backend.database import init_db, dashboard
    init_db()
    assert dashboard()["messages"] == 1
    assert client.get("/api/dashboard").get_json()["messages"] == 1
    assert sum(dash["risk_breakdown"].values()) >= 1
    assert "phishing" in dash["completed_lessons"]
    reset = client.post("/api/dashboard/reset")
    assert reset.status_code == 200 and reset.get_json()["cleared"] is True
    assert client.get("/api/dashboard").get_json()["messages"] == 0
