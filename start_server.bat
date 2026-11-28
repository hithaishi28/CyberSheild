@echo off
rem --------------------------------------------------------------
rem  CyberShield – local development starter
rem --------------------------------------------------------------
rem  1️⃣ Activate the virtual environment (backend\.venv)
rem  2️⃣ Set Flask env vars (no leading "=")
rem  3️⃣ Run Flask on 127.0.0.1:5000
rem --------------------------------------------------------------

rem ---- 1️⃣ Activate venv ----------------------------------------
call "backend\.venv\Scripts\activate.bat"

rem ---- 2️⃣ Set Flask variables -----------------------------------
set "FLASK_APP=backend.app"
set "FLASK_DEBUG=1"

rem ---- 3️⃣ Start Flask -------------------------------------------
flask run --host=127.0.0.1 --port=5000