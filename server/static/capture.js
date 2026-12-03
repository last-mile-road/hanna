/* Phone route: front and back, client gate, admission, extraction, HANNA number.
   No dependencies. The gate thresholds are the same as Bench screen 1. */

const BLUR_MIN = 250;
const BRIGHT_MIN = 70;
const BRIGHT_MAX = 215;
const GLARE_MAX = 0.02;
const CAPTURE_LONG_EDGE = 3332;

const $ = (id) => document.getElementById(id);
const show = (id) => {
  document.querySelectorAll(".view").forEach((v) => v.classList.add("hidden"));
  $(id).classList.remove("hidden");
  window.scrollTo(0, 0);
};

let stream = null;
let track = null;
let imageCapture = null;
let shotBusy = false;
let countryCode = new URLSearchParams(location.search).get("country");
let workflows = [];
let selectedWorkflow = null;
let pages = [];
let currentIndex = 0;
let currentSide = "front";
let workflowsReady = false;
const shots = {};
let cameraInfo = {};
let captureBody = null;
let runStates = {};

/* ---------- flow ---------- */

function updateConsent() {
  $("consent-next").disabled = !$("consent").checked || !workflowsReady;
}

if (sessionStorage.getItem("hanna.consent") === "1") {
  $("consent").checked = true;
}
$("consent").addEventListener("change", (event) => {
  if (event.target.checked) sessionStorage.setItem("hanna.consent", "1");
  else sessionStorage.removeItem("hanna.consent");
  updateConsent();
});
$("consent-next").addEventListener("click", () => {
  if (!workflowsReady) return;
  if (workflows.length > 1) {
    show("view-form");
    return;
  }
  openCapture();
});

$("workflow").addEventListener("change", () => {
  selectedWorkflow = workflows.find((item) => item.id === $("workflow").value) || workflows[0];
  const note = $("workflow-note");
  if (note) note.textContent = "A frente e o verso são fotografados na mesma sessão.";
});

$("workflow-next").addEventListener("click", () => {
  selectedWorkflow = workflows.find((item) => item.id === $("workflow").value) || workflows[0];
  openCapture();
});

function openCapture() {
  if (!selectedWorkflow) return;
  pages = selectedWorkflow.pages || [];
  if (!pages.length) return;
  currentIndex = 0;
  currentSide = pages[0].id;
  Object.keys(shots).forEach((key) => delete shots[key]);
  setSideLabel();
  show("view-capture");
  startCamera();
}

if (/FBAN|FBAV|Instagram|Line\/|WhatsApp/i.test(navigator.userAgent)) {
  $("file-note").textContent = "Está a abrir dentro de outra aplicação. A câmara pode não funcionar: abra o link no Chrome ou Safari.";
  $("file-note").classList.remove("hidden");
}

/* ---------- camera ---------- */

function setStageAspect(width, height) {
  if (width && height) $("stage").style.aspectRatio = `${width} / ${height}`;
}

$("video").addEventListener("loadedmetadata", () => {
  setStageAspect($("video").videoWidth, $("video").videoHeight);
});
$("preview").addEventListener("load", () => {
  setStageAspect($("preview").naturalWidth, $("preview").naturalHeight);
});

async function startCamera() {
  if (stream) {
    $("video").srcObject = stream;
    if ($("video").videoWidth) {
      setStageAspect($("video").videoWidth, $("video").videoHeight);
    }
    $("video").classList.remove("hidden");
    $("placeholder").classList.add("hidden");
    $("btn-start").classList.add("hidden");
    $("btn-shot").classList.remove("hidden");
    return;
  }
  $("placeholder").textContent = "A abrir a câmara…";
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: {
        facingMode: { ideal: "environment" },
        width: { ideal: 3840 },
        height: { ideal: 2160 },
        aspectRatio: { ideal: 3 / 4 },
      },
      audio: false,
    });
  } catch (err) {
    $("placeholder").textContent = "Não foi possível abrir a câmara. Verifique a permissão ou use um ficheiro.";
    $("file-note").textContent = String(err && err.name === "NotAllowedError"
      ? "Permissão da câmara negada. Autorize no navegador, ou escolha um ficheiro."
      : "Câmara indisponível neste navegador. Escolha um ficheiro como alternativa.");
    $("file-note").classList.remove("hidden");
    return;
  }
  track = stream.getVideoTracks()[0];
  imageCapture = typeof ImageCapture === "function" ? new ImageCapture(track) : null;
  const video = $("video");
  video.srcObject = stream;
  if (video.videoWidth) setStageAspect(video.videoWidth, video.videoHeight);
  video.classList.remove("hidden");
  $("placeholder").classList.add("hidden");
  $("btn-start").classList.add("hidden");
  $("btn-shot").classList.remove("hidden");

  const caps = track.getCapabilities ? track.getCapabilities() : {};
  if (caps.torch) $("btn-torch").classList.remove("hidden");
  try {
    if (caps.focusMode && caps.focusMode.includes("continuous")) {
      await track.applyConstraints({ advanced: [{ focusMode: "continuous" }] });
    }
  } catch { /* the camera chooses its own focus */ }
  cameraInfo = describeCamera(caps);

  // The previous HANNA client switched the light on for the first shot.
  if (caps.torch) {
    try {
      await track.applyConstraints({ advanced: [{ torch: true }] });
      $("btn-torch").textContent = "Luz ligada";
    } catch { /* not supported at runtime */ }
  }
}

