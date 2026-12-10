
(() => {
  const SpeechRecognition =
    window.SpeechRecognition || window.webkitSpeechRecognition;

  function setupVoiceInput(buttonId, inputId, languageId) {
    const button = document.getElementById(buttonId);
    const input = document.getElementById(inputId);
    const languageSelect = document.getElementById(languageId);
    const toast = document.getElementById("toast");

    if (!button || !input || !SpeechRecognition) return;

    let recognition;
    let listening = false;
    let manuallyStopped = false;
    let originalText = "";
    let finalTranscript = "";

    function showMessage(message) {
      if (toast) {
        toast.textContent = message;
        toast.classList.add("show");
      } else {
        alert(message);
      }
    }

    function createRecognition() {
      recognition = new SpeechRecognition();

      recognition.continuous = true;
      recognition.interimResults = true;
      recognition.maxAlternatives = 1;

      const selectedLanguage = languageSelect?.value || "auto";

      recognition.lang =
        selectedLanguage === "kn" ? "kn-IN" :
        selectedLanguage === "hi" ? "hi-IN" :
        "en-IN";

      recognition.onresult = (event) => {
        let interimTranscript = "";

        for (let i = 0; i < event.results.length; i++) {
          const transcript = event.results[i][0].transcript;

          if (event.results[i].isFinal) {
            // Build final text from the current recognition session.
            // Avoid adding the same result repeatedly.
          } else {
            interimTranscript += transcript;
          }
        }

        // Rebuild final transcript from all final results.
        finalTranscript = Array.from(event.results)
          .filter(result => result.isFinal)
          .map(result => result[0].transcript)
          .join(" ");

        const completeText = [
          originalText,
          finalTranscript,
          interimTranscript
        ].filter(Boolean).join(" ");

        input.value = completeText;
        input.dispatchEvent(new Event("input", { bubbles: true }));
      };

      recognition.onerror = (event) => {
        console.log("Voice error:", event.error);

        if (event.error === "not-allowed") {
          showMessage("Please allow microphone access in Chrome.");
        } else if (event.error === "network") {
          showMessage("Speech recognition network issue. Check your internet.");
        } else if (event.error === "no-speech") {
          showMessage("No speech detected. Please speak again.");
        } else if (event.error !== "aborted") {
          showMessage("Voice recognition error: " + event.error);
        }
      };

      recognition.onend = () => {
        if (listening && !manuallyStopped) {
          // Restart if the browser ends a continuous session.
          try {
            createRecognition();
            recognition.start();
          } catch (error) {
            listening = false;
            button.textContent = "🎙️";
            button.title = "Speak your message";
          }
        } else {
          listening = false;
          button.textContent = "🎙️";
          button.title = "Speak your message";
        }
      };
    }

    button.addEventListener("click", () => {
      if (listening) {
        manuallyStopped = true;
        listening = false;
        recognition.stop();
        button.textContent = "🎙️";
        button.title = "Speak your message";
        return;
      }

      originalText = input.value.trim();
      finalTranscript = "";
      manuallyStopped = false;
      listening = true;

      createRecognition();

      try {
        recognition.start();
        button.textContent = "⏹️";
        button.title = "Stop voice typing";
      } catch (error) {
        listening = false;
        showMessage("Please wait a moment and try again.");
      }
    });
  }

  setupVoiceInput("voiceInputBtn", "chatInput", "chatLanguage");
  setupVoiceInput("detectorVoiceBtn", "message", "language");
})();
