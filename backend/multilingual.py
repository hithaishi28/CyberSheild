"""Best-effort language ID without translating user content externally."""
import re
try:
    from langdetect import detect
except ImportError:
    detect = None

def identify(text, requested="auto"):
    if requested and requested.lower() != "auto":
        return {"en":"English", "hi":"Hindi", "kn":"Kannada"}.get(requested.lower(), requested)
    if any("\u0c80" <= c <= "\u0cff" for c in text): return "Kannada"
    if any("\u0900" <= c <= "\u097f" for c in text): return "Hindi"
    if detect:
        try:
            code = detect(text)
            return {"en":"English", "hi":"Hindi", "kn":"Kannada"}.get(code, f"Other ({code})")
        except Exception: pass
    if re.search(r"[A-Za-z]", text): return "English"
    return "Unknown"
