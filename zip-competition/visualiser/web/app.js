const $ = (id) => document.getElementById(id);

async function api(path, body) {
  const res = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || res.statusText);
  return data;
}

async function refreshSets() {
  const sets = await api("/api/sets");
  $("setSel").innerHTML = sets.map((s) => `<option>${s}</option>`).join("");
  const subs = await api("/api/submissions");
  $("subSel").innerHTML = subs.map((s) => `<option>${s}</option>`).join("");
  await refreshBoards();
  await refreshReplays();
}

async function refreshBoards() {
  const setName = $("setSel").value;
  if (!setName) return;
  const suite = await api(`/api/boards?set=${encodeURIComponent(setName)}`);
  $("boardSel").innerHTML = (suite.boards || []).map((b) => `<option>${b.id}</option>`).join("");
}

async function refreshReplays() {
  const setName = $("setSel").value;
  const replays = await api(`/api/replays?set=${encodeURIComponent(setName)}`);
  $("replaySel").innerHTML = replays.map((r) => `<option value="${r.path}">${r.path}</option>`).join("");
}

$("setSel").onchange = async () => { await refreshBoards(); await refreshReplays(); };
$("fps").oninput = () => ($("fpsVal").textContent = $("fps").value);

$("recordBtn").onclick = async () => {
  $("recordBtn").disabled = true;
  try {
    const r = await api("/api/record", {
      submission: $("subSel").value,
      board: $("boardSel").value,
      set: $("setSel").value,
    });
    $("status").textContent = r.message;
    await refreshReplays();
    if (r.path) $("replaySel").value = r.path;
  } catch (e) {
    $("status").textContent = "ERROR: " + e.message;
  } finally {
    $("recordBtn").disabled = false;
  }
};

const cv = $("cv");
const ctx = cv.getContext("2d");
let es = null;

function drawBoard(board, path, opts = {}) {
  const W = board.width, H = board.height, s = cv.width / Math.max(W, H);
  ctx.clearRect(0, 0, cv.width, cv.height);
  ctx.strokeStyle = "#e5e5e5";
  ctx.lineWidth = 1;
  for (let k = 0; k <= W; k++) { ctx.beginPath(); ctx.moveTo(k * s, 0); ctx.lineTo(k * s, H * s); ctx.stroke(); }
  for (let k = 0; k <= H; k++) { ctx.beginPath(); ctx.moveTo(0, k * s); ctx.lineTo(W * s, k * s); ctx.stroke(); }

  if (path.length) {
    ctx.strokeStyle = opts.solved ? "#16a34a" : opts.backtrack ? "#f97316" : "#6366f1";
    ctx.lineWidth = s * 0.42;
    ctx.lineCap = ctx.lineJoin = "round";
    ctx.beginPath();
    path.forEach(([i, j], k) => (k ? ctx.lineTo : ctx.moveTo).call(ctx, (j + 0.5) * s, (i + 0.5) * s));
    if (path.length === 1) ctx.lineTo((path[0][1] + 0.5) * s + 0.1, (path[0][0] + 0.5) * s);
    ctx.stroke();
    if (opts.tie) {
      const [i, j] = path[path.length - 1];
      ctx.strokeStyle = "#eab308"; ctx.lineWidth = 6;
      ctx.strokeRect(j * s + 4, i * s + 4, s - 8, s - 8);
    }
  }

  ctx.strokeStyle = "#111";
  ctx.lineWidth = 8;
  ctx.lineCap = "butt";
  for (const [[ai, aj], [bi, bj]] of board.walls) {
    ctx.beginPath();
    if (ai === bi) { const x = Math.max(aj, bj) * s; ctx.moveTo(x, ai * s); ctx.lineTo(x, (ai + 1) * s); }
    else { const y = Math.max(ai, bi) * s; ctx.moveTo(aj * s, y); ctx.lineTo((aj + 1) * s, y); }
    ctx.stroke();
  }

  board.checkpoints.forEach(([i, j], k) => {
    ctx.fillStyle = "#111";
    ctx.beginPath(); ctx.arc((j + 0.5) * s, (i + 0.5) * s, s * 0.28, 0, 2 * Math.PI); ctx.fill();
    ctx.fillStyle = "#fff";
    ctx.font = `bold ${s * 0.3}px system-ui`;
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText(k + 1, (j + 0.5) * s, (i + 0.5) * s + 1);
  });
}

$("playBtn").onclick = () => {
  if (es) es.close();
  const file = $("replaySel").value;
  if (!file) return;
  let board = null, exp = 0, bt = 0, tie = 0, pending = null;
  const nodes = [];
  const pathOf = (e) => { const p = []; while (e >= 0) { p.push(nodes[e][1]); e = nodes[e][0]; } return p.reverse(); };

  es = new EventSource(`/api/replay/stream?file=${encodeURIComponent(file)}&fps=${$("fps").value}`);
  es.onmessage = (msg) => {
    const ev = JSON.parse(msg.data);
    if (ev.type === "header") {
      board = ev.board;
      $("status").textContent = `${ev.algorithm} vs ${board.id} (tie-breaker: ${ev.tiebreaker})`;
      drawBoard(board, []);
    } else if (ev.type === "expand") {
      nodes[ev.e] = [ev.p, ev.c];
      exp++; if (ev.bt) bt++; if (ev.tie) tie++;
      pending = ev;
      requestAnimationFrame(() => {
        if (!pending) return;
        drawBoard(board, pathOf(pending.e), { backtrack: pending.bt, tie: pending.tie });
        $("sExp").textContent = exp; $("sBt").textContent = bt; $("sTie").textContent = tie;
        pending = null;
      });
    } else if (ev.type === "end") {
      es.close();
      pending = null;
      if (ev.solution) drawBoard(board, ev.solution, { solved: true });
      $("sExp").textContent = exp; $("sBt").textContent = bt; $("sTie").textContent = tie;
      $("status").textContent += ` | ${ev.status}, ${(ev.stats.elapsed * 1e3).toFixed(1)} ms`;
    }
  };
  es.onerror = () => es.close();
};

refreshSets();
