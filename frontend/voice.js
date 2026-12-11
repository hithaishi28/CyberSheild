
(() => {
  console.log("CyberShield voice.js loaded");

  const SpeechRecognition =
    window.SpeechRecognition || window.webkitSpeechRecognition;

  function setupVoiceInput(buttonId, inputId, languageId) {
    const button = document.getElementById(buttonId);
    const input = document.getElementById(inputId);
    const languageSelect = document.getElementById(languageId);
    const toast = document.getElementById("toast");

    if (!button || !input) {
      console.warn("Voice elements not found:", buttonId, inputId);
      return;
    }

    if (!SpeechRecognition) {
      console.error("Speech Recognition is not supported by this browser.");
      button.disabled = true;
      button.title = "Speech recognition is not supported";
      return;
    }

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

      console.log("Recognition language:", recognition.lang);

      recognition.onstart = () => {
        console.log("Recognition started");
      };

      recognition.onaudiostart = () => {
        console.log("Microphone audio received");
      };

      recognition.onspeechstart = () => {
        console.log("Speech detected");
      };

      recognition.onspeechend = () => {
        console.log("Speech ended");
      };

      recognition.onaudioend = () => {
        console.log("Microphone audio ended");
      };

      recognition.onresult = (event) => {
        console.log("Speech result received:", event.results);

        let interimTranscript = "";

        finalTranscript = Array.from(event.results)
          .filter(result => result.isFinal)
          .map(result => result[0].transcript)
          .join(" ");

        for (let i = 0; i < event.results.length; i++) {
          if (!event.results[i].isFinal) {
            interimTranscript += event.results[i][0].transcript;
          }
        }

        const completeText = [
          originalText,
          finalTranscript,
          interimTranscript
        ].filter(Boolean).join(" ");

        input.value = completeText;
        input.dispatchEvent(new Event("input", { bubbles: true }));
      };

      recognition.onerror = (event) => {
        console.error("Voice recognition error:", event.error);

        if (event.error === "not-allowed" ||
            event.error === "service-not-allowed") {
          listening = false;
          manuallyStopped = true;
          showMessage("Please allow microphone access in Chrome.");
        } else if (event.error === "network") {
          listening = false;
          manuallyStopped = true;
          showMessage("Speech recognition network issue. Check your internet.");
        } else if (event.error === "no-speech") {
          console.log("No speech detected. Keep speaking or try again.");
        } else if (event.error !== "aborted") {
          listening = false;
          manuallyStopped = true;
          showMessage("Voice recognition error: " + event.error);
        }
      };

      recognition.onend = () => {
        console.log("Recognition ended");

        if (listening && !manuallyStopped) {
          console.log("Restarting speech recognition");

          try {
            createRecognition();
            recognition.start();
          } catch (error) {
            console.error("Recognition restart failed:", error);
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

        if (recognition) {
          recognition.stop();
        }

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

        console.log("Microphone button clicked");
      } catch (error) {
        console.error("Recognition start failed:", error);

        listening = false;
        button.textContent = "🎙️";
        button.title = "Speak your message";

        showMessage("Please wait a moment and try again.");
      }
    });
  }

  setupVoiceInput("voiceInputBtn", "chatInput", "chatLanguage");
  setupVoiceInput("detectorVoiceBtn", "message", "language");
})();