$("btn-start").addEventListener("click", startCamera);

function stopCamera() {
  if (stream) {
    stream.getTracks().forEach((item) => item.stop());
    stream = null;
    track = null;
    imageCapture = null;
  }
  $("video").srcObject = null;
  $("video").classList.add("hidden");
  $("btn-torch").classList.add("hidden");
  $("btn-torch").textContent = "Luz da câmara";
}

window.addEventListener("pagehide", stopCamera);

$("btn-torch").addEventListener("click", async () => {
  if (!track || !track.getCapabilities || !track.getCapabilities().torch) return;
  const on = $("btn-torch").textContent.includes("ligada");
  try {
    await track.applyConstraints({ advanced: [{ torch: !on }] });
    $("btn-torch").textContent = !on ? "Luz ligada" : "Luz desligada";
  } catch {
    $("side-hint").textContent = "Este telefone não permite controlar a luz da câmara.";
  }
});

$("stage").addEventListener("click", async (event) => {
  if (!track || !track.getCapabilities || $("video").classList.contains("hidden")) return;
  const caps = track.getCapabilities();
  const modes = caps.focusMode || [];
  const video = $("video");
  const videoRect = video.getBoundingClientRect();
  const x = Math.min(1, Math.max(0, (event.clientX - videoRect.left) / videoRect.width));
  const y = Math.min(1, Math.max(0, (event.clientY - videoRect.top) / videoRect.height));
  const dot = $("focus-dot");
  const stageRect = $("stage").getBoundingClientRect();
  dot.style.left = `${event.clientX - stageRect.left}px`;
  dot.style.top = `${event.clientY - stageRect.top}px`;
  dot.classList.remove("hidden");
  setTimeout(() => dot.classList.add("hidden"), 700);
  const advanced = [];
  if (caps.pointsOfInterest) advanced.push({ pointsOfInterest: [{ x, y }] });
  if (modes.includes("single-shot")) advanced.push({ focusMode: "single-shot" });
  if (!advanced.length) {
    $("side-hint").textContent = "O telefone ajusta o foco automaticamente.";
    return;
  }
  try {
    await track.applyConstraints({ advanced });
    $("side-hint").textContent = "Foco ajustado no ponto tocado.";
    setTimeout(() => {
      track.applyConstraints({ advanced: [{ focusMode: "continuous" }] }).catch(() => {});
    }, 1500);
  } catch {
    try {
      await track.applyConstraints({ advanced: [{ focusMode: "single-shot" }] });
      $("side-hint").textContent = "Foco ajustado. O telefone continua a ajustar o resto.";
    } catch {
      $("side-hint").textContent = "O telefone ajusta o foco automaticamente.";
    }
  }
});

function describeCamera(caps) {
  const settings = track && track.getSettings ? track.getSettings() : {};
  const connection = navigator.connection || {};
  return {
    user_agent: navigator.userAgent,
    platform: navigator.platform,
    language: navigator.language,
    screen: { width: screen.width, height: screen.height, dpr: window.devicePixelRatio },
    network: {
      effective_type: connection.effectiveType,
      downlink: connection.downlink,
      rtt: connection.rtt,
      save_data: connection.saveData,
    },
    camera: {
      width: settings.width,
      height: settings.height,
      frame_rate: settings.frameRate,
      facing_mode: settings.facingMode,
      torch: Boolean(caps.torch),
      focus_mode: caps.focusMode || [],
      zoom: caps.zoom || null,
    },
  };
}

