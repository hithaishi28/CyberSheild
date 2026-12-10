"""Short branching-by-choice awareness exercises (no harmful actions)."""

SCENARIOS = [
    {
        "id": "kyc",
        "title": "Fake KYC update",
        "category": "Banking & Identity",
        "difficulty": "Beginner",
        "duration": "2 min",
        "image": "/assets/images/threat-kyc.svg",
        "summary": "An urgent SMS threatens immediate account suspension unless you click a verification link.",
        "steps": [
            {
                "prompt": "A text says your bank account will be blocked today unless you verify through its link. What do you do?",
                "options": [
                    {"text": "Open the link and enter the requested details", "safe": False, "feedback": "An unsolicited threat link may lead to a lookalike form."},
                    {"text": "Ignore the link and open the bank's official app yourself", "safe": True, "feedback": "Good. Verify independently through a trusted channel."},
                    {"text": "Reply and ask the sender to prove it", "safe": False, "feedback": "A reply does not verify identity and confirms your number is active."},
                ],
            },
            {
                "prompt": "The official app shows no alert. The message sender calls and asks for an OTP to “cancel the block.”",
                "options": [
                    {"text": "Share the OTP because the app showed no alert", "safe": False, "feedback": "Never share an OTP; it may authorize access or a transaction."},
                    {"text": "End contact and call the bank using the number on your card", "safe": True, "feedback": "Correct. Use a trusted contact method and keep authentication codes private."},
                    {"text": "Send only the first half of the OTP", "safe": False, "feedback": "Any part of a verification code should remain private."},
                ],
            },
            {
                "prompt": "You verified through the bank and confirmed the message is not genuine. What next?",
                "options": [
                    {"text": "Report the message through the bank's official channel and delete it", "safe": True, "feedback": "Good. Reporting helps the provider respond; keep a copy if needed as evidence."},
                    {"text": "Forward the link to friends as a warning", "safe": False, "feedback": "Forwarding can spread the unsafe link. Share a warning without the link."},
                    {"text": "Keep chatting to find out who sent it", "safe": False, "feedback": "Further contact can expose more information. Stop engaging."},
                ],
            },
        ],
    },
    {
        "id": "arrest",
        "title": "Digital arrest scam",
        "category": "Impersonation & Fear",
        "difficulty": "Intermediate",
        "duration": "3 min",
        "image": "/assets/images/threat-arrest.jpg",
        "summary": "An impersonator on a video call claims to be law enforcement and demands secrecy and money.",
        "steps": [
            {
                "prompt": "A caller claims to be a police officer and says your ID is linked to a crime. What do you do first?",
                "options": [
                    {"text": "Stay calm, end the call, and independently verify the claim", "safe": True, "feedback": "Correct. Caller ID and claims can be spoofed; verify via official contacts."},
                    {"text": "Stay on video so they can confirm your identity", "safe": False, "feedback": "A video call is not proof of authority and can increase pressure."},
                    {"text": "Share your ID and address to clear up the confusion", "safe": False, "feedback": "Do not disclose sensitive information to an unverified caller."},
                ],
            },
            {
                "prompt": "The caller demands secrecy and says you must not talk to family or a lawyer.",
                "options": [
                    {"text": "Follow the secrecy instruction", "safe": False, "feedback": "Isolation is a pressure tactic. A legitimate process does not require this kind of secrecy."},
                    {"text": "Tell someone you trust and check through an official channel", "safe": True, "feedback": "Good. A trusted person can help you think clearly and verify the claim."},
                    {"text": "Send your bank balance to prove you have nothing to hide", "safe": False, "feedback": "Financial and personal details should not be shared with an unverified caller."},
                ],
            },
            {
                "prompt": "They demand an immediate transfer to “clear your name.”",
                "options": [
                    {"text": "Transfer a small amount to show cooperation", "safe": False, "feedback": "Do not pay. Fear-based urgent transfer demands are a major warning sign."},
                    {"text": "End the call; if money was sent, contact your bank and call 1930 promptly", "safe": True, "feedback": "Correct. Preserve call and payment details and report suspected financial fraud promptly."},
                    {"text": "Share an OTP instead of transferring money", "safe": False, "feedback": "An OTP can authorize account access or a payment. Never share it."},
                ],
            },
        ],
    },
    {
        "id": "whatsapp",
        "title": "Suspicious WhatsApp message",
        "category": "Social Engineering",
        "difficulty": "Beginner",
        "duration": "2 min",
        "image": "/assets/images/threat-phishing-alt.jpg",
        "summary": "A compromised friend account sends an enticing video link trying to spread further.",
        "steps": [
            {
                "prompt": "A familiar contact sends an unexpected message: “See this video of you!” with a link.",
                "options": [
                    {"text": "Tap the link immediately", "safe": False, "feedback": "The account could be compromised. Do not open unexpected links."},
                    {"text": "Verify with the person through another channel first", "safe": True, "feedback": "Good. Confirm unexpected messages independently."},
                    {"text": "Forward it to a group to ask if it is safe", "safe": False, "feedback": "Forwarding can spread a harmful link. Ask without redistributing it."},
                ],
            },
            {
                "prompt": "The contact says they did not send it and may have lost access to their account.",
                "options": [
                    {"text": "Tell them to use the platform's official account recovery and security steps", "safe": True, "feedback": "Correct. Use the official app or help center, and secure the account."},
                    {"text": "Ask them to send you their login code so you can help", "safe": False, "feedback": "Never request or share login codes, even when trying to help."},
                    {"text": "Try the same link on your computer instead", "safe": False, "feedback": "Changing devices does not make an unverified link safe."},
                ],
            },
            {
                "prompt": "You still have the suspicious message. What is a safer way to protect others?",
                "options": [
                    {"text": "Report it in the app and warn friends without sharing the link", "safe": True, "feedback": "Good. Reporting and a link-free warning reduce further spread."},
                    {"text": "Post the full link publicly so people can inspect it", "safe": False, "feedback": "Publishing the link may expose others to it."},
                    {"text": "Keep replying to learn more", "safe": False, "feedback": "Stop engaging with suspicious messages."},
                ],
            },
        ],
    },
    {
        "id": "app",
        "title": "Unknown application",
        "category": "Mobile & Malware",
        "difficulty": "Intermediate",
        "duration": "3 min",
        "image": "/assets/images/threat-malware.jpg",
        "summary": "A fake support agent tries to get you to sideload an APK and grant Accessibility access.",
        "steps": [
            {
                "prompt": "A caller sends an app file and asks you to install it to “fix” your bank account.",
                "options": [
                    {"text": "Decline and contact the bank using the official app or number", "safe": True, "feedback": "Correct. Do not install files sent by an unsolicited caller."},
                    {"text": "Install it because the caller knows your bank", "safe": False, "feedback": "Knowing your bank name does not verify the caller or the app."},
                    {"text": "Install it but do not open it yet", "safe": False, "feedback": "An unknown app file should not be installed."},
                ],
            },
            {
                "prompt": "The caller then asks you to enable Accessibility access and screen sharing.",
                "options": [
                    {"text": "Decline; those permissions can expose screen content and controls", "safe": True, "feedback": "Good. Grant sensitive access only to trusted apps when you intentionally need it."},
                    {"text": "Allow access temporarily while the caller watches", "safe": False, "feedback": "The caller could observe sensitive information or interact with the device."},
                    {"text": "Enable it and share an OTP to test the app", "safe": False, "feedback": "Never share OTPs, especially while a stranger can see your screen."},
                ],
            },
            {
                "prompt": "You did not install it. How should you get help with your account?",
                "options": [
                    {"text": "Use the bank's official app-store listing or known support contact", "safe": True, "feedback": "Correct. Check the developer and permissions, and use official support routes."},
                    {"text": "Ask the caller to send another version", "safe": False, "feedback": "Do not continue with an unverified caller or file."},
                    {"text": "Install it on a family member's phone first", "safe": False, "feedback": "Do not expose another device to an untrusted app."},
                ],
            },
        ],
    },
]

