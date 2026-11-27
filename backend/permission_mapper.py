"""Mobile permission explanations and combined awareness scoring."""

PERMISSIONS = [
    {
        "id": "camera", "name": "Camera", "severity": "Elevated", "icon": "camera",
        "allows": "Take photos and video.",
        "legit": "A camera app or video call.",
        "risk": "Unexpected recording or image capture.",
        "tip": "Allow only when using a feature that needs it.",
    },
    {
        "id": "microphone", "name": "Microphone", "severity": "Elevated", "icon": "mic",
        "allows": "Capture audio.",
        "legit": "Voice calls or recording.",
        "risk": "Audio capture beyond your expectations.",
        "tip": "Revoke access when unused; check indicators.",
    },
    {
        "id": "location", "name": "Location", "severity": "High", "icon": "map-pin",
        "allows": "Access approximate or precise location.",
        "legit": "Maps or local delivery.",
        "risk": "Tracking routines or revealing home/work.",
        "tip": "Prefer while-in-use or approximate access.",
    },
    {
        "id": "contacts", "name": "Contacts", "severity": "Elevated", "icon": "users",
        "allows": "Read or share address book entries.",
        "legit": "A calling or messaging app.",
        "risk": "Exposure of other people's contact details.",
        "tip": "Deny if contact syncing is not essential.",
    },
    {
        "id": "sms", "name": "SMS", "severity": "High", "icon": "message-square",
        "allows": "Read or send text messages, depending on platform.",
        "legit": "Default messaging apps.",
        "risk": "Exposure or misuse of verification messages.",
        "tip": "Treat SMS access as sensitive; check the app's role.",
    },
    {
        "id": "storage", "name": "Storage and Photos", "severity": "Standard", "icon": "folder",
        "allows": "View or save files and photos.",
        "legit": "A photo editor or file manager.",
        "risk": "Personal files may be exposed.",
        "tip": "Share selected photos when your device supports it.",
    },
    {
        "id": "phone", "name": "Phone", "severity": "Standard", "icon": "phone",
        "allows": "Access calling features or phone state.",
        "legit": "A dialer or call app.",
        "risk": "Call data exposure or unwanted calls.",
        "tip": "Review why a non-calling app needs this.",
    },
    {
        "id": "accessibility", "name": "Accessibility", "severity": "High", "icon": "shield-alert",
        "allows": "Observe or interact with screen content and controls.",
        "legit": "Assistive technology for users who need it.",
        "risk": "May expose screen data or enable actions.",
        "tip": "Grant only to trusted assistive apps you intentionally use.",
    },
    {
        "id": "notifications", "name": "Notifications", "severity": "Elevated", "icon": "bell",
        "allows": "Read or display notifications (access varies by OS).",
        "legit": "A companion device or notification manager.",
        "risk": "Private message previews could be visible.",
        "tip": "Limit access and hide sensitive lock-screen previews.",
    },
]


def _combination_warnings(selected_ids):
    """Flag high-risk combinations when multiple sensitive permissions are paired."""
    s = set(selected_ids)
    warnings = []
    if "accessibility" in s and ("sms" in s or "notifications" in s):
        warnings.append("Accessibility combined with SMS or Notifications can let a malicious app read OTPs and interact with banking screens.")
    if "contacts" in s and "sms" in s and "phone" in s:
        warnings.append("Contacts + SMS + Phone together expose your social graph and communication channels, a pattern seen in predatory loan/harassment apps.")
    if "camera" in s and "microphone" in s and "location" in s:
        warnings.append("Camera + Microphone + Location together allow broad physical and environmental monitoring if misused.")
    return warnings


def analyze(ids):
    """Compute awareness indicator and explanations for selected permission IDs."""
    selected = [p for p in PERMISSIONS if p["id"] in ids]
    risk = min(100, sum(14 if p["id"] in ("accessibility", "sms", "location", "microphone", "camera") else 8 for p in selected))
    return {
        "permissions": selected,
        "risk": risk,
        "category": "High" if risk >= 65 else "Medium" if risk >= 30 else "Low",
        "combination_warnings": _combination_warnings(ids),
        "recommendation": "Review each permission against the app's purpose and choose the narrowest access available.",
        "disclaimer": "A permission alone does not prove an app is malicious. Risk depends on its purpose, trustworthiness, and how it uses access.",
    }
