"""backend/vision.py
Helper that sends an uploaded image to the Gemini 1.5‑Flash model via the Gemini‑API plugin CLI.
The plugin makes the `gemini` executable available inside the virtual‑env, and it handles authentication automatically.
"""

import json
import subprocess
from pathlib import Path
from typing import Any, Dict


def analyse_image_with_gemini(image_path: Path) -> Dict[str, Any]:
    """Send ``image_path`` to Gemini‑1.5‑Flash and return the parsed JSON response.

    The Gemini CLI is provided by the `gemini-api` plugin. It expects the image path
    via `--input` and we ask for JSON output with `--output=json`.
    """
    if not image_path.is_file():
        raise FileNotFoundError(f"Image not found: {image_path}")

    cmd = [
        "gemini",                       # Executable from the gemini‑api plugin
        "generate",
        "--model=gemini-1.5-flash",
        "--output=json",
        "--prompt=Describe the image and list any recognisable objects, people, text and potential security‑relevant cues.",
        f"--input={str(image_path)}",
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=30)
    except FileNotFoundError as exc:
        raise RuntimeError("Image vision service is not configured. Use the screenshot OCR detector instead.") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Image vision service timed out. Please try again later.") from exc

    if result.returncode != 0:
        raise RuntimeError("Image vision service could not process this image. Check its configuration and try again.")

    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Image vision service returned an invalid response. Please try again later.") from exc
