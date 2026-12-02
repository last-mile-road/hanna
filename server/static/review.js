/* Review screen. The value is an input where it sits, and everything you touch is saved
   as you go — no Save button to forget. Tables mirror the printed card. */

const $ = (id) => document.getElementById(id);
const runId = new URLSearchParams(location.search).get("run");
const from = new URLSearchParams(location.search).get("from");
const otherRun = new URLSearchParams(location.search).get("other");
const otherSide = new URLSearchParams(location.search).get("otherside");

const BLOCK_LABELS = {
  general_demographic: "Identificação",
  classification: "Classificação",
  clinical_history: "História clínica",
  skin_patch: "Manchas na pele",
  hand_feet_assessment: "Mãos e pés",
  nerve_assessment: "Nervos",
  def_exam: "Grau de incapacidade",
  treatment_follow: "Tratamento",
};

const STATUS_LABEL = {
  review: "por rever",
  blocked: "bloqueado",
  ok: "ok",
  failed: "falhou",
  partial: "parcial",
  done: "lido",
};

let data = null;
let requiredIds = new Set();
let devMode = localStorage.getItem("hanna.devMode") === "on";
let blockedOnly = false;
const decisions = new Map();   // pair_id -> {mode, value}
const timers = new Map();      // pair_id -> debounce
let saveQueue = Promise.resolve();
const pairsById = new Map();

if (!runId) {
  $("loading").textContent = "Falta o identificador da análise (?run=…).";
} else {
  load();
}

$("dev-mode").checked = devMode;
document.body.classList.toggle("show-dev", devMode);
$("blocked-only").addEventListener("click", () => {
  blockedOnly = !blockedOnly;
  document.body.classList.toggle("blocked-only", blockedOnly);
  $("blocked-only").textContent = blockedOnly ? "Mostrar todos" : "Só bloqueios";
});

$("dev-mode").addEventListener("change", (event) => {
  devMode = event.target.checked;
  localStorage.setItem("hanna.devMode", devMode ? "on" : "off");
  document.body.classList.toggle("show-dev", devMode);
  // The location card keeps developer detail (score, service, reason), so it must be
  // rebuilt when the toggle moves rather than only restyled.
  const current = $("sections").querySelector(".location");
  if (current && data) current.replaceWith(renderLocation() || document.createElement("div"));
  updateProgress();
});

async function load() {
  const response = await fetch(`/api/runs/${runId}/review`, { cache: "no-store" });
  if (!response.ok) {
    $("loading").textContent = "Não foi possível carregar esta análise.";
    return;
  }
  data = await response.json();
  requiredIds = new Set(data.required_review || []);
  data.blocks.forEach((block) =>
    block.pairs.forEach((pair) => {
      pairsById.set(pair.pair_id, pair);
      // A review that was already started is restored, so a reload does not
      // ask the clinician to look at every value again.
      if (pair.review_mode) {
        decisions.set(pair.pair_id, {
          mode: pair.review_mode,
          value: pair.reviewed_value ?? null,
        });
      }
    })
  );
  $("loading").classList.add("hidden");
  $("topline").classList.remove("hidden");
  $("review-summary").classList.remove("hidden");
  const badge = $("verdict-badge");
  badge.className = `badge ${data.validation_status || "review"}`;
  badge.textContent = STATUS_LABEL[data.validation_status] || data.validation_status || data.status;
  const blocking = (data.issues || []).filter((issue) => issue.severity === "blocking");
  blockedOnly = data.validation_status === "blocked" && blocking.length > 0;
  $("blocked-only").classList.toggle("hidden", blocking.length === 0);
  $("blocking-banner").classList.toggle("hidden", !blockedOnly);
  if (blocking.length) {
    $("blocking-banner").innerHTML =
      `${blocking.length} campo(s) bloqueante(s). Corrija os assinalados e digitalize de novo. ` +
      '<a href="/capture">Fotografar de novo</a>';
  }
  if (!data.blocks.length) {
    const empty = $("empty-review");
    empty.classList.remove("hidden");
    empty.textContent = blocking.length
      ? "Não há campos para rever. Esta leitura está bloqueada: corrija a ficha e fotografe de novo."
      : "Nada a verificar neste lado. As colunas de seguimento sem data não são verificadas.";
  }
  render();
  const firstIssue = document.querySelector(".has-issue");
  $("next-issue").classList.toggle("hidden", !firstIssue);
  $("next-issue").addEventListener("click", () =>
    document.querySelector(".has-issue")?.scrollIntoView({ behavior: "smooth", block: "center" }));
}

function hasValue(pair) {
  const value = pair && pair.value;
  if (value === null || value === undefined) return false;
  const text = String(value).trim();
  return text !== "" && text !== "[]";
}

