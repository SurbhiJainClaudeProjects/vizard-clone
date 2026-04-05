/* Vizard Clone — frontend state machine */

const STAGES = {
  downloading: { idx: 0, label: "Download" },
  transcribing: { idx: 1, label: "Transcribe" },
  analyzing:    { idx: 2, label: "Analyze" },
  rendering:    { idx: 3, label: "Render" },
  done:         { idx: 3, label: "Done" },
};

let socket = null;
let currentJobId = null;
let selectedStyle = "bold_white";

// ── DOM refs ──
const screens = {
  input:    document.getElementById("screen-input"),
  progress: document.getElementById("screen-progress"),
  results:  document.getElementById("screen-results"),
};

const urlInput      = document.getElementById("url-input");
const submitBtn     = document.getElementById("submit-btn");
const progressFill  = document.getElementById("progress-fill");
const progressPct   = document.getElementById("progress-pct");
const progressSub   = document.getElementById("progress-sub");
const cancelBtn     = document.getElementById("cancel-btn");
const clipsGrid     = document.getElementById("clips-grid");
const toastEl       = document.getElementById("toast");

// ── Utility ──
function showScreen(name) {
  Object.values(screens).forEach(s => s.classList.remove("active"));
  screens[name].classList.add("active");
}

function showToast(msg, duration = 5000) {
  toastEl.textContent = msg;
  toastEl.classList.add("show");
  setTimeout(() => toastEl.classList.remove("show"), duration);
}

