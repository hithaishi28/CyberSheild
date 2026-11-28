from types import SimpleNamespace

from backend import chatbot


def test_missing_key_uses_labeled_multilingual_local_fallback(client, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    cases = [
        ("Is it safe to share my OTP?", "auto", "English"),
        ("ನನಗೆ OTP ಕೇಳಿದ್ದಾರೆ, ಏನು ಮಾಡಬೇಕು?", "auto", "Kannada"),
        ("Mujhe digital arrest ka phone aaya hai, kya karna chahiye?", "auto", "Hindi"),
        ("OTP request ಬಂದಿದೆ, en madbeku?", "auto", "Kannada"),
        ("Mujhe KYC link मिला है, what should I do?", "auto", "Hindi"),
        ("Is it safe to share my OTP?", "kn", "Kannada"),
    ]
    for message, language, expected in cases:
        response = client.post("/api/chat", json={"message":message,"language":language})
        assert response.status_code == 200
        body = response.get_json()
        assert body["success"] is True
        assert body["source"] == "local_fallback"
        assert body["language"] == expected
        assert body["notice"] and body["response"]
        assert body["conversation_id"]


def test_unconfigured_ai_for_unknown_question_is_honest(client, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    response = client.post("/api/chat", json={"message":"Can you analyze this complex tax regulation for me?"})
    assert response.status_code == 503
    body = response.get_json()
    assert body["success"] is False
    assert body["code"] == "groq_not_configured"
    assert "GROQ_API_KEY" in body["error"]


def test_empty_long_invalid_payload_and_context_validation(client, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert client.post("/api/chat", json={"message":"  "}).status_code == 400
    assert client.post("/api/chat", json={"message":"x"*(chatbot.MAX_MESSAGE_CHARS+1)}).status_code == 413
    assert client.post("/api/chat", json={"message":"hello", "language":[]}).status_code == 400
    assert client.post("/api/chat", json={"message":"OTP?", "context":[]}).status_code == 400
    assert client.post("/api/chat", data="{bad", content_type="application/json").status_code == 400
    assert client.post("/api/chat", json={"message":"OTP?", "conversation_id":"not-a-uuid"}).status_code == 400


def test_groq_request_uses_model_prompt_language_context_and_history(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key-only")
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")
    calls=[]
    def create(**kwargs):
        calls.append(kwargs)
        text="ನಿಮ್ಮ ಹಿಂದಿನ ಪ್ರಶ್ನೆಯ ಕುರಿತು: ಅಧಿಕೃತ ಬ್ಯಾಂಕ್ ಆ್ಯಪ್‌ನಲ್ಲಿ ಪರಿಶೀಲಿಸಿ." if len(calls)>1 else "ಫಿಶಿಂಗ್ ಸಂದೇಶಗಳಲ್ಲಿ ತುರ್ತು ಒತ್ತಡ ಮತ್ತು ಅನುಮಾನಾಸ್ಪದ ಲಿಂಕ್ ಇರಬಹುದು."
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))])
    fake=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(chatbot, "_groq_client", lambda key: fake)
    cid="8d3b8486-e5f5-4b9b-8f5e-8342098bed36"
    first=client.post("/api/chat", json={"message":"ಫಿಶಿಂಗ್ ಎಂದರೇನು?","language":"auto","conversation_id":cid,
         "request_id":"9da53f8e-ec8e-49b8-9ed0-0c68eaed39e5","context":{"kind":"scam_analysis","score":68,"category":"High","indicators":["urgent request"]}})
    assert first.status_code == 200 and first.get_json()["source"] == "groq"
    assert first.get_json()["model"] == "openai/gpt-oss-120b" and first.get_json()["language"] == "Kannada"
    assert "Respond in Kannada" in calls[0]["messages"][0]["content"]
    assert "scam_analysis" in calls[0]["messages"][1]["content"]
    duplicate=client.post("/api/chat", json={"message":"different retry text", "language":"auto","conversation_id":cid,
         "request_id":"9da53f8e-ec8e-49b8-9ed0-0c68eaed39e5"})
    assert duplicate.get_json()["response"] == first.get_json()["response"]
    assert len(calls) == 1
    second=client.post("/api/chat", json={"message":"ಅದನ್ನು ಹೇಗೆ ಗುರುತಿಸಲಿ?","language":"auto","conversation_id":cid,
         "request_id":"6d9c865a-05a3-45b5-bfd4-a056812cc05a"})
    assert second.status_code == 200
    assert any(m["role"]=="assistant" and "ಫಿಶಿಂಗ್" in m["content"] for m in calls[1]["messages"])
    assert len(calls[1]["messages"]) <= 15


