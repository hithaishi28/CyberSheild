from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"
PAGES = [
    "index.html",
    "detector.html",
    "simulator.html",
    "visualizer.html",
    "permissions.html",
    "learn.html",
    "dashboard.html",
    "resources.html",
]
VALID_ROUTES = {
    "/",
    "/detector",
    "/simulator",
    "/visualizer",
    "/permissions",
    "/learn",
    "/dashboard",
    "/resources",
}


def test_multipage_navigation_images_and_interactive_controls():
    all_html = ""
    for page in PAGES:
        path = FRONTEND / page
        assert path.is_file(), f"Missing page {page}"
        html = path.read_text(encoding="utf-8")
        all_html += html

        # Every internal page link must target a supported route.
        for href in re.findall(r'href="(/[^"#?]*)(?:\?[^"]*)?"', html):
            if href.endswith((".css", ".js")):
                assert (FRONTEND / href.lstrip("/")).is_file()
            else:
                assert href in VALID_ROUTES, f"Unknown route {href} in {page}"

        # Every referenced image asset must exist on disk.
        for src in re.findall(r'src="(/assets/images/[^"]+)"', html):
            assert (FRONTEND / src.lstrip("/")).is_file(), f"Missing image {src} in {page}"

        # Chatbot controls exist on every page.
        for selector in ("chatToggle", "chatPanel", "chatForm", "chatInput", "chatLanguage"):
            assert f'id="{selector}"' in html, f"Missing #{selector} in {page}"

    for control in ("analyzeText", "analyzeImage", "chainPrev", "chainNext", "chainReset", "analyzePermissions", "refreshDashboard"):
        assert f'id="{control}"' in all_html

    script = (FRONTEND / "script.js").read_text(encoding="utf-8")
    assert 'id="submitQuiz"' in script and 'id="resetQuiz"' in script


def test_frontend_scripts_reference_existing_dom_controls_and_use_central_api():
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    app_js = (FRONTEND / "script.js").read_text(encoding="utf-8")
    chat_js = (FRONTEND / "chatbot.js").read_text(encoding="utf-8")
    assert "API_CONFIG" in app_js and "location.origin}/api" in app_js
    assert "fetch(`${API_CONFIG.baseUrl}${path}`" in app_js
    for selector in ("#chatToggle", "#chatPanel", "#chatForm", "#chatInput", "#chatLanguage"):
        assert selector in chat_js
        assert f'id="{selector[1:]}"' in html
    assert "innerHTML" not in chat_js.split("function renderMarkdown", 1)[1].split("function row", 1)[0]


def test_health_and_multipage_routes_served(client):
    body = client.get("/api/health").get_json()
    assert body["ok"] is True
    assert body["capabilities"]["ocr_python_dependencies"] is True
    assert body["capabilities"]["groq_sdk_available"] is True

    for route in VALID_ROUTES:
        res = client.get(route)
        assert res.status_code == 200, f"Route {route} failed"
        assert b"CyberShield" in res.data

    assert client.get("/assets/images/hero-shield.jpg").status_code == 200
    assert client.get("/assets/images/threat-kyc.svg").status_code == 200
    assert client.get("/assets/../backend/app.py").status_code == 404
