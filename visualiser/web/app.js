const $ = (id) => document.getElementById(id);
const MAX_FPS = 24;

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
  $("replaySel").innerHTML = replays.length
    ? replays.map((r) => `<option value="${r.path}">${r.path}</option>`).join("")
    : `<option value="">(no replays — record first)</option>`;
}

const cv = $("cv");
const ctx = cv.getContext("2d");

/** @type {null | {
 *   mode: string,
 *   queue: object[],
 *   qIn: number,
 *   paused: boolean,
 *   finished: boolean,
 *   streamDone: boolean,
 *   board: object | null,
 *   nodes: (number[][])[],
 *   exp: number, bt: number, tie: number,
 *   progressTotal: number,
 *   progressCurrent: number,
 *   es: EventSource | null,
 *   accum: number,
 *   lastTick: number,
 *   statusPrefix: string,
 * }} */
let session = null;

function getFps() {
  return Math.min(MAX_FPS, Math.max(1, parseInt($("fps").value, 10) || 1));
}

function updateProgress(current, total) {
  $("progressLabel").textContent = total > 0 ? `${current} / ${total}` : "—";
  $("progress").value = total > 0 ? Math.round((100 * current) / total) : 0;
}

function updateTransportUi() {
  $("pauseBtn").disabled = !session;
  $("restartBtn").disabled = !session;
  if (!session) {
    $("pauseBtn").textContent = "Pause";
    $("stepBtn").disabled = true;
    return;
  }
  $("pauseBtn").textContent = session.paused ? "Resume" : "Pause";
  $("stepBtn").disabled = !session.paused || session.finished || session.qIn >= session.queue.length;
}

function stopSession() {
  if (session?.es) session.es.close();
  session = null;
  updateTransportUi();
  updateProgress(0, 0);
}

function pathOf(nodes, e) {
  const p = [];
  while (e >= 0) {
    p.push(nodes[e][1]);
    e = nodes[e][0];
  }
  return p.reverse();
}

let rafPending = null;
let rafScheduled = false;
function flushDraw(fn) {
  rafPending = fn;
  if (rafScheduled) return;
  rafScheduled = true;
  requestAnimationFrame(() => {
    rafScheduled = false;
    const draw = rafPending;
    rafPending = null;
    if (draw) draw();
  });
}

function drawBoard(board, path, opts = {}) {
  const W = board.width,
    H = board.height,
    s = cv.width / Math.max(W, H);
  ctx.clearRect(0, 0, cv.width, cv.height);
  ctx.strokeStyle = "#e5e5e5";
  ctx.lineWidth = 1;
  for (let k = 0; k <= W; k++) {
    ctx.beginPath();
    ctx.moveTo(k * s, 0);
    ctx.lineTo(k * s, H * s);
    ctx.stroke();
  }
  for (let k = 0; k <= H; k++) {
    ctx.beginPath();
    ctx.moveTo(0, k * s);
    ctx.lineTo(W * s, k * s);
    ctx.stroke();
  }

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
      ctx.strokeStyle = "#eab308";
      ctx.lineWidth = 6;
      ctx.strokeRect(j * s + 4, i * s + 4, s - 8, s - 8);
    }
  }

  ctx.strokeStyle = "#111";
  ctx.lineWidth = 8;
  ctx.lineCap = "butt";
  for (const [[ai, aj], [bi, bj]] of board.walls) {
    ctx.beginPath();
    if (ai === bi) {
      const x = Math.max(aj, bj) * s;
      ctx.moveTo(x, ai * s);
      ctx.lineTo(x, (ai + 1) * s);
    } else {
      const y = Math.max(ai, bi) * s;
      ctx.moveTo(aj * s, y);
      ctx.lineTo((aj + 1) * s, y);
    }
    ctx.stroke();
  }

  board.checkpoints.forEach(([i, j], k) => {
    ctx.fillStyle = "#111";
    ctx.beginPath();
    ctx.arc((j + 0.5) * s, (i + 0.5) * s, s * 0.28, 0, 2 * Math.PI);
    ctx.fill();
    ctx.fillStyle = "#fff";
    ctx.font = `bold ${s * 0.3}px system-ui`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(k + 1, (j + 0.5) * s, (i + 0.5) * s + 1);
  });
}

function applyQueuedEvent(ev) {
  if (!session) return;
  if (ev.type === "path") {
    session.progressCurrent = ev.index ?? session.progressCurrent + 1;
    if (ev.total) session.progressTotal = ev.total;
    updateProgress(session.progressCurrent, session.progressTotal);
    flushDraw(() => drawBoard(session.board, ev.cells, { solved: ev.final }));
  } else if (ev.type === "expand") {
    session.nodes[ev.e] = [ev.p, ev.c];
    session.exp++;
    if (ev.bt) session.bt++;
    if (ev.tie) session.tie++;
    if (ev.expand_index != null) session.progressCurrent = ev.expand_index;
    if (ev.expand_total != null) session.progressTotal = ev.expand_total;
    updateProgress(session.progressCurrent, session.progressTotal);
    const snap = { e: ev.e, bt: ev.bt, tie: ev.tie };
    flushDraw(() => {
      drawBoard(session.board, pathOf(session.nodes, snap.e), { backtrack: snap.bt, tie: snap.tie });
      $("sExp").textContent = session.exp;
      $("sBt").textContent = session.bt;
      $("sTie").textContent = session.tie;
    });
  } else if (ev.type === "end") {
    if (ev.solution) drawBoard(session.board, ev.solution, { solved: ev.status === "solved" });
    $("sExp").textContent = session.exp;
    $("sBt").textContent = session.bt;
    $("sTie").textContent = session.tie;
    const ms = ev.stats?.elapsed != null ? `, ${(ev.stats.elapsed * 1e3).toFixed(1)} ms` : "";
    $("status").textContent = `${session.statusPrefix} | ${ev.status}${ms}`;
  }
}

