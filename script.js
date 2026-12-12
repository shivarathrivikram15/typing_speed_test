const $ = id => document.getElementById(id);
const input = $("input");
let round = null, level = "easy", startedAt = 0, ticker = null;
let started = null, done = false, loadNo = 0;

async function api(url, body) {
  const options = body === undefined ? {} : {
    method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)};
  const response = await fetch(url, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || "Server error");
  return data;
}

function message(text) { $("result").textContent = text; }

function reset() {
  clearInterval(ticker);
  startedAt = 0; started = null; done = false;
  input.value = ""; input.disabled = false;
  $("finish").disabled = true;
  $("time").textContent = "0"; $("wpm").textContent = "0"; $("acc").textContent = "100";
  $("status").textContent = "Timer starts when you type";
  message("");
  paint();
}

async function newSentence() {
  const mine = ++loadNo;
  const previous = round ? round.text : "";
  input.disabled = true;
  try {
    const data = await api(`/api/sentence?level=${level}&previous=${encodeURIComponent(previous)}`);
    if (mine !== loadNo) return;          // a newer click replaced this one
    round = data; reset(); input.focus();
  } catch (error) { message("Could not load a sentence: " + error.message); }
}

// Restart = same sentence again, with a fresh round on the server
async function restart() {
  if (!round) return newSentence();
  const mine = ++loadNo, text = round.text;
  input.disabled = true;
  try {
    const data = await api(`/api/sentence?level=${level}&repeat=${encodeURIComponent(text)}`);
    if (mine !== loadNo) return;
    round = data; reset(); input.focus();
  } catch (error) { message("Could not restart: " + error.message); }
}

function paint() {
  if (!round) return;
  const typed = input.value;
  const box = $("sentence");
  box.replaceChildren(...[...round.text].map((char, i) => {
    const span = document.createElement("span");
    span.textContent = char;
    if (i < typed.length) span.className = typed[i] === char ? "ok" : "no";
    else if (i === typed.length) span.className = "cur";
    return span;
  }));
  $("progress").style.width = Math.min(100, typed.length / round.text.length * 100) + "%";
}

function live() {
  const seconds = (performance.now() - startedAt) / 1000;
  const correct = [...input.value].filter((c, i) => c === round.text[i]).length;
  $("time").textContent = seconds.toFixed(1);
  $("wpm").textContent = seconds > 1 ? Math.round(correct / 5 / (seconds / 60)) : 0;
  $("acc").textContent = input.value ? Math.round(correct / input.value.length * 100) : 100;
}

input.addEventListener("input", () => {
  if (done || !round) return;
  if (!startedAt && input.value) {
    startedAt = performance.now();
    started = api("/api/start", {id: round.id}).catch(e => message(e.message));
    ticker = setInterval(live, 100);
    $("status").textContent = "Typing...";
  }
  $("finish").disabled = !input.value.trim();
  paint();
  if (startedAt) live();
  const t = round.text;
  if (input.value.length >= t.length && input.value.at(-1) === t.at(-1)) finish();
});

async function finish() {
  if (done || !startedAt || !input.value.trim()) return;
  done = true;
  const mine = loadNo;
  clearInterval(ticker);
  input.disabled = true; $("finish").disabled = true;
  try {
    await started;
    const r = await api("/api/finish", {id: round.id, typed: input.value});
    if (mine === loadNo) {
      $("time").textContent = r.seconds.toFixed(1);
      $("wpm").textContent = r.wpm; $("acc").textContent = r.accuracy;
      $("status").textContent = "Finished";
      message(`${r.new_best ? "🏆 New best score! " : "Saved. "}${r.wpm} WPM · ` +
              `${r.accuracy}% accuracy · ${r.mistakes} mistake(s) · ${r.seconds}s`);
    }
    await refresh();
  } catch (error) { message(error.message); }
}