function countable(pair) {
  if (!pair || pair.confirmed) return false;
  if (pair.dev_only && !devMode) return false;
  return (
    hasValue(pair) ||
    Boolean(pair.issue) ||
    requiredIds.has(pair.pair_id) ||
    decisions.has(pair.pair_id)
  );
}

function countableInBlock(block) {
  return (block.pairs || []).filter(countable);
}

function allCountable() {
  return data.blocks.flatMap(countableInBlock);
}

function correctionsIn(pairs) {
  return pairs.filter((pair) => decisions.get(pair.pair_id)?.mode === "corrected").length;
}

/* ---------- location card ---------- */

const LEVEL_LABEL = {
  facility: "unidade sanitária",
  locality: "localidade",
  administrative_post: "posto administrativo",
  district: "distrito",
  province: "província",
  service: "serviço",
};

const LEVEL_ORDER = ["province", "district", "administrative_post", "locality", "facility"];

/* The matched level plus one level up, which is the context a clinician needs to judge it:
   "Balama › Impiri" for a facility match, "Cabo Delgado › Balama" for a district one. */
function contextNames(chain, level) {
  if (!chain) return { parent: null, matched: null };
  const index = Math.max(0, LEVEL_ORDER.indexOf(level));
  let matched = null;
  let parent = null;
  for (let i = Math.min(index, LEVEL_ORDER.length - 1); i >= 0; i -= 1) {
    if (chain[LEVEL_ORDER[i]]) {
      matched = { level: LEVEL_ORDER[i], name: chain[LEVEL_ORDER[i]] };
      break;
    }
  }
  const from = matched ? LEVEL_ORDER.indexOf(matched.level) - 1 : index - 1;
  for (let i = from; i >= 0; i -= 1) {
    if (chain[LEVEL_ORDER[i]]) {
      parent = { level: LEVEL_ORDER[i], name: chain[LEVEL_ORDER[i]] };
      break;
    }
  }
  return { parent, matched };
}

function precisionText(metres) {
  if (!metres) return "";
  return metres >= 1000 ? `~${(metres / 1000).toFixed(0)} km de margem`
                        : `~${metres} m de margem`;
}

async function postLocation(payload) {
  const response = await fetch(`/api/runs/${runId}/location`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    flash("Não foi possível guardar a localização");
    return null;
  }
  return response.json();
}

/* Interactive picker, loaded only when the clinician says the pin is wrong. The static
   PNG stays the default so a weak connection still shows where the pin is. */
function openPicker(location, onSaved) {
  if (!window.L) {
    const css = document.createElement("link");
    css.rel = "stylesheet";
    css.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css";
    document.head.appendChild(css);
    const script = document.createElement("script");
    script.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js";
    script.onload = () => openPicker(location, onSaved);
    document.head.appendChild(script);
    return;
  }

  const overlay = document.createElement("div");
  overlay.className = "picker";
  const head = document.createElement("div");
  head.className = "picker-head";
  const title = document.createElement("strong");
  title.textContent = "Arraste o alfinete até à casa do doente";
  const cancel = document.createElement("button");
  cancel.className = "link-button";
  cancel.textContent = "Cancelar";
  cancel.addEventListener("click", () => overlay.remove());
  head.append(title, cancel);

  const mapElement = document.createElement("div");
  mapElement.className = "picker-map";
  const footer = document.createElement("div");
  footer.className = "picker-foot";
  const hint = document.createElement("span");
  hint.className = "hint";
  hint.textContent = "Aproxime com dois dedos. O alfinete fica na casa.";
  const save = document.createElement("button");
  save.className = "mini accept";
  save.textContent = "Guardar";
  save.addEventListener("click", async () => {
    const point = marker.getLatLng();
    const result = await postLocation({
      mode: "chosen", lat: point.lat, lon: point.lng, name: "ajustado no mapa",
    });
    if (result) {
      overlay.remove();
      onSaved(point.lat, point.lng);
    }
  });
  footer.append(hint, save);
  overlay.append(head, mapElement, footer);
  document.body.appendChild(overlay);

  const zoom = location.level === "facility" || location.level === "locality" ? 16 : 13;
  const map = L.map(mapElement).setView([location.lat, location.lon], zoom);
  const look = MAP_STYLES[mapStyle] || MAP_STYLES.map;
  L.tileLayer(look.url, {
    attribution: look.attribution,
    maxZoom: 19,
    ...(look.labels ? { labels: look.labels } : {}),
  }).addTo(map);
  if (look.labels) {
    L.tileLayer(look.labels, { opacity: 0.9, maxZoom: 19 }).addTo(map);
  }
  const marker = L.marker([location.lat, location.lon], { draggable: true }).addTo(map);
  setTimeout(() => map.invalidateSize(), 50);
}