/* ---------- taking a shot ---------- */

function canvasFrom(source, width, height) {
  const scale = Math.min(1, CAPTURE_LONG_EDGE / Math.max(width, height));
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  canvas.getContext("2d").drawImage(source, 0, 0, canvas.width, canvas.height);
  return canvas;
}

async function takeShot() {
  const video = $("video");
  if (shotBusy || !video.videoWidth) return;
  shotBusy = true;
  $("btn-shot").disabled = true;
  try {
    let canvas = null;
    // A still capture uses the camera's photo pipeline, not the lower-resolution
    // preview frame; fall back to the frame where ImageCapture is unavailable.
    if (imageCapture) {
      try {
        const blob = await imageCapture.takePhoto();
        const bitmap = await createImageBitmap(blob);
        canvas = canvasFrom(bitmap, bitmap.width, bitmap.height);
      } catch { /* browser or camera refused a still */ }
    }
    if (!canvas) {
      canvas = canvasFrom(video, video.videoWidth, video.videoHeight);
    }
    acceptCanvas(canvas, currentSide);
  } finally {
    shotBusy = false;
    $("btn-shot").disabled = false;
  }
}

$("btn-shot").addEventListener("click", takeShot);

$("file").addEventListener("change", async (event) => {
  const file = event.target.files && event.target.files[0];
  if (!file) return;
  const bitmap = await createImageBitmap(file);
  acceptCanvas(canvasFrom(bitmap, bitmap.width, bitmap.height), currentSide);
});

function acceptCanvas(canvas, side) {
  canvas.toBlob((blob) => {
    const gate = runGate(canvas);
    shots[side] = { canvas, blob, gate };
    $("preview").src = URL.createObjectURL(blob);
    $("preview").classList.remove("hidden");
    $("video").classList.add("hidden");
    $("btn-shot").classList.add("hidden");
    $("btn-retake").classList.remove("hidden");
    $("size-note").textContent = `Fotografia: ${Math.round(blob.size / 1024)} KB, ${canvas.width}×${canvas.height} px`;
    renderGate(gate);
    if (!gate.ok) {
      $("btn-continue").classList.add("hidden");
      $("btn-shot").classList.remove("hidden");
      return;
    }
    const allDone = pages.every((page) => shots[page.id]);
    const next = pages[currentIndex + 1];
    $("btn-continue").textContent = allDone
      ? "Rever as fotografias"
      : next ? `Fotografar ${(next.label || next.id).toLowerCase()}` : "Rever as fotografias";
    $("btn-continue").classList.remove("hidden");
  }, "image/jpeg", 0.9);
}

$("btn-retake").addEventListener("click", () => retake(currentSide));

loadWorkflows();

$("btn-continue").addEventListener("click", () => {
  if (pages.every((page) => shots[page.id])) {
    toReview();
    return;
  }
  const nextIndex = pages.findIndex((page) => !shots[page.id]);
  if (nextIndex >= 0) {
    currentIndex = nextIndex;
    currentSide = pages[currentIndex].id;
    setSideLabel();
    resetStage();
    return;
  }
  toReview();
});

function retake(side) {
  shots[side] = null;
  const index = pages.findIndex((page) => page.id === side);
  currentIndex = index >= 0 ? index : currentIndex;
  currentSide = side;
  setSideLabel();
  show("view-capture");
  resetStage();
  if (!stream || !track || track.readyState !== "live") {
    stream = null;
    track = null;
    startCamera();
  } else {
    $("video").srcObject = stream;
    $("video").play().catch(() => {});
    setStageAspect($("video").videoWidth, $("video").videoHeight);
  }
  window.scrollTo(0, 0);
}

function pageLabel(pageId) {
  const page = pages.find((item) => item.id === pageId);
  if (page && page.label) return page.label;
  if (pageId === "front") return "Frente";
  if (pageId === "back") return "Verso";
  return pageId || "Página";
}

function setSideLabel() {
  const label = pageLabel(currentSide);
  $("side-label").textContent = label;
  $("side-hint").textContent = currentSide === "back"
    ? "Vire o cartão. Coloque o verso no guia, com luz uniforme. Se estiver desfocado, toque no cartão para focar; a fotografia inteira é enviada."
    : "Coloque o cartão no guia, com luz uniforme. Se estiver desfocado, toque no cartão para focar; a fotografia inteira é enviada.";
}