function markFinishedIfDrained() {
  if (!session || session.finished) return;
  if (session.streamDone && session.qIn >= session.queue.length) {
    session.finished = true;
    if (session.es) session.es.close();
    session.es = null;
  }
  updateTransportUi();
}

function drainPlayback() {
  if (!session || session.paused || session.finished) return;
  const fps = getFps();
  const interval = 1000 / fps;
  const now = performance.now();
  session.accum += now - session.lastTick;
  session.lastTick = now;
  while (session.accum >= interval && session.qIn < session.queue.length) {
    session.accum -= interval;
    applyQueuedEvent(session.queue[session.qIn++]);
  }
  markFinishedIfDrained();
}

function playbackLoop() {
  drainPlayback();
  requestAnimationFrame(playbackLoop);
}
requestAnimationFrame(playbackLoop);

function ingestEvent(ev) {
  if (!session) return;
  if (ev.type === "stream_end") {
    session.streamDone = true;
    markFinishedIfDrained();
    return;
  }
  if (ev.type === "header") {
    session.board = ev.board;
    session.statusPrefix = `${ev.algorithm} vs ${ev.board.id} (${ev.tiebreaker})`;
    $("status").textContent = session.statusPrefix + (session.paused ? " — paused" : " — playing…");
    drawBoard(session.board, []);
    return;
  }
  session.queue.push(ev);
  if (ev.type === "path" && ev.total) session.progressTotal = ev.total;
  if (ev.type === "expand" && ev.expand_total) session.progressTotal = ev.expand_total;
}

function play(mode) {
  stopSession();
  const file = $("replaySel").value;
  if (!file) {
    $("status").textContent = "Pick a replay from the list (or Record first).";
    return;
  }

  const stride = Math.max(1, parseInt($("stride").value, 10) || 1);
  const url = `/api/replay/stream?file=${encodeURIComponent(file)}&mode=${mode}&stride=${stride}`;
  const es = new EventSource(url);
  session = {
    mode,
    queue: [],
    qIn: 0,
    paused: false,
    finished: false,
    streamDone: false,
    board: null,
    nodes: [],
    exp: 0,
    bt: 0,
    tie: 0,
    progressTotal: 0,
    progressCurrent: 0,
    es,
    accum: 0,
    lastTick: performance.now(),
    statusPrefix: "",
  };
  $("sExp").textContent = "0";
  $("sBt").textContent = "0";
  $("sTie").textContent = "0";
  updateProgress(0, 0);
  $("status").textContent = mode === "solution" ? "Buffering solution…" : "Buffering search trace…";
  updateTransportUi();

  es.onmessage = (msg) => ingestEvent(JSON.parse(msg.data));
  es.onerror = () => {
    if (!session) return;
    session.streamDone = true;
    es.close();
    session.es = null;
    markFinishedIfDrained();
  };
}

function togglePause() {
  if (!session || session.finished) return;
  session.paused = !session.paused;
  session.lastTick = performance.now();
  $("status").textContent = session.statusPrefix + (session.paused ? " — paused" : " — playing…");
  updateTransportUi();
}

function stepOneFrame() {
  if (!session || session.qIn >= session.queue.length) return;
  session.paused = true;
  applyQueuedEvent(session.queue[session.qIn++]);
  session.lastTick = performance.now();
  markFinishedIfDrained();
  $("status").textContent = session.statusPrefix + " — paused";
  updateTransportUi();
}

function restartPlayback() {
  if (!session) return;
  session.qIn = 0;
  session.paused = true;
  session.finished = false;
  session.accum = 0;
  session.lastTick = performance.now();
  session.exp = 0;
  session.bt = 0;
  session.tie = 0;
  session.progressCurrent = 0;
  $("sExp").textContent = "0";
  $("sBt").textContent = "0";
  $("sTie").textContent = "0";
  updateProgress(0, session.progressTotal);
  if (session.board) drawBoard(session.board, []);
  $("status").textContent = session.statusPrefix + " — paused (restart)";
  updateTransportUi();
}

function bindUi() {
  $("setSel").onchange = async () => {
    try {
      await refreshBoards();
      await refreshReplays();
    } catch (e) {
      $("status").textContent = "ERROR: " + e.message;
    }
  };
  $("fps").oninput = () => {
    const v = Math.min(MAX_FPS, Math.max(1, parseInt($("fps").value, 10) || 1));
    $("fps").value = String(v);
    $("fpsVal").textContent = String(v);
  };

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
      if (r.path) {
        $("replaySel").value = r.path;
        play("solution");
      }
    } catch (e) {
      $("status").textContent = "ERROR: " + e.message;
    } finally {
      $("recordBtn").disabled = false;
    }
  };

  $("playBtn").onclick = () => play("solution");
  $("playSearchBtn").onclick = () => play("search");
  $("pauseBtn").onclick = () => togglePause();
  $("stepBtn").onclick = () => stepOneFrame();
  $("restartBtn").onclick = () => restartPlayback();
}

bindUi();
refreshSets().catch((e) => {
  $("status").textContent = "Could not load API: " + e.message + " — is the visualiser server running?";
});
