const $ = (id) => document.getElementById(id);
const fmt = (x, d = 2) => (x == null ? "-" : Number(x).toFixed(d));

async function api(path, body) {
  const res = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {});
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || res.statusText);
  return data;
}

// ---------------- submission + leaderboard ----------------
async function refreshLeaderboard() {
  const results = await api("/api/results");
  results.sort((a, b) => b.summary.solved - a.summary.solved || a.summary.avg_time_mean - b.summary.avg_time_mean);
  $("board").querySelector("tbody").innerHTML = results.map(({ summary: s }) => `<tr>
    <td>${s.submission}</td><td>${s.tiebreaker}</td><td>${s.solved}/${s.boards}</td>
    <td>${fmt(s.avg_time_mean * 1e3)}</td><td>${fmt(s.avg_time_var * 1e6, 4)}</td>
    <td>${s.total_backtracks}</td><td>${s.total_tiebreaks}</td>
    <td>${fmt(s.geomean_speed_vs_snake)}</td><td>${fmt(s.geomean_speed_vs_snake_feedback)}</td></tr>`).join("");
}

$("submitBtn").onclick = async () => {
  const name = $("name").value.trim();
  const sf = $("searchFile").files[0];
  if (!name || !sf) return alert("Name and Search file are required");
  const body = { name, search_code: await sf.text() };
  if ($("tbFile").files[0]) body.tiebreaker_code = await $("tbFile").files[0].text();
  $("submitBtn").disabled = true;
  $("log").hidden = false;
  $("log").textContent = "Running benchmark...";
  try {
    const r = await api("/api/submit", body);
    $("log").textContent = r.log;
    await refreshLeaderboard();
    await refreshLists();
  } catch (e) {
    $("log").textContent = "ERROR\n" + e.message;
  } finally {
    $("submitBtn").disabled = false;
  }
};

// ---------------- replay ----------------
async function refreshLists() {
  const [{ algorithms }, suite, replays] = await Promise.all([api("/api/algorithms"), api("/api/boards"), api("/api/replays")]);
  $("algo").innerHTML = algorithms.map((a) => `<option>${a}</option>`).join("");
  $("boardSel").innerHTML = suite.boards.map((b) => `<option>${b.id}</option>`).join("");
  $("replaySel").innerHTML = replays.map((r) => `<option>${r}</option>`).join("");
}

$("recordBtn").onclick = async () => {
  $("recordBtn").disabled = true;
  try {
    const r = await api("/api/record", { algorithm: $("algo").value, board: $("boardSel").value });
    $("status").textContent = r.message;
    await refreshLists();
    const match = r.message.match(/replays\/(.+\.jsonl)/);
    if (match) $("replaySel").value = match[1];
  } catch (e) {
    $("status").textContent = "ERROR: " + e.message;
  } finally {
    $("recordBtn").disabled = false;
  }
};

$("fps").oninput = () => ($("fpsVal").textContent = $("fps").value);

const cv = $("cv");
const ctx = cv.getContext("2d");
let es = null;

function drawBoard(board, path, opts = {}) {
  const W = board.width, H = board.height, s = cv.width / W;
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
  // Parent-pointer table: nodes[e] = [parentId, cell]. The full snake at any
  // frame is rebuilt by walking parents, so each streamed event is O(1).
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

refreshLeaderboard();
refreshLists();