function resetStage() {
  $("preview").classList.add("hidden");
  $("gate").classList.add("hidden");
  $("size-note").textContent = "";
  $("btn-continue").classList.add("hidden");
  $("btn-retake").classList.add("hidden");
  if (stream) {
    $("video").classList.remove("hidden");
    $("placeholder").classList.add("hidden");
    $("btn-start").classList.add("hidden");
    $("btn-shot").classList.remove("hidden");
  } else {
    $("video").classList.add("hidden");
    $("placeholder").classList.remove("hidden");
    $("btn-start").classList.remove("hidden");
    $("btn-shot").classList.add("hidden");
  }
}

/* ---------- the client gate ---------- */

function runGate(canvas) {
  const thumb = document.createElement("canvas");
  const ratio = 600 / Math.max(canvas.width, canvas.height);
  thumb.width = Math.round(canvas.width * ratio);
  thumb.height = Math.round(canvas.height * ratio);
  const ctx = thumb.getContext("2d", { willReadFrequently: true });
  ctx.drawImage(canvas, 0, 0, thumb.width, thumb.height);
  const { data, width, height } = ctx.getImageData(0, 0, thumb.width, thumb.height);

  const gray = new Float32Array(width * height);
  let bright = 0;
  let saturated = 0;
  for (let i = 0, p = 0; i < data.length; i += 4, p += 1) {
    const r = data[i], g = data[i + 1], b = data[i + 2];
    gray[p] = 0.299 * r + 0.587 * g + 0.114 * b;
    bright += gray[p];
    if (r >= 250 && g >= 250 && b >= 250) saturated += 1;
  }
  const brightness = bright / (width * height);
  const glare = saturated / (width * height);

  let sum = 0, sumSq = 0, n = 0;
  for (let y = 1; y < height - 1; y += 1) {
    for (let x = 1; x < width - 1; x += 1) {
      const i = y * width + x;
      const v = gray[i - 1] + gray[i + 1] + gray[i - width] + gray[i + width] - 4 * gray[i];
      sum += v; sumSq += v * v; n += 1;
    }
  }
  const mean = sum / n;
  const blur = sumSq / n - mean * mean;

  const reasons = [];
  if (blur < BLUR_MIN) reasons.push("A fotografia está desfocada. Segure o telefone firme e toque no ecrã para focar.");
  if (brightness < BRIGHT_MIN) reasons.push("Pouca luz. Aproxime-se de uma janela ou ligue a luz da câmara.");
  if (brightness > BRIGHT_MAX) reasons.push("Demasiada luz: parte do cartão está estourada.");
  if (glare > GLARE_MAX) reasons.push("Reflexo no cartão. Mude o ângulo ou desligue a luz da câmara.");
  return { blur, brightness, glare, ok: reasons.length === 0, reasons };
}

function mark(el, ok, warn) {
  el.className = ok ? "ok" : (warn ? "warn" : "bad");
  el.textContent = ok ? "OK" : (warn ? "Atenção" : "Falhou");
}

function renderGate(result) {
  $("gate").classList.remove("hidden");
  mark($("g-blur"), result.blur >= BLUR_MIN, result.blur >= BLUR_MIN * 0.7);
  mark($("g-bright"), result.brightness >= BRIGHT_MIN && result.brightness <= BRIGHT_MAX,
       result.brightness >= BRIGHT_MIN * 0.8 && result.brightness <= BRIGHT_MAX * 1.05);
  mark($("g-glare"), result.glare <= GLARE_MAX, result.glare <= GLARE_MAX * 2);
  $("gate-reason").textContent = result.reasons.join(" ");
}

/* ---------- review the photographs ---------- */

function toReview() {
  if (pages.some((page) => !shots[page.id])) return;
  const wrap = $("thumbs");
  wrap.innerHTML = "";
  pages.forEach((page) => {
    const thumb = document.createElement("div");
    thumb.className = "thumb";
    const head = document.createElement("div");
    head.className = "thumb-head";
    const title = document.createElement("strong");
    title.textContent = page.label || page.id;
    const retakeButton = document.createElement("button");
    retakeButton.className = "secondary";
    retakeButton.textContent = "Repetir";
    retakeButton.addEventListener("click", () => retake(page.id));
    head.append(title, retakeButton);
    const image = document.createElement("img");
    image.alt = page.label || page.id;
    image.src = URL.createObjectURL(shots[page.id].blob);
    thumb.append(head, image);
    wrap.appendChild(thumb);
  });
  $("send-note").textContent = "";
  $("btn-send").disabled = false;
  show("view-review");
}