// The same point, three looks. A satellite view is the only way to see the
// houses in a rural area; the topographic style carries more place names than
// the sparse standard style.
const MAP_STYLES = {
  map: {
    label: "Mapa",
    url: "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
    attribution: "© OpenStreetMap contributors",
  },
  terrain: {
    label: "Terreno",
    url: "https://tile.opentopomap.org/{z}/{x}/{y}.png",
    attribution: "© OpenStreetMap · SRTM · OpenTopoMap (CC-BY-SA)",
  },
  streets: {
    label: "Ruas",
    url: "https://a.tile.openstreetmap.fr/hot/{z}/{x}/{y}.png",
    attribution: "© OpenStreetMap contributors · HOT",
  },
  satellite: {
    label: "Satélite",
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    labels: "https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}",
    attribution: "© Esri, Maxar, Earthstar Geographics",
  },
};
let mapStyle = localStorage.getItem("hanna-map-style") || "map";
if (!MAP_STYLES[mapStyle]) mapStyle = "map";

function renderLocation() {
  const loc = data.location;
  if (!loc || data.show_location === false) return null;

  const section = document.createElement("section");
  section.className = "section location";

  const head = document.createElement("div");
  head.className = "section-head";
  const title = document.createElement("h2");
  title.textContent = "Onde fica a casa do doente?";
  head.append(title);
  if (loc.review?.mode === "accepted" || loc.review?.mode === "chosen") {
    const done = document.createElement("span");
    done.className = "loc-badge ok";
    done.textContent = "confirmado";
    head.append(done);
  }
  section.appendChild(head);

  const context = contextNames(loc.chosen?.chain || {}, loc.level);
  const chain = document.createElement("p");
  chain.className = "chain";
  chain.textContent = [context.parent?.name, context.matched?.name].filter(Boolean).join(" › ")
                      || "sem correspondência no gazetteer";
  section.appendChild(chain);

  const hasPoint = loc.lat !== null && loc.lat !== undefined
    && loc.lon !== null && loc.lon !== undefined;
  if (hasPoint) {
    const point = `${loc.review?.lat ?? loc.lat},${loc.review?.lon ?? loc.lon}`;
    const map = document.createElement("img");
    map.className = "locmap";
    map.alt = "Mapa da localização";
    const drawMap = () => {
      map.src = `/api/runs/${runId}/map.png?style=${mapStyle}&v=${point}`;
    };

    const styles = document.createElement("div");
    styles.className = "map-styles";
    Object.entries(MAP_STYLES).forEach(([key, cfg]) => {
      const button = document.createElement("button");
      button.className = "mini";
      button.textContent = cfg.label;
      button.setAttribute("aria-pressed", String(key === mapStyle));
      if (key === mapStyle) button.classList.add("accept");
      button.addEventListener("click", () => {
        mapStyle = key;
        localStorage.setItem("hanna-map-style", key);
        styles.querySelectorAll("button").forEach((item) => {
          const on = item.textContent === MAP_STYLES[mapStyle].label;
          item.classList.toggle("accept", on);
          item.setAttribute("aria-pressed", String(on));
        });
        caption.textContent = MAP_STYLES[mapStyle].attribution;
        drawMap();
      });
      styles.appendChild(button);
    });
    const caption = document.createElement("p");
    caption.className = "locmeta";
    caption.textContent = MAP_STYLES[mapStyle].attribution;

    drawMap();
    section.appendChild(styles);
    section.appendChild(map);
    section.appendChild(caption);
  }

  const instruction = document.createElement("p");
  instruction.className = "instruction";
  instruction.textContent = loc.level === "district" || loc.level === "province"
    ? "Só sabemos o distrito. Coloque o alfinete na casa ou, no mínimo, na aldeia do doente."
    : "Confirme se o alfinete está na casa do doente. Se não estiver, coloque-o na casa ou, no mínimo, na aldeia.";
  section.appendChild(instruction);

  const meta = document.createElement("p");
  meta.className = "locmeta";
  meta.textContent = [
    loc.review?.mode === "chosen"
      ? "posição indicada pelo revisor"
      : (context.matched ? (LEVEL_LABEL[context.matched.level] || context.matched.level) : ""),
    loc.review?.mode === "chosen" ? "" : precisionText(loc.precision_m),
    devMode && loc.score ? `confiança ${(loc.score / 100).toFixed(2)}` : "",
    devMode && loc.service_used ? "serviço" : "",
  ].filter(Boolean).join(" · ");
  section.appendChild(meta);

  const actions = document.createElement("div");
  actions.className = "loc-actions";
  const confirmed = loc.review?.mode === "accepted" || loc.review?.mode === "chosen";
  const currentPoint = {
    ...loc,
    lat: loc.review?.lat ?? loc.lat,
    lon: loc.review?.lon ?? loc.lon,
  };
  // The map is never a one-way door: a clinician can come back, look again and move the
  // pin after confirming, because changing one's mind on the way out is normal.
  const openMap = () => openPicker(currentPoint, (lat, lon) => {
    loc.review = { mode: "chosen", lat, lon, changed: true };
    loc.lat = lat;
    loc.lon = lon;
    section.replaceWith(renderLocation());
  });

  if (hasPoint && !confirmed) {
    const accept = document.createElement("button");
    accept.className = "mini accept";
    accept.textContent = "Sim, é aqui";
    accept.addEventListener("click", async () => {
      const result = await postLocation({ mode: "accepted" });
      if (result) {
        loc.review = result.review;
        section.replaceWith(renderLocation());
      }
    });
    const correct = document.createElement("button");
    correct.className = "mini";
    correct.textContent = "Abrir mapa e mover o alfinete";
    correct.addEventListener("click", openMap);
    actions.append(accept, correct);
  } else if (!hasPoint) {
    const pick = document.createElement("button");
    pick.className = "mini accept";
    pick.textContent = "Marcar no mapa";
    pick.addEventListener("click", () => {
      const fallback = { ...loc, lat: -13.0, lon: 38.0 };
      openPicker(fallback, (lat, lon) => {
        loc.review = { mode: "chosen", lat, lon };
        loc.lat = lat;
        loc.lon = lon;
        section.replaceWith(renderLocation());
      });
    });
    actions.append(pick);
  } else {
    const done = document.createElement("span");
    done.className = "hint";
    done.textContent = loc.review?.mode === "chosen"
      ? "posição corrigida pelo revisor" : "confirmado pelo revisor";
    const again = document.createElement("button");
    again.className = "mini";
    again.textContent = "Abrir mapa e mover o alfinete";
    again.addEventListener("click", openMap);
    actions.append(done, again);
  }
  section.appendChild(actions);

  if (devMode) {
    const reason = document.createElement("p");
    reason.className = "hint";
    reason.textContent = loc.reason || "";
    section.appendChild(reason);
  }
  return section;
}