function formatDuration(seconds) {
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${s.toString().padStart(2, "0")}`;
}

function isValidUrl(url) {
  return /^https?:\/\/.+/.test(url.trim());
}

// ── Style selection ──
function selectStyle(id, container) {
  selectedStyle = id;
  container.querySelectorAll(".style-card").forEach(c => {
    c.classList.toggle("selected", c.dataset.styleId === id);
  });
}

function buildStyleGrid(containerId, initialSelected) {
  const container = document.getElementById(containerId);
  if (!container) return;

  const presets = [
    { id: "bold_white",  label: "Bold Classic",  previewClass: "preview-bold_white",  sample: "HE<span>SAID</span>" },
    { id: "tiktok",      label: "TikTok Style",   previewClass: "preview-tiktok",       sample: "HE<span>SAID</span>" },
    { id: "minimal",     label: "Minimal Clean",  previewClass: "preview-minimal",      sample: "he <span>said</span>" },
    { id: "cinematic",   label: "Cinematic",       previewClass: "preview-cinematic",    sample: "HE <span>SAID</span>" },
  ];

  container.innerHTML = "";
  presets.forEach(p => {
    const card = document.createElement("div");
    card.className = "style-card" + (p.id === initialSelected ? " selected" : "");
    card.dataset.styleId = p.id;
    card.innerHTML = `
      <div class="preview ${p.previewClass}">${p.sample}</div>
      <div class="style-name">${p.label}</div>
    `;
    card.addEventListener("click", () => selectStyle(p.id, container));
    container.appendChild(card);
  });
}

// ── Steps indicator ──
function updateSteps(stage) {
  const stepEls = document.querySelectorAll(".step");
  const activeIdx = STAGES[stage]?.idx ?? -1;
  stepEls.forEach((el, i) => {
    el.classList.remove("done", "active");
    if (i < activeIdx) el.classList.add("done");
    else if (i === activeIdx) el.classList.add("active");
  });
}

// ── Socket.IO ──
function connectSocket(jobId) {
  if (socket) {
    socket.disconnect();
  }
  socket = io();

  socket.on("connect", () => {
    socket.emit("join_job", { job_id: jobId });
  });

  socket.on("progress", (data) => {
    const pct = data.pct || 0;
    progressFill.style.width = pct + "%";
    progressPct.textContent = pct + "%";
    progressSub.textContent = data.message || "";
    updateSteps(data.stage);
  });

  socket.on("clips_ready", (clips) => {
    renderClips(clips);
    showScreen("results");
    if (socket) socket.disconnect();
  });

  socket.on("job_error", (data) => {
    showToast("Error: " + (data.message || "Unknown error"));
    showScreen("input");
    if (socket) socket.disconnect();
  });

  socket.on("disconnect", () => {});
}

// ── Submit ──
submitBtn.addEventListener("click", async () => {
  const url = urlInput.value.trim();
  if (!isValidUrl(url)) {
    urlInput.classList.add("invalid");
    showToast("Please enter a valid video URL.");
    return;
  }

  submitBtn.disabled = true;
  submitBtn.textContent = "Submitting...";

  try {
    const res = await fetch("/api/submit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url, style_id: selectedStyle }),
    });
    const data = await res.json();
    if (!res.ok || data.error) {
      throw new Error(data.error || "Submission failed");
    }
    currentJobId = data.job_id;
    showScreen("progress");
    progressFill.style.width = "0%";
    progressPct.textContent = "0%";
    progressSub.textContent = "Starting...";
    updateSteps("downloading");
    connectSocket(currentJobId);
  } catch (e) {
    showToast(e.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Generate Clips";
  }
});

// ── URL input validation ──
urlInput.addEventListener("input", () => {
  const v = urlInput.value.trim();
  urlInput.classList.remove("valid", "invalid");
  if (v.length > 5) {
    urlInput.classList.add(isValidUrl(v) ? "valid" : "invalid");
  }
});

// ── Cancel ──
cancelBtn.addEventListener("click", async () => {
  if (currentJobId) {
    await fetch(`/api/job/${currentJobId}`, { method: "DELETE" });
  }
  if (socket) socket.disconnect();
  showScreen("input");
});

// ── Render clips ──
function renderClips(clips) {
  clipsGrid.innerHTML = "";
  clips.forEach(clip => {
    const card = document.createElement("div");
    card.className = "clip-card";
    card.innerHTML = `
      <video class="clip-video" src="${clip.preview_url}" controls preload="metadata"></video>
      <div class="clip-info">
        <div class="clip-meta">
          <span class="clip-duration">${formatDuration(clip.duration)}</span>
          <span class="clip-score">Score ${Math.round(clip.score * 100)}%</span>
        </div>
        <p class="clip-excerpt">"${clip.title_excerpt}..."</p>
        <a class="btn-download" href="${clip.preview_url}" download="${clip.filename}">
          Download Clip ${clip.clip_id + 1}
        </a>
      </div>
    `;
    clipsGrid.appendChild(card);
  });
}

// ── Start over ──
document.getElementById("btn-start-over").addEventListener("click", () => {
  if (currentJobId) {
    fetch(`/api/job/${currentJobId}`, { method: "DELETE" }).catch(() => {});
    currentJobId = null;
  }
  urlInput.value = "";
  urlInput.classList.remove("valid", "invalid");
  showScreen("input");
});

// ── Re-style ──
document.getElementById("btn-restyle").addEventListener("click", async () => {
  if (!currentJobId) return;
  const reStyleId = selectedStyle;

  document.getElementById("btn-restyle").disabled = true;
  try {
    const res = await fetch(`/api/job/${currentJobId}/rerender`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ style_id: reStyleId }),
    });
    const data = await res.json();
    if (!res.ok || data.error) throw new Error(data.error || "Failed");

    showScreen("progress");
    progressFill.style.width = "70%";
    progressPct.textContent = "70%";
    progressSub.textContent = "Re-rendering with new style...";
    updateSteps("rendering");
    connectSocket(currentJobId);
  } catch (e) {
    showToast(e.message);
  } finally {
    document.getElementById("btn-restyle").disabled = false;
  }
});

// ── Init ──
buildStyleGrid("style-grid-input", selectedStyle);
buildStyleGrid("style-grid-results", selectedStyle);
showScreen("input");