$("btn-send").addEventListener("click", sendCapture);

async function sendCapture() {
  if (pages.some((page) => !shots[page.id])) return;
  // The photographs are already in memory. Release the camera and the torch
  // now, not after the upload: nothing on screen needs the stream any more.
  stopCamera();
  $("btn-send").disabled = true;
  $("btn-send").textContent = "A enviar…";
  const form = new FormData();
  pages.forEach((page) => {
    form.append("files", shots[page.id].blob, `${page.id}.jpg`);
  });
  form.append("country", countryCode);
  if (selectedWorkflow) form.append("workflow", selectedWorkflow.id);
  form.append("attested_dummy", "true");
  form.append("client", JSON.stringify(cameraInfo));

  let response;
  try {
    response = await fetch("/api/captures", { method: "POST", body: form });
  } catch {
    $("btn-send").disabled = false;
    $("btn-send").textContent = "Tentar enviar de novo";
    $("send-note").textContent = "A ligação falhou durante o envio. Verifique a rede.";
    return;
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    $("btn-send").disabled = false;
    $("btn-send").textContent = "Tentar enviar de novo";
    $("send-note").textContent = body.detail || "O servidor recusou a fotografia.";
    return;
  }
  if (body.status === "retake") {
    showAdmission(body);
    return;
  }
  captureBody = body;
  showAdmission(body);
  setTimeout(() => startProgress(body), 700);
}

function showAdmission(body) {
  show("view-admission");
  const admitted = body.status === "admitted";
  $("admission-title").textContent = admitted ? "Captura aceite" : "Repetir a fotografia";
  $("admission-message").textContent = body.message || "";
  const box = $("admission-pages");
  box.innerHTML = "";
  (body.pages || []).forEach((page) => {
    const div = document.createElement("div");
    div.className = "issue" + (page.admission === "good" ? " info" : "");
    const reasons = (page.reasons || []).join(" ");
    div.innerHTML = `<strong>${page.label || page.side || "página"}${page.rotation ? ` · ${page.rotation}°` : ""}</strong><span>${reasons || (page.admission === "good" ? "Aceite." : "")}</span>`;
    box.appendChild(div);
  });
  const actions = $("admission-actions");
  actions.innerHTML = "";
  if (!admitted) {
    pages.forEach((page) => {
      const button = document.createElement("button");
      button.className = "secondary";
      button.textContent = `Repetir ${(page.label || page.id).toLowerCase()}`;
      button.addEventListener("click", () => retake(page.id));
      actions.appendChild(button);
    });
  }
}

/* The country comes from the QR link or the field session. The page chooses a
   workflow only when the country has more than one; every workflow captures
   the whole card. */
async function loadWorkflows() {
  try {
    if (!countryCode) {
      try {
        const me = await fetch("/field/me", { cache: "no-store" });
        if (me.ok) {
          const data = await me.json();
          countryCode = data.field_user?.country_code || null;
        }
      } catch { /* not signed in as a field user */ }
    }
    if (!countryCode) {
      const response = await fetch("/api/countries", { cache: "no-store" });
      if (response.ok) {
        const body = await response.json();
        const usable = (body.countries || []).filter(
          (item) => item.has_forms && item.pack
        );
        if (usable.length) countryCode = usable[0].code;
      }
    }
    if (!countryCode) throw new Error("country");
    const response = await fetch(
      `/api/countries/${encodeURIComponent(countryCode)}/workflows`,
      { cache: "no-store" }
    );
    if (!response.ok) throw new Error("workflows");
    const body = await response.json();
    workflows = body.workflows || [];
  } catch {
    workflows = [];
  }
  if (!workflows.length) {
    // A country with no workflow declaration still captures both sides.
    workflows = [
      {
        id: "default",
        label: "Notificação e seguimento",
        pages: [
          { id: "front", label: "Frente", required: true },
          { id: "back", label: "Verso", required: true },
        ],
      },
    ];
  }
  selectedWorkflow = workflows[0];
  const select = $("workflow");
  select.innerHTML = "";
  workflows.forEach((workflow) => {
    const option = document.createElement("option");
    option.value = workflow.id;
    option.textContent = workflow.label || workflow.id;
    select.appendChild(option);
  });
  $("workflow-note").textContent = workflows.length > 1
    ? "Escolha o formulário. A frente e o verso são fotografados na mesma sessão."
    : "A frente e o verso são fotografados na mesma sessão.";
  workflowsReady = true;
  updateConsent();
}