/* ---------- render ---------- */

function render() {
  const container = $("sections");
  container.innerHTML = "";
  const location = renderLocation();
  if (location) container.appendChild(location);
  data.blocks.forEach((block) => {
    const total = countableInBlock(block).length;
    // A section with no extracted, required or flagged value is not a task.
    // Dated follow-up columns remain because their date is a value.
    if (!total && !block.issue) return;
    const section = document.createElement("section");
    section.className = "section";
    const sectionBlocking = (block.pairs || []).some(
      (pair) => pair.issue && pair.issue.severity === "blocking"
    ) || (block.issue && block.issue.severity === "blocking");
    if (sectionBlocking) section.classList.add("has-blocking-section");

    const head = document.createElement("div");
    head.className = "section-head";
    const title = document.createElement("h2");
    title.textContent = (data.block_titles || {})[block.id] || BLOCK_LABELS[block.id] || block.id;
    const count = document.createElement("span");
    count.className = "count";
    count.textContent = `${total} campo${total === 1 ? "" : "s"}`;
    const reviewed = document.createElement("span");
    reviewed.className = "block-count";
    reviewed.dataset.blockCount = block.id;
    const acceptAll = document.createElement("button");
    acceptAll.className = "mini accept";
    acceptAll.dataset.acceptBlock = block.id;
    acceptAll.textContent = (block.tables || []).length ? "Verificar restantes" : "Confirmar restantes";
    head.append(title, count, reviewed, acceptAll);
    if (block.confirm_filled) {
      // Small normal-sensation ticks can be missed. The reviewer can confirm the
      // section was filled; the server clears the false negative and records it.
      const confirm = document.createElement("button");
      confirm.className = "mini";
      confirm.textContent = "Secção preenchida";
      confirm.addEventListener("click", async () => {
        confirm.disabled = true;
        const response = await fetch(`/api/runs/${runId}/sections/${block.id}/filled`, {
          method: "POST",
        });
        if (!response.ok) {
          confirm.disabled = false;
          flash("Não foi possível confirmar a secção");
          return;
        }
        flash("secção confirmada");
        await load();
      });
      head.append(confirm);
    }
    section.appendChild(head);
    if (block.issue) {
      const note = document.createElement("div");
      note.className = "issue-note" + (block.issue.severity === "info" ? " info" : "");
      note.textContent = block.issue.advice || block.issue.kind;
      if (block.issue.crop_url) {
        const crop = document.createElement("img");
        crop.className = "issue-crop";
        crop.src = block.issue.crop_url;
        crop.alt = "Recorte do problema";
        crop.addEventListener("error", () => crop.remove());
        note.appendChild(crop);
      }
      section.appendChild(note);
    }

    const inTable = new Set();
    (block.tables || []).forEach((table) => {
      (table.rows || []).forEach((row) => row.cells.forEach((cell) => inTable.add(cell)));
      section.appendChild(renderTable(table, block));
    });
    block.pairs
      .filter((pair) => !inTable.has(pair.pair_id) && !pair.confirmed)
      .forEach((pair) => section.appendChild(renderPair(pair)));

    if (block.confirmed) {
      // Confirmed on an earlier capture and unchanged: not shown again. That is
      // the point of a re-scan: only the new information appears.
      const done = document.createElement("div");
      done.className = "issue-note info";
      done.textContent = "Confirmado numa captura anterior; não é mostrado outra vez.";
      section.appendChild(done);
      acceptAll.classList.add("hidden");
    }

    acceptAll.addEventListener("click", () => {
      // Confirm only what is still undecided. A correction is a human fact and
      // must never be replaced by the machine's original reading.
      const tables = block.tables || [];
      const cells = new Set();
      tables.forEach((table) => (table.rows || []).forEach((row) =>
        row.cells.forEach((cell) => cells.add(cell))));
      countableInBlock(block).forEach((pair) => {
        if (tables.length && !cells.has(pair.pair_id)) return;
        const done = decisions.get(pair.pair_id);
        if (done && done.mode === "corrected") return;
        if (pair.issue && pair.issue.severity === "blocking") return;
        if (!done) decide(pair.pair_id, "accepted", null);
      });
    });

    container.appendChild(section);
  });
  document.body.classList.toggle("blocked-only", blockedOnly);
  $("blocked-only").textContent = blockedOnly ? "Mostrar todos" : "Só bloqueios";
  paint();
  updateProgress();
}