# Additional prevention-first scenarios are data-driven so new categories can be
# added without changing the simulator API or the original four exercises.
EXPANDED = [
    ("email-phishing","Email phishing","Phishing","A delivery notice from an unfamiliar sender asks you to review an unexpected attachment."),
    ("sms-phishing","SMS phishing","Phishing","A text message claims a service will be suspended unless you follow its link."),
    ("upi-fraud","UPI payment fraud","Payments","A caller says you must approve a collect request to receive a refund."),
    ("qr-scam","QR code scam","Payments","A buyer asks you to scan a QR code to receive money for an item you listed."),
    ("fake-job","Fake job offer","Employment","A recruiter offers unusually high pay and asks for a fee before an interview."),
    ("shopping-fraud","Online shopping fraud","Shopping","A social ad offers a popular product at a steep discount through an unfamiliar store."),
    ("investment","Fake investment scheme","Investments","A group promises guaranteed high returns if you transfer funds today."),
    ("lottery","Lottery or prize scam","Prizes","A message says you won a prize but must first pay a release fee."),
    ("support","Fake customer support","Impersonation","A search result phone number connects you to an agent asking for remote access."),
    ("impersonation","Social media impersonation","Social media","A new account using a friend's photo urgently asks you for money."),
    ("identity-theft","Identity theft","Identity","A service asks for a photo of your identity document over an unexpected chat."),
    ("otp-fraud","OTP fraud","Account security","A caller claims an OTP is needed to cancel a transaction and asks you to read it aloud."),
    ("fake-loan","Fake loan application","Loans","A lender guarantees approval and asks for sensitive documents and an advance fee."),
    ("remote-access","Remote access scam","Device security","An unsolicited support caller asks you to install a screen-sharing app."),
    ("ai-voice","AI voice impersonation","Impersonation","You receive an urgent voice message that sounds like a family member asking for money."),
    ("deepfake-video","Deepfake video scam","Impersonation","A video call appears to show a manager urgently requesting a confidential payment."),
    ("public-wifi","Public Wi-Fi risk","Privacy","A public hotspot prompts you to sign in with your email password to get access."),
    ("password-reuse","Password security incident","Account security","A breach alert says a password you reused may have been exposed."),
    ("delivery","Fake delivery notification","Delivery","A parcel text asks for a small redelivery fee through an unfamiliar link."),
    ("government","Fake government notification","Government impersonation","A notice threatens a penalty unless you pay immediately through a message link."),
    ("account-takeover","Account takeover attempt","Account security","You receive an unexpected login approval prompt while not signing in."),
]

