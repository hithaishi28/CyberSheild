# CyberShield — Cyber Security Awareness Platform

A responsive, locally hosted Flask application for scam awareness and practice. The frontend, Flask REST API, and SQLite database are connected. The analysis uses transparent local keyword/pattern rules; screenshot text is extracted with OpenCV preprocessing and Tesseract OCR. It is an educational awareness aid, not a fraud verdict or a replacement for official advice.

## Requirements

- Python 3.10 or newer (tested with Python 3.14)
- Tesseract OCR installed as a system program for screenshot analysis
- Tesseract language data for English (`eng`), Hindi (`hin`), and Kannada (`kan`) for multilingual OCR

## Install and run

From this directory:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5000**. The app creates `backend/cybershield.sqlite3` and `uploads/` automatically. The Flask app serves both the frontend and `/api` from the same origin. There is no separate frontend server to start; do not open `index.html` as a `file://` URL or through another static server. Those origins cannot reach the relative API path and were a common source of browser “Failed to fetch” errors. Flask runs with debug mode disabled and binds to localhost.

### Quick start on Windows

After completing the initial install once, double-click `start_cybershield.bat` in the `cybershield` folder. Keep its command window open, then browse to **http://127.0.0.1:5000**. If that window closes or shows a Python traceback, the server is no longer running and Chrome will show `ERR_CONNECTION_TIMED_OUT`.

### “Failed to fetch” troubleshooting

- Confirm the terminal still shows Flask running and has no startup traceback.
- Use exactly `http://127.0.0.1:5000`, not the HTML file, a `file://` URL, or a different frontend port.
- If port 5000 is occupied, stop the other local service before starting CyberShield. The browser will show a specific connection message if the backend cannot be reached.
- If typed analysis works but screenshot analysis reports missing dependencies, install the requirements and Tesseract setup below. The OCR dependency is loaded only when a screenshot is analyzed, so the rest of the app can still start and work.
- Browser requests time out after 20 seconds and show whether the backend was unreachable, timed out, returned a server error, or returned invalid data.

### Tesseract on Windows

1. Install the Tesseract OCR Windows build from the UB Mannheim distribution (search for “UB Mannheim Tesseract OCR”) or another trusted package source.
2. During install, include the English, Hindi, and Kannada language data. If language files are not included, install `eng.traineddata`, `hin.traineddata`, and `kan.traineddata` into Tesseract's `tessdata` folder.
3. Add the Tesseract install folder (commonly `C:\Program Files\Tesseract-OCR`) to `PATH`, then reopen the terminal.
4. If the executable is installed but not on `PATH`, set `pytesseract.pytesseract.tesseract_cmd` near the import in `backend/ocr.py` to its full `tesseract.exe` path.

OCR setup is optional for the rest of the app. Without Tesseract, screenshot analysis returns a clear setup error; typed message analysis and the other tools continue to work.

## Try the five tools

1. **Scam detector:** use the English, Hindi, or Kannada example chip, then select Analyze message. To try screenshot OCR, upload a clear screenshot (up to 8 MB) and select Analyze screenshot. Results show extracted text, language, risk indicator, matched signals, reasons, and safe next steps.
2. **Incident simulator:** search and filter 25 prevention-first scenarios, or describe a situation to get an AI-generated exercise when Groq is configured. Without Groq, a categorized local safety template is used. Attempts and completions are recorded separately.
3. **Attack visualizer:** choose one of the original chains or any supported incident category. Describe a situation for a personalized six-stage prevention assessment; the local safety template remains available when Groq is unavailable.
4. **Permission mapper:** select one or more permission cards, then analyze. Individual explanations and a combined awareness indicator appear. The built-in flashlight app checklist is an example.
5. **Learn and quiz:** expand beginner lessons and answer all four questions for immediate explanations and a saved score.

The personal dashboard uses SQLite records for screenshot/message counts, recent analyses, simulator completions, and quiz results. The separate `/admin` dashboard requires a role granted through `CYBERSHIELD_ADMIN_EMAILS`. Its analytics endpoints check the role on the backend and return aggregated analysis metrics plus redacted report descriptions. Automated detections and user-submitted awareness reports are displayed separately.

Lessons are recorded when opened, and the personal dashboard shows lesson completion counts and recent activity. Simulator scenarios contain three decisions each, with score and feedback saved on completion. The quiz can be reset and replayed; each submission is stored.

## Admin setup and analytics

1. Create the intended admin account using the normal signup flow.
2. Set `CYBERSHIELD_ADMIN_EMAILS` in `backend/.env` locally or in the Render service environment to a comma-separated list of those account emails. The app grants the role from this server-side allowlist at startup and on account creation/sign-in. Do not use the demo account as an administrator.
3. Restart or redeploy the service. Open `/admin`; ordinary accounts receive HTTP 403. `GET /api/admin/analytics` applies the same server-side role check.

The SQLite change is additive and automatic at startup. Existing rows are retained. New columns on `analyses` record a coarse detected scenario category and warning-signal labels; new tables track simulator attempts, attack-chain interactions, quiz-topic responses, and user-submitted reports. No hand-written migration command is needed. Back up the Render persistent disk before deploying the new app version as a routine operational precaution.