/* ---------- extraction progress ---------- */

function startProgress(body) {
  show("view-progress");
  runStates = {};
  const wrap = $("run-panels");
  wrap.innerHTML = "";
  if (!body.runs || !body.runs.length) {
    wrap.innerHTML = `<div class="run-panel"><p class="muted">A leitura não iniciou. Tente novamente a partir da captura.</p></div>`;
    return;
  }
  body.runs.forEach((run) => {
    const panel = document.createElement("div");
    panel.className = "run-panel";
    panel.id = `run-${run.side}`;
    panel.innerHTML = `
      <h2><span>${pageLabel(run.side)}</span><span class="badge review" data-status>Em fila</span></h2>
      <p class="muted" data-detail>0 blocos</p>
      <div class="run-review hidden" data-review>
        <span class="badge review" data-review-badge>Por rever</span>
        <a class="btn-review" data-link href="#" target="_blank" rel="noopener">Rever valores</a>
      </div>`;
    wrap.appendChild(panel);
    watchRun(run, panel);
  });
  $("finalise").classList.add("hidden");
  $("case-decision").classList.add("hidden");
  $("decision-message").textContent = "";
  $("number-note").textContent = "";
}

function watchRun(run, panel) {
  let gotAny = false;
  const statusEl = panel.querySelector("[data-status]");
  const detailEl = panel.querySelector("[data-detail]");
  let done = 0;
  const es = new EventSource(run.events_url);

  const fallback = setTimeout(() => {
    if (gotAny) return;
    es.close();
    pollRun(run, panel);
  }, 3500);

  const finish = (data) => {
    clearTimeout(fallback);
    es.close();
    const validation = data.validation_status || (data.status === "failed" ? "failed" : "review");
    statusEl.textContent = validation;
    statusEl.className = `badge ${validation}`;
    const total = data.blocks_done ? `${data.blocks_done} blocos` : "leitura terminada";
    detailEl.textContent = `${total}${data.error ? " · " + data.error : ""}`;
    runStates[run.side] = data;
    revealReview(panel, data);
    maybeDecide();
  };

  es.addEventListener("status", (e) => {
    gotAny = true;
    const data = JSON.parse(e.data);
    if (data.status === "queued") { statusEl.textContent = "Em fila"; statusEl.className = "badge review"; }
    if (data.status === "running") { statusEl.textContent = "A ler"; statusEl.className = "badge review"; }
    detailEl.textContent = `${data.blocks_done || 0} blocos`;
  });
  es.addEventListener("block", () => {
    gotAny = true;
    done += 1;
    detailEl.textContent = `${done} blocos`;
  });
  es.addEventListener("verdict", (e) => {
    gotAny = true;
    finish(JSON.parse(e.data));
  });
  es.onerror = () => {
    if (!gotAny) { es.close(); pollRun(run, panel); }
  };
}

/* The review link is the next step after the reading, so it is a full-width
   button, and its badge says whether the side has been reviewed yet. */
function revealReview(panel, data) {
  const wrap = panel.querySelector("[data-review]");
  if (!wrap) return;
  wrap.classList.remove("hidden");
  const finished = Boolean(data.review && data.review.finished);
  const badge = wrap.querySelector("[data-review-badge]");
  const link = wrap.querySelector("[data-link]");
  const armed = link.getAttribute("href") && link.getAttribute("href") !== "#";
  link.classList.toggle("waiting", !armed);
  wrap.classList.toggle("confirmed", finished);
  if (finished) {
    badge.textContent = "Confirmado";
    badge.className = "badge ok";
    link.textContent = "Ver valores";
    link.classList.add("secondary-link");
  } else {
    const done = data.review && data.review.reviewed ? `${data.review.reviewed} campos revistos` : "";
    badge.textContent = done ? `Por rever · ${done}` : "Por rever";
    badge.className = "badge review";
    link.textContent = armed ? "Rever valores" : "A preparar a revisão…";
    link.classList.remove("secondary-link");
  }
}