function renderPair(pair) {
  const row = document.createElement("div");
  row.className = "pair" + (pair.dev_only ? " dev-row" : "") + (pair.issue ? " has-issue" : "");
  if (pair.issue && pair.issue.severity === "blocking") row.classList.add("has-blocking");
  row.dataset.pair = pair.pair_id;

  const top = document.createElement("div");
  top.className = "pair-top";
  const label = document.createElement("span");
  label.className = "label";
  label.textContent = pair.label;
  if (pair.changed) {
    const changed = document.createElement("span");
    changed.className = "badge review";
    changed.textContent = `mudou · antes ${pair.confirmed_value ?? "—"}`;
    top.appendChild(changed);
  }
  const ok = document.createElement("button");
  ok.className = "ok";
  ok.textContent = "✓";
  ok.title = "Este valor está correcto";
  ok.addEventListener("click", () => decide(pair.pair_id, "accepted", null));
  top.append(label, ok);
  row.appendChild(top);
  if (pair.pair_id === "treatment_grid") {
    row.appendChild(treatmentGrid(pair));
  } else {
    row.appendChild(control(pair));
  }
  if (pair.issue) {
    const note = document.createElement("div");
    note.className = "issue-note" + (pair.issue.severity === "info" ? " info" : "");
    note.textContent = pair.issue.advice || pair.issue.kind;
    if (pair.issue.crop_url) {
      const crop = document.createElement("img");
      crop.className = "issue-crop";
      crop.src = pair.issue.crop_url;
      crop.alt = "Recorte do campo";
      crop.addEventListener("error", () => crop.remove());
      note.appendChild(crop);
    }
    row.appendChild(note);
  }
  return row;
}

function treatmentGrid(pair) {
  let grid = null;
  try { grid = JSON.parse(pair.value || ""); } catch (error) { grid = null; }
  const wrap = document.createElement("div");
  wrap.className = "table-wrap";
  if (!grid || !(grid.rows || []).length) {
    wrap.innerHTML = `<p class="table-note">Sem grelha legível. Valor bruto: ${pair.value || "—"}</p>`;
    return wrap;
  }
  const months = ["Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"];
  const table = document.createElement("table");
  table.className = "form-table";
  const head = document.createElement("tr");
  head.appendChild(document.createElement("th"));
  months.forEach((month) => {
    const th = document.createElement("th");
    th.textContent = month;
    head.appendChild(th);
  });
  table.appendChild(head);
  grid.rows.forEach((row) => {
    const tr = document.createElement("tr");
    const label = document.createElement("th");
    label.className = "row-label";
    label.textContent = row.year || "—";
    tr.appendChild(label);
    months.forEach((_, index) => {
      const month = index + 1;
      const td = document.createElement("td");
      const select = document.createElement("select");
      select.className = "month-cell";
      const blank = document.createElement("option");
      blank.value = "";
      blank.textContent = "·";
      select.appendChild(blank);
      for (let day = 1; day <= 31; day += 1) {
        const option = document.createElement("option");
        option.value = String(day);
        option.textContent = String(day);
        select.appendChild(option);
      }
      const missed = document.createElement("option");
      missed.value = "F";
      missed.textContent = "F";
      select.appendChild(missed);

      const dose = (row.doses || []).find((entry) => entry.month === month);
      const skipped = (row.missed_months || []).find((entry) => entry.month === month);
      select.value = dose ? String(dose.day) : (skipped ? "F" : "");
      if (select.value === "F") select.classList.add("missed");

      select.addEventListener("change", () => {
        row.doses = (row.doses || []).filter((entry) => entry.month !== month);
        row.missed_months = (row.missed_months || []).filter((entry) => entry.month !== month);
        if (select.value === "F") row.missed_months.push({ month });
        else if (select.value) row.doses.push({ month, day: Number(select.value) });
        row.doses.sort((a, b) => a.month - b.month);
        row.missed_months.sort((a, b) => a.month - b.month);
        select.classList.toggle("missed", select.value === "F");
        decide(pair.pair_id, "corrected", JSON.stringify(grid));
      });
      td.appendChild(select);
      tr.appendChild(td);
    });
    table.appendChild(tr);
  });
  wrap.appendChild(table);
  const note = document.createElement("p");
  note.className = "table-note";
  note.textContent = "Grelha de tratamento: escolha o dia da toma em cada mês, ou F se o mês foi falhado.";
  wrap.appendChild(note);
  return wrap;
}