def test_groq_model_errors_are_reported_and_fallback_is_labeled(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake-secret-for-test")
    def fail(_):
        exc=RuntimeError("model `not-a-model` is unavailable for this project")
        exc.status_code=404
        exc.body={"error":{"message":"model not found"}}
        raise exc
    monkeypatch.setattr(chatbot, "_groq_client", fail)
    fallback=client.post("/api/chat", json={"message":"My account was scammed and money was sent"})
    assert fallback.status_code == 200
    assert fallback.get_json()["source"] == "local_fallback"
    assert "HTTP 404" in fallback.get_json()["notice"]
    unsupported=client.post("/api/chat", json={"message":"Can you explain a topic unrelated to cybersecurity?"})
    assert unsupported.status_code == 502
    assert "HTTP 404" in unsupported.get_json()["error"]
    assert "fake-secret-for-test" not in str(unsupported.get_json())


def test_chat_discloses_truncated_model_response(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kwargs:
        SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="Partial answer"), finish_reason="length")]))))
    monkeypatch.setattr(chatbot, "_groq_client", lambda key: fake)
    response = client.post("/api/chat", json={"message": "Explain phishing"})
    assert response.status_code == 200
    assert "continuation limit" in response.get_json()["notice"]


def test_chat_automatically_continues_truncated_reply(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    calls = []
    def create(**kwargs):
        calls.append(kwargs)
        first = len(calls) == 1
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="Part one" if first else "Part two."), finish_reason="length" if first else "stop")])
    monkeypatch.setattr(chatbot, "_groq_client", lambda key: SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create))))
    response = client.post("/api/chat", json={"message": "Explain phishing"})
    assert response.status_code == 200
    assert response.get_json()["response"] == "Part one\n\nPart two."
    assert len(calls) == 2 and calls[1]["messages"][-1]["role"] == "user"
    assert "notice" not in response.get_json()


def test_chat_history_reset_rate_limit_and_frontend_assets(client, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    for asset in ("chatbot.js", "chatbot.css"):
        assert client.get("/"+asset).status_code == 200
    message={"message":"Can I share an OTP?","conversation_id":"7b58e88e-f1c9-4ddc-90e6-97955959c938",
             "request_id":"2b1d10c0-9f0b-471f-8320-24f1a4948f5a"}
    assert client.post("/api/chat", json=message).status_code == 200
    assert client.post("/api/chat/reset", json={"conversation_id":message["conversation_id"]}).get_json()["cleared"] is True
    assert client.get("/api/health").status_code == 200
    chatbot.rate_limiter.clear()
    client.application.config["CHAT_RATE_LIMIT_PER_MINUTE"]=2
    client.post("/api/chat", json={"message":"OTP?"})
    client.post("/api/chat", json={"message":"password?"})
    limited=client.post("/api/chat", json={"message":"KYC?"})
    assert limited.status_code == 429 and limited.headers.get("Retry-After")


def test_conversation_store_bounds_history_and_expires_by_idle_time(monkeypatch):
    store=chatbot.ConversationStore()
    cid="5b8eaeb1-2c09-49aa-ab54-6abbb2b21d17"
    history=[{"role":"user" if i%2==0 else "assistant","content":str(i)} for i in range(20)]
    store.save(cid,history,"English","b195731e-d255-4607-af40-24590ef4d479",{"ok":True})
    saved,language=store.get(cid)
    assert len(saved)==chatbot.MAX_HISTORY_MESSAGES and language=="English"
    assert saved[0]["content"]=="8" and saved[-1]["content"]=="19"
    assert store.reset(cid) is True