async function pollRun(run, panel) {
  const statusEl = panel.querySelector("[data-status]");
  const detailEl = panel.querySelector("[data-detail]");
  let misses = 0;
  for (;;) {
    let data;
    try {
      const response = await fetch(`/api/runs/${run.run_id}`, { cache: "no-store" });
      if (!response.ok) throw new Error("poll");
      data = await response.json();
      misses = 0;
    } catch {
      // A phone on mobile data loses the connection for a few seconds at a
      // time. Keep polling: the run carries on on the server. Give up only
      // after five minutes without an answer.
      misses += 1;
      detailEl.textContent =
        misses < 15
          ? "A reconectar…"
          : "Sem ligação ao servidor. A tentar de novo…";
      if (misses >= 150) {
        detailEl.textContent =
          "Sem ligação ao servidor. Verifique a rede e recarregue a página.";
        return;
      }
      await new Promise((resolve) => setTimeout(resolve, 2000));
      continue;
    }
    const done = data.blocks_done || 0;
    detailEl.textContent = data.status === "queued" ? "Em fila" : `${done} blocos`;
    if (["done", "partial", "failed"].includes(data.status)) {
      const validation = data.validation_status || (data.status === "failed" ? "failed" : "review");
      statusEl.textContent = validation;
      statusEl.className = `badge ${validation}`;
      runStates[run.side] = data;
      revealReview(panel, data);
      maybeDecide();
      return;
    }
    await new Promise((resolve) => setTimeout(resolve, 2000));
  }
}

function hannaDisplay(number) {
  const digits = String(number || "").replace(/\D/g, "");
  if (digits.length !== 9) return digits;
  return `${digits.slice(0, 3)} ${digits.slice(3, 6)} ${digits.slice(6)}`;
}

async function maybeDecide() {
  if (!captureBody) return;
  if (Object.keys(runStates).length !== (captureBody.runs || []).length) return;
  let verdict;
  for (let attempt = 0; ; attempt += 1) {
    try {
      const response = await fetch(`/api/cases/${captureBody.case_id}/decision`, { cache: "no-store" });
      if (!response.ok) throw new Error("decision");
      verdict = await response.json();
      break;
    } catch {
      if (attempt >= 5) {
        $("case-decision").classList.remove("hidden");
        $("decision-message").textContent = "A decisão do caso não está disponível. Recarregue a página.";
        return;
      }
      await new Promise((resolve) => setTimeout(resolve, 2000));
    }
  }
  if ((verdict.blocking || []).length) {
    // A blocked page is corrected on the card, never reviewed. The number is
    // held until a clean photograph is read.
    showBlocked(verdict);
    return;
  }
  $("case-decision").classList.remove("hidden");
  (captureBody.runs || []).forEach((run) => {
    const panel = document.getElementById(`run-${run.side}`);
    if (!panel) return;
    const other = (captureBody.runs || []).find((item) => item.side !== run.side);
    const link = panel.querySelector("[data-link]");
    if (!verdict.review_ready) {
      link.removeAttribute("href");
      return;
    }
    link.href = `/review?run=${run.run_id}&from=capture${
      other ? `&other=${other.run_id}&otherside=${other.side}` : ""
    }`;
    if (runStates[run.side]) revealReview(panel, runStates[run.side]);
  });
  const identity = verdict.identity || {};
  const head = [];
  if (identity.number_read) {
    head.push(
      `Número HANNA lido no cartão: <strong>${hannaDisplay(identity.number_read)}</strong>` +
        (identity.number_valid === false ? " · dígito de controlo inválido" : "")
    );
  }
  const messages = (verdict.feedback || []).map((item) => item.message).filter(Boolean);

  if (verdict.already_closed) {
    // The card carries a number we already have and the case is closed. Nothing
    // new is added; the answer is the number it already has.
    (captureBody.runs || []).forEach((run) => {
      const panel = document.getElementById(`run-${run.side}`);
      const review = panel && panel.querySelector("[data-review]");
      if (review) review.classList.add("hidden");
    });
    const existing = identity.hanna_number;
    if (existing) {
      head.push(
        `Caso já notificado. Número HANNA: <strong>${hannaDisplay(existing)}</strong>`
      );
    }
    $("decision-message").innerHTML = head.concat(messages).join("<br>");
    $("finalise").classList.add("hidden");
    return;
  }

  // Finalising is the last step: the number is only offered once both sides
  // have been looked at. Until then the review buttons are the next action.
  const reviewed = (captureBody.runs || []).every(
    (run) => runStates[run.side] && runStates[run.side].review && runStates[run.side].review.finished
  );
  if (verdict.can_allocate && !reviewed) {
    head.push("Reveja a frente e o verso para poder finalizar.");
  }
  $("decision-message").innerHTML = head.concat(messages).join("<br>");
  if (verdict.can_allocate && reviewed) $("finalise").classList.remove("hidden");
  else $("finalise").classList.add("hidden");
  if (verdict.can_allocate && !reviewed) watchReviews();
}