function drawChart(attempts) {
  const box = $("chart");
  if (!attempts.length) { box.textContent = "Finish a test to see your progress chart."; return; }
  const data = attempts.slice(-20);
  const W = 800, H = 240, L = 46, R = 16, T = 16, B = 32;
  const top = Math.ceil(Math.max(...data.map(a => a.wpm), 10) / 10) * 10;
  const x = i => data.length === 1 ? (L + W - R) / 2 : L + i * (W - L - R) / (data.length - 1);
  const y = v => H - B - v / top * (H - T - B);
  let svg = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="WPM over recent attempts">`;
  for (let k = 0; k <= 4; k++) {
    const v = top * k / 4;
    svg += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/>` +
           `<text x="${L - 8}" y="${y(v) + 4}" text-anchor="end" font-size="12" fill="var(--muted)">${Math.round(v)}</text>`;
  }
  svg += `<polyline fill="none" stroke="var(--accent)" stroke-width="3" points="${data.map((a, i) => x(i) + "," + y(a.wpm)).join(" ")}"/>`;
  data.forEach((a, i) => {
    svg += `<circle cx="${x(i)}" cy="${y(a.wpm)}" r="5" fill="var(--accent)"><title>${a.wpm} WPM, ${a.accuracy}% accuracy</title></circle>`;
  });
  svg += `<text x="${(L + W - R) / 2}" y="${H - 6}" text-anchor="middle" font-size="12" fill="var(--muted)">WPM, last ${data.length} attempt(s), oldest to newest</text></svg>`;
  box.innerHTML = svg;   // only numbers go into this string
}

async function refresh() {
  try {
    const s = await api("/api/stats");
    $("best").textContent = s.best; $("average").textContent = s.average;
    $("avgacc").textContent = s.accuracy; $("count").textContent = s.count;
    $("clear").disabled = !s.count;
    drawChart(s.attempts);
    const rows = s.attempts.slice(-10).reverse().map(a => {
      const tr = document.createElement("tr");
      [a.date, a.level, a.wpm, a.accuracy + "%", a.seconds + "s", a.mistakes].forEach(v => {
        tr.insertCell().textContent = v;
      });
      return tr;
    });
    if (!rows.length) {
      const tr = document.createElement("tr"), td = tr.insertCell();
      td.colSpan = 6; td.textContent = "No attempts yet."; rows.push(tr);
    }
    $("history").replaceChildren(...rows);
  } catch (error) { message("Could not load history: " + error.message); }
}

function setTheme(theme) {
  document.documentElement.dataset.theme = theme;
  $("theme").textContent = theme === "light" ? "Dark mode" : "Light mode";
  try { localStorage.setItem("theme", theme); } catch (e) {}
}

function setLevel(name) {
  level = name;
  document.querySelectorAll(".level").forEach(b => {
    b.classList.toggle("active", b.dataset.level === name);
    b.setAttribute("aria-pressed", b.dataset.level === name);
  });
  newSentence();
}

document.querySelectorAll(".level").forEach(b => b.onclick = () => setLevel(b.dataset.level));
$("finish").onclick = finish;
$("restart").onclick = restart;
$("next").onclick = newSentence;
$("theme").onclick = () => setTheme(document.documentElement.dataset.theme === "light" ? "dark" : "light");
$("clear").onclick = async () => {
  if (!confirm("Delete all saved attempts?")) return;
  try { await api("/api/clear", {}); await refresh(); message("History cleared."); }
  catch (error) { message(error.message); }
};
input.addEventListener("keydown", e => {
  if (e.key === "Enter") { e.preventDefault(); finish(); }
});
document.addEventListener("keydown", e => { if (e.key === "Escape") restart(); });
["paste", "drop"].forEach(type => input.addEventListener(type, e => {
  e.preventDefault(); message("Pasting is disabled. Please type the sentence.");
}));

let saved = "dark";
try { saved = localStorage.getItem("theme") || "dark"; } catch (e) {}
setTheme(saved);
setLevel("easy");
refresh();
