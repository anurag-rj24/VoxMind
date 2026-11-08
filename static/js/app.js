(() => {
  const root = document.documentElement;
  const themeBtn = document.getElementById("theme-toggle");
  const savedTheme = localStorage.getItem("voxmind-theme") || "dark";
  root.setAttribute("data-theme", savedTheme);

  if (themeBtn) {
    themeBtn.setAttribute("aria-pressed", String(savedTheme === "light"));
    themeBtn.addEventListener("click", () => {
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      localStorage.setItem("voxmind-theme", next);
      themeBtn.setAttribute("aria-pressed", String(next === "light"));
    });
  }

  const commandForm = document.getElementById("command-form");
  const commandInput = document.getElementById("command-input");
  const sendBtn = document.getElementById("send-command-btn");
  const voiceBtn = document.getElementById("voice-btn");
  const geminiMicBtn = document.getElementById("gemini-mic-btn");
  const loopBtn = document.getElementById("loop-btn");
  const ttsToggle = document.getElementById("tts-toggle");
  const voiceStatus = document.getElementById("voice-status");
  const liveBox = document.getElementById("live-response");
  const liveIntent = document.getElementById("live-intent");
  const liveLatency = document.getElementById("live-latency");
  const liveText = document.getElementById("live-text");
  const liveActionWrap = document.getElementById("live-action-wrap");
  const liveActionLink = document.getElementById("live-action-link");
  const liveArticles = document.getElementById("live-articles");

  let ttsEnabled = localStorage.getItem("voxmind-tts") !== "false";
  let handsFreeLoop = false;

  const setVoiceStatus = (msg) => {
    if (!voiceStatus) return;
    voiceStatus.hidden = !msg;
    voiceStatus.textContent = msg;
  };

  const speakReply = (text) => {
    if (!ttsEnabled || !text || !("speechSynthesis" in window)) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.rate = 1.03;
    window.speechSynthesis.speak(utterance);
  };

  if (ttsToggle) {
    const syncTtsBtn = () => {
      ttsToggle.setAttribute("aria-pressed", String(ttsEnabled));
      ttsToggle.textContent = ttsEnabled ? "Voice Reply: On" : "Voice Reply: Off";
    };
    syncTtsBtn();
    ttsToggle.addEventListener("click", () => {
      ttsEnabled = !ttsEnabled;
      localStorage.setItem("voxmind-tts", String(ttsEnabled));
      if (!ttsEnabled && "speechSynthesis" in window) window.speechSynthesis.cancel();
      syncTtsBtn();
    });
  }

  const renderLiveResult = ({ intent, latency = "", text, actionUrl = "", articles = [], shouldSpeak = false }) => {
    if (!liveBox) return;
    liveBox.hidden = false;
    liveIntent.textContent = intent;
    liveLatency.textContent = latency;
    liveText.textContent = text;

    liveActionWrap.hidden = !actionUrl;
    if (actionUrl) liveActionLink.href = actionUrl;

    liveArticles.innerHTML = "";
    liveArticles.hidden = !Array.isArray(articles) || articles.length === 0;
    articles.forEach((art) => {
      const li = document.createElement("li");
      const a = document.createElement("a");
      a.href = art.url || "#";
      a.target = "_blank";
      a.rel = "noopener";
      a.className = "text-link";
      a.textContent = `${art.title} (${art.source})`;
      li.appendChild(a);
      liveArticles.appendChild(li);
    });

    if (shouldSpeak) speakReply(text);
  };

  const handleExecutionPayload = (data) => {
    renderLiveResult({
      intent: data.intent,
      latency: `${data.latency_ms} ms`,
      text: data.response_text,
      actionUrl: data.action_url,
      articles: data.articles || [],
      shouldSpeak: true,
    });
    if (data.action_url && (data.intent === "WEB_OPEN" || data.intent === "MEDIA_PLAY")) {
      window.open(data.action_url, "_blank", "noopener");
    }
  };

  const runCommandAjax = async (commandText) => {
    if (!commandText || !liveBox) return;
    if (sendBtn) sendBtn.disabled = true;

    try {
      const resp = await fetch("/api/command", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ command: commandText, session_id: "web" }),
      });
      const json = await resp.json();
      if (!resp.ok || json.status !== "ok") {
        throw new Error(json.message || "Command execution failed.");
      }
      handleExecutionPayload(json.data);
    } catch (err) {
      renderLiveResult({ intent: "ERROR", text: err.message, shouldSpeak: true });
    } finally {
      if (sendBtn) sendBtn.disabled = false;
    }
  };

  if (commandForm && commandInput) {
    commandInput.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && event.isComposing) event.preventDefault();
    });

    commandForm.addEventListener("submit", (event) => {
      event.preventDefault();
      const val = commandInput.value.trim();
      if (!val) {
        commandInput.focus();
        return;
      }
      runCommandAjax(val);
    });
  }

  document.querySelectorAll(".chip[data-command]").forEach((chip) => {
    chip.addEventListener("click", () => {
      const cmd = chip.getAttribute("data-command");
      if (commandInput && cmd) {
        commandInput.value = cmd;
        runCommandAjax(cmd);
      }
    });
  });

  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (SpeechRec && voiceBtn && commandInput) {
    voiceBtn.hidden = false;
    if (loopBtn) loopBtn.hidden = false;
    const recognition = new SpeechRec();
    recognition.lang = "en-US";
    recognition.interimResults = false;

    const startListening = () => {
      try {
        voiceBtn.textContent = "Listening...";
        voiceBtn.classList.add("btn-recording");
        setVoiceStatus("Listening for your voice command...");
        recognition.start();
      } catch (_) {}
    };

    voiceBtn.addEventListener("click", () => {
      startListening();
    });

    if (loopBtn) {
      loopBtn.addEventListener("click", () => {
        handsFreeLoop = !handsFreeLoop;
        loopBtn.setAttribute("aria-pressed", String(handsFreeLoop));
        loopBtn.textContent = handsFreeLoop ? "Hands-Free Loop: On" : "Hands-Free Loop: Off";
        if (handsFreeLoop) {
          startListening();
        } else {
          recognition.stop();
          setVoiceStatus("");
        }
      });
    }

    recognition.addEventListener("result", (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript) {
        commandInput.value = transcript;
        setVoiceStatus(`Heard: "${transcript}"`);
        runCommandAjax(transcript);
      }
    });

    recognition.addEventListener("error", (event) => {
      setVoiceStatus(`Voice capture note: ${event.error}`);
      if (event.error === "not-allowed") handsFreeLoop = false;
    });

    recognition.addEventListener("end", () => {
      voiceBtn.textContent = "Speak Command";
      voiceBtn.classList.remove("btn-recording");
      if (handsFreeLoop) {
        setTimeout(() => {
          if (handsFreeLoop) startListening();
        }, 600);
      }
    });
  }

  if (navigator.mediaDevices && typeof MediaRecorder !== "undefined" && geminiMicBtn && commandInput) {
    geminiMicBtn.hidden = false;
    let recorder = null;
    let streamRef = null;
    let chunks = [];

    const stopAndSend = () => {
      if (recorder && recorder.state !== "inactive") {
        recorder.stop();
      }
    };

    geminiMicBtn.addEventListener("click", async () => {
      if (recorder && recorder.state === "recording") {
        stopAndSend();
        return;
      }
      try {
        streamRef = await navigator.mediaDevices.getUserMedia({ audio: true });
        chunks = [];
        const mimeType = MediaRecorder.isTypeSupported("audio/webm") ? "audio/webm" : "";
        recorder = mimeType ? new MediaRecorder(streamRef, { mimeType }) : new MediaRecorder(streamRef);

        recorder.addEventListener("dataavailable", (e) => {
          if (e.data && e.data.size > 0) chunks.push(e.data);
        });

        recorder.addEventListener("stop", async () => {
          geminiMicBtn.textContent = "Gemini Mic";
          geminiMicBtn.classList.remove("btn-recording");
          if (streamRef) streamRef.getTracks().forEach((t) => t.stop());

          const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
          const formData = new FormData();
          formData.append("audio", blob, "command.webm");
          formData.append("session_id", "web");
          setVoiceStatus("Sending audio to Gemini for transcription and execution...");

          try {
            const resp = await fetch("/api/voice-command", { method: "POST", body: formData });
            const json = await resp.json();
            if (!resp.ok || json.status !== "ok") {
              throw new Error(json.message || "Voice command failed.");
            }
            commandInput.value = json.data.transcript || json.data.command_text;
            setVoiceStatus(`Gemini heard: "${commandInput.value}"`);
            handleExecutionPayload(json.data);
          } catch (err) {
            setVoiceStatus("");
            renderLiveResult({ intent: "ERROR", text: err.message, shouldSpeak: true });
          }
        });

        recorder.start();
        geminiMicBtn.textContent = "Stop & Run";
        geminiMicBtn.classList.add("btn-recording");
        setVoiceStatus("Recording for Gemini... Click 'Stop & Run' when finished.");
      } catch (err) {
        setVoiceStatus(`Microphone access error: ${err.message}`);
      }
    });
  }
})();
