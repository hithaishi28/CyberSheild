"""Transparent keyword and pattern based awareness scoring, not a verdict."""
import re

RULES = [
    ("credential request", 28, [
        r"\botp\b", r"one.?time password", r"\bpassword\b", r"\bpin\b",
        r"\bcvv\b", r"\bmpin\b", r"share.{0,20}(code|otp|pin)",
    ]),
    ("urgent threat", 20, [
        r"account.{0,25}(block|suspend|expire|freeze|deactivat|terminat)",
        r"within \d+ hours?", r"\bimmediately\b", r"\burgent(?:ly)?\b",
        r"\barrest\b", r"police.{0,25}(case|arrest|warrant)", r"legal action",
    ]),
    ("payment pressure", 22, [
        r"\bpay now\b", r"transfer.{0,20}(money|fund|rupee|amount|₹|rs\.?)",
        r"fee.{0,15}(kyc|account|processing|clearance)", r"\bupi\b",
        r"refund.{0,20}fee", r"collect request", r"scan.{0,15}qr",
        r"enter.{0,15}pin.{0,15}receive",
    ]),
    ("suspicious link", 22, [
        r"https?://\S+", r"www\.\S+", r"\bbit\.[l1]y\b", r"\btinyurl\b",
        r"\brb\.gy\b", r"\bis\.gd\b", r"click.{0,20}link",
        r"(?:sbi|hdfc|icici|axis|paytm|phonepe|gpay|kyc)[-_][a-z0-9-]+\.[a-z]{2,}",
    ]),
    ("KYC/account verification", 16, [
        r"\bkyc\b", r"\bre-?kyc\b", r"verify.{0,20}(account|bank|identity|pan|aadhaar)",
        r"update.{0,15}(aadhaar|pan|kyc)",
    ]),
    ("remote access or app install", 22, [
        r"install.{0,20}(app|application|apk)", r"\banydesk\b", r"\bteamviewer\b",
        r"\bquicksupport\b", r"\brustdesk\b", r"screen.?share", r"\baccessibility\b",
    ]),
    ("fear, isolation, or impersonation", 15, [
        r"do not tell", r"keep.{0,10}secret", r"digital arrest",
        r"video call.{0,20}police", r"\b(?:trai|cbi|ncb|customs|fedex)\b.{0,25}(?:case|parcel|seize|suspend|block)",
    ]),
    ("reward or job lure", 16, [
        r"won.{0,15}(?:lottery|prize|reward|cashback)", r"claim.{0,15}(?:prize|reward|bonus)",
        r"(?:selected|limited.?time|hurry|offer valid).{0,35}(?:reward|prize|cashback|offer)",
        r"(?:part.?time|daily).{0,15}(?:job|income|earning)", r"telegram.{0,15}task",
    ]),
]

# OCR frequently confuses the lowercase "l" in bit.ly with "1".  Recognise
# that common short-link form for display and awareness scoring, while keeping
# it non-clickable in the UI.
URL_PATTERN = re.compile(r"(?:https?://|www\.)[^\s<>\"']+|\bbit\.[l1]y(?:/[^\s<>\"']*)?", re.IGNORECASE)


def _extract_urls(text):
    """Return unique URL-like strings found in text without making them active links."""
    seen = []
    for match in URL_PATTERN.findall(text):
        cleaned = match.rstrip(".,;:!?)")
        if cleaned and cleaned not in seen:
            seen.append(cleaned)
    return seen[:8]


def assess(text):
    """Score visible scam indicators and return structured awareness metadata."""
    text = (text or "").strip()
    if len(text) < 4:
        raise ValueError("Please provide at least four characters to analyze.")
    lower = text.lower()
    indicators, reasons, matched_terms, rule_matches = [], [], [], []
    score = 0

    for label, weight, patterns in RULES:
        hits = []
        for p in patterns:
            for m in re.finditer(p, lower):
                snippet = text[m.start():m.end()].strip()
                if snippet and snippet not in hits:
                    hits.append(snippet)
        if hits:
            indicators.append(label)
            reasons.append(f"The message contains a {label} signal.")
            score += weight
            rule_matches.append({"label": label, "weight": weight, "matches": hits[:4]})
            for item in hits[:4]:
                if item not in matched_terms:
                    matched_terms.append(item)

    # Common Hindi / Kannada / Romanized cues; scoring is deliberately conservative and additive.
    regional = {
        "credential or payment pressure": [
            "ओटीपी", "पासवर्ड", "तुरंत पैसे", "खाता बंद", "गिरफ्तार", "केवाईसी", "लिंक पर क्लिक",
            "पैसे भेजें", "डिजिटल अरेस्ट",
            "ಕೆವೈಸಿ", "ಒಟಿಪಿ", "ಖಾತೆ ನಿರ್ಬಂಧ", "ಹಣ ಕಳುಹಿಸಿ", "ಬಂಧನ", "ಲಿಂಕ್ ಒತ್ತಿ", "ಪಾಸ್‌ವರ್ಡ್",
            "otp bhejo", "khata band", "paise bhejo", "kyc maadi", "khate block", "otp heli",
        ],
    }
    regional_hits = [term for term in regional["credential or payment pressure"] if term.lower() in lower]
    if regional_hits:
        indicators.append("credential or payment pressure (regional-language cue)")
        reasons.append("A regional-language credential, threat, or payment cue was found.")
        score += 24
        rule_matches.append({"label": "regional-language cue", "weight": 24, "matches": regional_hits[:4]})
        for item in regional_hits[:4]:
            if item not in matched_terms:
                matched_terms.append(item)

    score = min(100, score)
    category = "Critical" if score >= 80 else "High" if score >= 55 else "Medium" if score >= 30 else "Low"
    actions = (
        [
            "Do not click links, scan unknown QR codes, or reply.",
            "Never share OTPs, PINs, passwords, or screen access.",
            "Verify independently using the official app or a number you already trust.",
        ]
        if score >= 30
        else [
            "Pause and verify unexpected requests through official channels.",
            "Never share an OTP, PIN, or password.",
        ]
    )
    return {
        "score": score,
        "category": category,
        "indicators": indicators,
        "matched_terms": matched_terms[:12],
        "rule_matches": rule_matches,
        "urls": _extract_urls(text),
        "reasons": reasons or ["No common warning patterns were detected. This does not prove a message is safe."],
        "actions": actions,
        "disclaimer": "An awareness indicator based on visible text patterns, not a guaranteed scam verdict. Scammers change their wording; verify independently.",
    }