New endpoints: `POST /api/simulator/attempt`, `POST /api/simulator/generate`, `POST /api/attack-chain/analyze`, `POST /api/reports`, and admin-only `GET /api/admin/analytics`. `GET /api/simulator/scenarios` now returns the expanded library. `GET /api/attack-chain?type=<scenario-id>` serves the prevention template for the selected category. Existing dashboard and authentication endpoints remain in place.

Reports are optional and may be submitted anonymously. Stored text is scrubbed for common phone-number, email, OTP, PIN, and credential patterns. Reports to CyberShield do not constitute an official police or government complaint. Do not include sensitive details.

Render deployment uses the existing `render.yaml` service and persistent SQLite disk. Add `CYBERSHIELD_ADMIN_EMAILS` only if an admin is needed; set `GROQ_API_KEY` to enable provider-generated scenarios and chains. `CYBERSHIELD_SECRET_KEY` remains required by the existing deployment config. No additional Python package was introduced.

## Automated verification

Install the listed requirements, then run from `backend/`:

```powershell
python -m pytest -q
node --check ..\frontend\script.js
```

The pytest suite covers every API family, valid and invalid inputs, locale examples, quiz scoring, simulator progress, permissions, dashboard records, frontend serving, and screenshot upload handling. If Tesseract is available with the required language packs, the screenshot test checks that OCR extracts text from a generated screenshot. Without Tesseract, it verifies that the app returns the expected setup diagnostic instead of fake OCR output.

## CyberShield AI chatbot

The floating CyberShield AI assistant uses the Groq Python SDK and Groq chat completions with `openai/gpt-oss-120b` by default. The model ID and Python SDK usage follow [Groq's GPT-OSS 120B documentation](https://console.groq.com/docs/model/openai/gpt-oss-120b) and [Python library guide](https://console.groq.com/docs/libraries). It supports Auto Detect, English, Kannada, Hindi, and common Romanized/code-switched Hindi and Kannada cues. Conversation history is kept in bounded server memory (up to 12 messages, one-hour idle expiry); it is not written to SQLite.

1. Revoke any key that has been pasted into chat, a source file, or a public repository. Create a replacement key in your Groq account.
2. Copy the example and edit the new local `.env` file. Never paste the key into frontend files or commit `.env`.

```powershell
Copy-Item .env.example .env
notepad .env
```

Set `GROQ_API_KEY` to the replacement key. `GROQ_MODEL` defaults to `openai/gpt-oss-120b`. `python-dotenv` loads `backend/.env` when the Flask app starts. Install dependencies with the earlier `pip install -r requirements.txt` command, then restart `python app.py`.

If Groq is not configured, a small set of OTP, KYC, digital-arrest, link, app-permission, and fraud questions get clearly labeled local safety guidance. Other questions return an explicit setup/service error; the application does not fake an AI response. If Groq fails, a supported local answer includes an AI-unavailable notice; unsupported questions show a meaningful error. The chatbot sends user messages and bounded conversation context to Groq when configured. Do not enter OTPs, passwords, PINs, bank credentials, or API keys into the chat.

The API accepts `POST /api/chat` with `message`, optional `language` (`auto`, `en`, `kn`, `hi`), optional UUID `conversation_id` and `request_id`, and optional compact CyberShield result `context`. It enforces 4,000-character inputs and a per-IP request limit. `POST /api/chat/reset` clears server-side history for a conversation. Retry requests reuse `request_id` to avoid duplicate turns.

Run chatbot tests using the same `python -m pytest -q` command. Tests mock the Groq client to verify request construction, model selection, conversation history, and provider failures without using a real API key. They also cover multilingual local fallback and the frontend assets. A real AI conversation requires a valid rotated key, installed `groq` package, and network access.

## API overview

- `GET /api/health`, `GET /api/dashboard`
- `POST /api/analyze/message`, `POST /api/analyze/screenshot` (multipart field `image`)
- `GET /api/simulator/scenarios`, `POST /api/simulator/progress`
- `POST /api/learning/progress`
- `GET /api/attack-chain?type=phishing|kyc|arrest`
- `GET /api/permissions`, `POST /api/permissions/analyze`
- `GET /api/quiz`, `POST /api/quiz/submit`
- `POST /api/chat`, `POST /api/chat/reset`
- `POST /api/simulator/attempt`, `POST /api/simulator/generate`
- `POST /api/attack-chain/analyze`, `POST /api/reports`
- Administrator only: `GET /api/admin/analytics`

## Data and limitations

SQLite data stays on the configured local or Render persistent disk. Chat conversations are bounded. Uploaded images are removed after processing; extracted text is stored in scrubbed form with assessment metadata. The app has user accounts and server-side role checks. Detector language identification and local fallbacks are best-effort; explicit language selection is available. Scam rules and generated guidance are limited, and wording/context can lead to missed signals. A low score never establishes safety. When configured, user descriptions sent to the scenario or chain generator are redacted for common secret patterns and sent to Groq for structured educational output. AI results remain assessments, not confirmed diagnoses.

For suspected financial cyber fraud in India, contact the bank through official channels, preserve evidence, call **1930** promptly, and report at [cybercrime.gov.in](https://cybercrime.gov.in). Other official resources are linked in the app.