function control(pair, compact = false) {
  const wrap = document.createElement("div");
  wrap.className = compact ? "cell" : "field";
  wrap.dataset.pair = pair.pair_id;
  const extracted = pair.value ?? "";
  wrap.dataset.extracted = extracted;

  if (pair.value_type === "tick_box") {
    // One button that toggles: fewer taps and half the width, which lets six nerve
    // columns fit a phone screen.
    const tick = document.createElement("div");
    tick.className = "tick";
    const button = document.createElement("button");
    button.textContent = extracted || "·";
    button.addEventListener("click", () => {
      const decision = decisions.get(pair.pair_id);
      const current = decision?.mode === "corrected" ? decision.value : extracted;
      const next = current === "+" ? "-" : "+";
      if (next === extracted) decide(pair.pair_id, "accepted", null);
      else decide(pair.pair_id, "corrected", next);
    });
    tick.appendChild(button);
    wrap.appendChild(tick);
    return wrap;
  }

  if (pair.value_type === "json" || pair.value_type === "dose_grid") {
    // A grid reader returns a list of rows (the prednisolone taper). Show the
    // rows as a table; keep the JSON in a textarea so a correction is still one
    // field. One long JSON string in a single-line input hides the result.
    let rows = [];
    try {
      const parsed = JSON.parse(extracted || "[]");
      if (Array.isArray(parsed)) rows = parsed.filter((row) => row && typeof row === "object");
    } catch (error) {
      rows = [];
    }
    if (rows.length) {
      const keys = Object.keys(rows[0]);
      const table = document.createElement("table");
      table.className = "form-table";
      const head = document.createElement("tr");
      keys.forEach((key) => {
        const th = document.createElement("th");
        th.textContent = key;
        head.appendChild(th);
      });
      const thead = document.createElement("thead");
      thead.appendChild(head);
      table.appendChild(thead);
      const tbody = document.createElement("tbody");
      rows.forEach((row) => {
        const tr = document.createElement("tr");
        keys.forEach((key) => {
          const td = document.createElement("td");
          td.textContent = row[key] ?? "";
          tr.appendChild(td);
        });
        tbody.appendChild(tr);
      });
      table.appendChild(tbody);
      const scroll = document.createElement("div");
      scroll.className = "table-wrap";
      scroll.appendChild(table);
      wrap.appendChild(scroll);
    }
    const area = document.createElement("textarea");
    area.rows = 2;
    area.value = extracted;
    area.dataset.extracted = extracted;
    area.className = "control";
    area.addEventListener("change", () => {
      const value = area.value.trim();
      if (value === extracted.trim()) decide(pair.pair_id, "accepted", null);
      else if (value) decide(pair.pair_id, "corrected", value);
      else clearDecision(pair.pair_id);
    });
    wrap.appendChild(area);
    return wrap;
  }

  const options = pair.options || [];
  let element;
  if (options.length && options.length <= 8) {
    element = document.createElement("select");
    const blank = document.createElement("option");
    blank.value = "";
    blank.textContent = "—";
    element.appendChild(blank);
    options.forEach((option) => {
      const el = document.createElement("option");
      el.value = option;
      el.textContent = pair.option_labels?.[option] || option;
      element.appendChild(el);
    });
  } else if (pair.value_type === "text" || pair.value_type === "person_name") {
    element = document.createElement("textarea");
    element.rows = 1;
  } else {
    element = document.createElement("input");
    element.type = pair.value_type === "integer" || pair.value_type === "percent" ? "number" : "text";
    element.inputMode = pair.value_type === "integer" ? "numeric" : "text";
  }
  element.value = extracted;
  element.dataset.extracted = extracted;
  element.className = "control";
  if (pair.value_type === "date") element.classList.add("wide");
  element.addEventListener("change", () => {
    const value = element.value.trim();
    if (value === extracted.trim()) decide(pair.pair_id, "accepted", null);
    else if (value) decide(pair.pair_id, "corrected", value);
    else clearDecision(pair.pair_id);
  });
  wrap.appendChild(element);
  return wrap;
}