for scenario_index, (sid, title, category, summary) in enumerate(EXPANDED):
    SCENARIOS.append({
        "id": sid, "title": title, "category": category, "difficulty": ("Beginner", "Intermediate", "Advanced")[scenario_index % 3],
        "duration": "3 min", "image": "/assets/images/feature-simulator.svg", "summary": summary,
        "steps": [
            {"prompt": summary + " What is the safest first move?", "options": [
                {"text":"Pause and verify through a trusted, independently found channel", "safe":True,"feedback":"Good. Independent verification breaks the pressure loop."},
                {"text":"Follow the request quickly so the opportunity or service is not lost", "safe":False,"feedback":"Urgency is a warning sign. Slow down before acting."},
                {"text":"Reply with personal details to learn whether it is genuine", "safe":False,"feedback":"Do not reveal information to an unverified contact."}]},
            {"prompt":"The contact asks for a code, payment, sensitive document, or access to your device. What now?", "options":[
                {"text":"Decline and keep passwords, OTPs, PINs, and remote access private", "safe":True,"feedback":"Correct. These can enable account or financial harm."},
                {"text":"Share only what seems necessary because the request sounds official", "safe":False,"feedback":"A confident tone or logo does not prove identity."},
                {"text":"Send a small amount or partial code as a test", "safe":False,"feedback":"Even a small payment or partial code can expose you to risk."}]},
            {"prompt":"You cannot independently confirm the request. How should you respond?", "options":[
                {"text":"Stop engaging, use the service's official reporting route, and save relevant evidence", "safe":True,"feedback":"Good. Report through the official app or organization and retain evidence."},
                {"text":"Forward the link or payment request to others for testing", "safe":False,"feedback":"Forwarding can spread the suspicious request."},
                {"text":"Continue the conversation until the sender admits it is a scam", "safe":False,"feedback":"More engagement may expose additional information. End contact."}]}
        ]
    })