function sideLabel(page) {
  if (page === "front" || page === "draft") return "Frente";
  if (page === "back") return "Verso";
  return page || "Página";
}

function showBlocked(verdict) {
  if (reviewWatch) {
    clearInterval(reviewWatch);
    reviewWatch = null;
  }
  show("view-blocked");
  const blocking = verdict.blocking || [];
  $("blocked-intro").textContent =
    `${blocking.length} problema(s) impedem a notificação. ` +
    "Corrija os campos assinalados na ficha e fotografe o cartão de novo.";
  const list = $("blocked-list");
  list.innerHTML = "";
  blocking.forEach((item) => {
    const card = document.createElement("article");
    card.className = "problem";
    const title = document.createElement("h2");
    title.textContent = `${sideLabel(item.page)} · ${
      item.label || item.pair_id || item.block_id || "campo"
    }`;
    card.appendChild(title);
    if (item.crop_url) {
      const image = document.createElement("img");
      image.src = item.crop_url;
      image.alt = `Recorte do campo ${item.label || item.pair_id || ""}`;
      image.addEventListener("error", () => image.remove());
      card.appendChild(image);
    }
    const message = document.createElement("p");
    message.textContent = item.message || "";
    card.appendChild(message);
    list.appendChild(card);
  });
  $("btn-rescan").focus();
}

$("btn-rescan").addEventListener("click", () => {
  stopCamera();
  location.href = "/capture";
});

$("btn-close-blocked").addEventListener("click", () => {
  stopCamera();
  if (window.opener) window.close();
  else if (history.length > 1) history.back();
  else location.href = "/";
});

/* The review opens in another tab. Poll the two runs until both are reviewed,
   so the Finalizar button appears on this screen without a reload. */
let reviewWatch = null;
function watchReviews() {
  if (reviewWatch) return;
  reviewWatch = setInterval(async () => {
    let finished = true;
    for (const run of captureBody.runs || []) {
      try {
        const response = await fetch(`/api/runs/${run.run_id}`, { cache: "no-store" });
        if (!response.ok) throw new Error("poll");
        const data = await response.json();
        runStates[run.side] = data;
        const panel = document.getElementById(`run-${run.side}`);
        if (panel) revealReview(panel, data);
        if (!(data.review && data.review.finished)) finished = false;
      } catch {
        finished = false;
      }
    }
    maybeDecide();
    if (finished) {
      clearInterval(reviewWatch);
      reviewWatch = null;
    }
  }, 4000);
}

$("btn-finalise").addEventListener("click", finalise);

$("btn-another").addEventListener("click", () => {
  // A fresh capture starts at the consent screen; nothing of this case remains
  // in the page.
  location.reload();
});

$("btn-end").addEventListener("click", () => {
  stopCamera();
  $("hanna-result").classList.add("hidden");
  $("session-end").classList.remove("hidden");
  window.scrollTo({ top: 0, behavior: "smooth" });
});

$("btn-restart").addEventListener("click", () => location.reload());

async function finalise() {
  if (!captureBody) return;
  $("btn-finalise").disabled = true;
  $("number-note").textContent = "A finalizar…";
  let response;
  try {
    response = await fetch(`/api/cases/${captureBody.case_id}/allocate`, { method: "POST" });
  } catch {
    $("btn-finalise").disabled = false;
    $("number-note").textContent = "A ligação falhou. Tente novamente.";
    return;
  }
  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    $("btn-finalise").disabled = false;
    $("number-note").textContent = body.detail || "Ainda não é possível atribuir o número.";
    return;
  }
  // The number is issued: the work on this card is over. Clear the reading and
  // review screens so nothing offers to edit values that are now fixed, and
  // give the number the whole screen.
  if (reviewWatch) {
    clearInterval(reviewWatch);
    reviewWatch = null;
  }
  $("run-panels").classList.add("hidden");
  $("case-decision").classList.add("hidden");
  $("finalise").classList.add("hidden");
  $("hanna-number").textContent = body.hanna_number_display || body.hanna_number || "";
  $("hanna-result").classList.remove("hidden");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

/* ---------- network hint ---------- */

function netHint() {
  const c = navigator.connection || {};
  if (!c.effectiveType) return;
  $("net").textContent = `Rede: ${c.effectiveType}${c.downlink ? " · ~" + c.downlink + " Mb/s" : ""}`;
}
netHint();