function renderTable(table, block) {
  const wrap = document.createElement("div");
  wrap.className = "table-wrap";
  const el = document.createElement("table");
  el.className = "form-table";

  const thead = document.createElement("thead");
  const headRow = document.createElement("tr");
  headRow.appendChild(document.createElement("th"));
  (table.columns || []).forEach((column) => {
    const th = document.createElement("th");
    th.textContent = column;
    headRow.appendChild(th);
  });
  thead.appendChild(headRow);
  el.appendChild(thead);

  const tbody = document.createElement("tbody");
  (table.rows || []).forEach((row) => {
    const tr = document.createElement("tr");
    const label = document.createElement("th");
    label.className = "row-label";
    label.textContent = row.label;
    tr.appendChild(label);
    row.cells.forEach((pairId) => {
      const pair = pairsById.get(pairId);
      const td = document.createElement("td");
      if (!pair) {
        td.textContent = "—";
      } else {
        tr.dataset.rows = tr.dataset.rows ? `${tr.dataset.rows},${pairId}` : pairId;
        if (pair.issue) tr.classList.add("has-issue");
        if (pair.issue && pair.issue.severity === "blocking") tr.classList.add("has-blocking");
        td.appendChild(control(pair, true));
      }
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
  });
  el.appendChild(tbody);
  wrap.appendChild(el);
  if (table.note) {
    const note = document.createElement("p");
    note.className = "table-note";
    note.textContent = table.note;
    wrap.appendChild(note);
  }
  return wrap;
}

/* ---------- state ---------- */

function decide(pairId, mode, value) {
  decisions.set(pairId, { mode, value });
  paint();
  updateProgress();
  clearTimeout(timers.get(pairId));
  timers.set(pairId, setTimeout(() => {
    timers.delete(pairId);
    saveQueue = saveQueue.then(async () => {
      try {
        const response = await fetch(`/api/runs/${runId}/review`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ reviews: [{ pair_id: pairId, mode, value }] }),
        });
        flash(response.ok ? "guardado" : "falhou ao guardar");
      } catch (error) {
        flash("falhou ao guardar");
      }
    });
  }, 600));
}

function clearDecision(pairId) {
  decisions.delete(pairId);
  paint();
  updateProgress();
}

function flash(text) {
  $("saved").textContent = text;
  setTimeout(() => { $("saved").textContent = ""; }, 1400);
}

function paint() {
  document.querySelectorAll("[data-pair].field, [data-pair].cell").forEach((wrap) => {
    const pairId = wrap.dataset.pair;
    const decision = decisions.get(pairId);
    const row = wrap.closest(".pair");
    if (row) {
      row.classList.toggle("accepted", decision?.mode === "accepted");
      row.classList.toggle("corrected", decision?.mode === "corrected");
      row.classList.toggle("skipped", decision?.mode === "skipped");
    }
    const element = wrap.querySelector(".control");
    if (element) {
      const extracted = element.dataset.extracted ?? "";
      if (decision?.mode === "corrected") element.value = decision.value;
      else if (decision?.mode === "accepted") element.value = extracted;
    }
    const tick = wrap.querySelector(".tick");
    if (tick) {
      const shown = decision?.mode === "corrected" ? decision.value : (wrap.dataset.extracted || "");
      const button = tick.querySelector("button");
      if (button) {
        button.textContent = shown || "·";
        button.classList.toggle("plus", shown === "+");
        button.classList.toggle("minus", shown === "-");
      }
    }
  });
  document.querySelectorAll(".form-table tr[data-rows]").forEach((tr) => {
    const modes = tr.dataset.rows.split(",").map((id) => decisions.get(id)?.mode);
    const settled = modes.length > 0 && modes.every(
      (mode) => mode === "accepted" || mode === "corrected" || mode === "skipped"
    );
    tr.classList.toggle("accepted", settled);
    tr.classList.toggle("corrected", modes.some((mode) => mode === "corrected"));
  });
  data.blocks.forEach((block) => {
    const pairs = countableInBlock(block);
    const total = pairs.length;
    const done = pairs.filter((pair) => decisions.has(pair.pair_id)).length;
    const corrections = correctionsIn(pairs);
    const counter = document.querySelector(`[data-block-count="${block.id}"]`);
    if (counter) {
      const correctionText = corrections
        ? ` · ${corrections} corrigido${corrections === 1 ? "" : "s"}`
        : "";
      counter.textContent = `${done}/${total}${correctionText}`;
    }
    const button = document.querySelector(`[data-accept-block="${block.id}"]`);
    if (!button) return;
    const remaining = total - done;
    const tables = (block.tables || []).length > 0;
    if (remaining === 0) {
      button.textContent = corrections
        ? `Verificado com ${corrections} ${corrections === 1 ? "correção" : "correções"}`
        : (tables ? "Verificado" : "Tudo verificado");
    } else if (corrections) {
      button.textContent = `Confirmar restantes (${remaining})`;
    } else {
      button.textContent = tables ? `Verificar restantes (${remaining})` : `Tudo correcto (${remaining})`;
    }
    button.classList.toggle("done", total > 0 && remaining === 0);
  });
}

function updateProgress() {
  if (!data) return;
  const pairs = allCountable();
  const total = pairs.length;
  const done = pairs.filter((pair) => decisions.has(pair.pair_id)).length;
  const corrections = correctionsIn(pairs);
  const remaining = total - done;
  $("progress").textContent = total
    ? `${done} de ${total} verificados`
    : "Nada a verificar";
  $("summary-count").textContent = `${done} de ${total}`;
  $("summary-remaining").textContent = total === 0
    ? "Nada a verificar"
    : remaining === 0
      ? "Tudo verificado"
      : `faltam ${remaining}`;
  $("summary-fill").style.width = total ? `${Math.round((done / total) * 100)}%` : "100%";
  if (corrections) {
    $("summary-remaining").textContent += ` · ${corrections} corrigido${corrections === 1 ? "" : "s"}`;
  }
  const blocked = data.validation_status === "blocked";
  const badge = $("verdict-badge");
  if (!blocked) {
    badge.textContent = total === 0
      ? "nada a verificar"
      : remaining === 0 ? "verificado" : "por rever";
  }
  $("finish").disabled = blocked || (total > 0 && remaining > 0);
  $("finish").textContent = total > 0 && remaining > 0
    ? `Terminar (faltam ${remaining})`
    : "Terminar";
}

function showNextStep() {
  const thisSide = otherSide === "back" ? "front" : "back";
  const box = $("next-step");
  const actions = $("next-step-actions");
  actions.innerHTML = "";
  const label = otherSide === "back" ? "Rever o verso"
    : otherSide === "front" ? "Rever a frente" : "Rever o outro lado";
  if (otherRun) {
    const next = document.createElement("a");
    next.className = "primary";
    next.href = `/review?run=${otherRun}&from=capture${
      runId ? `&other=${runId}&otherside=${thisSide}` : ""
    }`;
    next.textContent = label;
    actions.appendChild(next);
  }
  const back = document.createElement("a");
  back.className = otherRun ? "secondary" : "primary";
  back.href = "/capture";
  back.textContent = "Voltar à captura";
  back.addEventListener("click", () => {
    // The capsule opened this tab; closing it lands back on the capture screen
    // with the two sides and the Finalizar button. If the browser refuses to
    // close a tab, the link still takes the reviewer to the capture route.
    setTimeout(() => { /* fall through to href */ }, 0);
    window.close();
  });
  actions.appendChild(back);
  $("next-step-note").textContent = otherRun
    ? "Esta página pode ficar aberta. O outro lado tem a sua própria revisão."
    : "As duas páginas estão revistas. Volte à captura para finalizar.";
  box.classList.remove("hidden");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

$("finish").addEventListener("click", async () => {
  if (!data) return;
  const remaining = allCountable().filter((pair) => !decisions.has(pair.pair_id)).length;
  if (remaining > 0) {
    flash(`Faltam ${remaining} campos por verificar`);
    updateProgress();
    return;
  }

  $("finish").textContent = "A guardar…";
  // Let the last debounced decision reach the server before the side is marked
  // finished; clearing its timer here would lose the value.
  await new Promise((resolve) => setTimeout(resolve, 700));
  timers.forEach((timer) => clearTimeout(timer));
  timers.clear();
  await saveQueue;
  // Record that this side is finished. The capture screen polls this and turns
  // the badge to Confirmado, so the number button appears there.
  try {
    await fetch(`/api/runs/${runId}/review/finished`, { method: "POST" });
  } catch {
    $("finish").textContent = "Terminar";
    return;
  }
  if (from === "capture") {
    // The reviewer is on the phone, usually in a tab opened from the capture
    // screen. Never leave them to the browser back button: offer the other side
    // and the way back to the capture screen.
    $("finish").textContent = "Revisão guardada";
    $("finish").disabled = true;
    $("saved").textContent = "Revisão guardada.";
    showNextStep();
    return;
  }
  location.href = "/";
});
