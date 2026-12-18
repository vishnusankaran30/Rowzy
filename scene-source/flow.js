// Source of ../flow.bundle.js. Plays a query step by step. Each row is a ceramic tile that moves.
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

const data = JSON.parse(document.getElementById("data").textContent);
const { frames, blocks, acts, ui } = data;
const $ = (id) => document.getElementById(id);
const stage = $("stage");
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
let now = 0, timer = null, scene3d = null;
const marks = new Set();
const say = (key, values = {}) => ui[key].replace(/\{(\w+)\}/g, (_, k) => values[k]);

// ---------- text and buttons ----------
const runOrder = [...new Set(frames.map((f) => f.line))];   // the numbers beside the code
blocks.forEach(({ title, lines }) => {
  const box = document.createElement("section");
  if (title) { const h = document.createElement("h2"); h.textContent = title; box.append(h); }
  const ol = document.createElement("ol");
  lines.forEach(([line, text]) => {
    const li = document.createElement("li"), b = document.createElement("button"), n = document.createElement("b"), s = document.createElement("span");
    n.textContent = runOrder.indexOf(line) + 1; s.textContent = text;
    b.append(n, s); b.onclick = () => { stop(); go(frames.findIndex((f) => f.line === line)); };
    b.dataset.line = line; li.append(b); ol.append(li);
  });
  box.append(ol); $("code").append(box);
});
const rich = (el, text) => {   // `x` becomes <code>, always as text, never as HTML
  el.replaceChildren(...text.split("`").map((t, i) => {
    if (i % 2 === 0) return document.createTextNode(t);
    const c = document.createElement("code"); c.textContent = t; return c; }));
};
const canGuess = () => frames[now + 1]?.part === "WHERE" && frames[now + 1].act === frames[now].act && frames[now].kind === "rows";
const units = (f) => f.kind === "groups" ? new Set(f.objects.map((o) => o.g)).size : f.objects.length;

function show(note) {
  const f = frames[now], n = units(f);
  document.querySelectorAll("#code button").forEach((b) => {
    if (b.dataset.line !== f.line) return b.removeAttribute("aria-current");
    b.setAttribute("aria-current", "step");
    const box = $("code"), y = b.offsetTop - box.offsetTop;   // scroll only the code, not the page
    if (y < box.scrollTop || y + b.offsetHeight > box.scrollTop + box.clientHeight) box.scrollTop = y - 40;
  });
  rich($("text"), f.text);
  const count = say((f.kind === "groups" ? "group" : "row") + (n === 1 ? "" : "s"), { n });
  $("note").textContent = note || (f.focus ? "" : count) + (canGuess() ? " " + say("guess") : "");
  $("back").disabled = now === 0; $("next").disabled = now === frames.length - 1;
}
function go(to) {
  if (to < 0 || to >= frames.length || to === now) return;
  let note = "";
  if (to === now + 1 && marks.size) {
    const left = new Set(frames[to].objects.map((o) => o.k));
    const gone = frames[now].objects.filter((o) => !left.has(o.k)).map((o) => o.k);
    const hit = gone.filter((k) => marks.has(k)).length, wrong = marks.size - hit;
    note = hit === gone.length && !wrong ? say("perfect", { n: hit })
      : say("found", { n: hit, all: gone.length }) + (wrong ? " " + say("wrong", { n: wrong }) : "");
  }
  marks.clear();
  const from = now; now = to;
  show(note);
  scene3d?.change(from, to);
}
function stop() { clearInterval(timer); timer = null; $("play").textContent = ui.play; }
for (const id of ["next", "back", "play"]) $(id).textContent = ui[id];
$("next").onclick = () => { stop(); go(now + 1); };
$("back").onclick = () => { stop(); go(now - 1); };
$("play").onclick = () => {
  if (timer) return stop();
  $("play").textContent = ui.pause;
  go(now === frames.length - 1 ? 0 : now + 1);
  timer = setInterval(() => { if (now >= frames.length - 1) stop(); else go(now + 1); }, 3600);
};
addEventListener("keydown", (e) => { if (e.key === "ArrowRight") $("next").click(); if (e.key === "ArrowLeft") $("back").click(); });

// ---------- 3D ----------
const D = 0.64, H = 0.34, ROW = 0.74, SEG = 0.14, PX = 150;
const PAINT = { t0: "#f5f2ff", t1: "#a9c8f5", t2: "#a8dcc0", t3: "#f0c6a6", head: "#4b4680", out: "#b7a1ff", none: "#8984a8", label: "#b7a1ff", answer: "#ff9ecb" };
const DARK = new Set(["t0", "t1", "t2", "t3", "label", "out", "answer"]);
const str = (v) => v === null || v === undefined ? "NULL" : typeof v === "number" && !Number.isInteger(v) ? String(+v.toFixed(2)) : String(v);

function build3d() {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.VSMShadowMap;
  stage.appendChild(renderer.domElement);
  const scene = new THREE.Scene();
  scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.03).texture;
  scene.environmentIntensity = 0.36;

  // Column widths follow the longest text
  const wide = (texts) => Math.min(2.7, Math.max(0.72, 0.36 + 0.152 * Math.max(...texts.map((t) => str(t).length))));
  const widths = acts.map(({ tables, names }, a) => {
    const mine = frames.filter((f) => f.act === a), rows = mine.filter((f) => f.kind !== "out").flatMap((f) => f.objects), outs = mine.filter((f) => f.kind === "out").flatMap((f) => f.objects);
    return { seg: tables.map((t, i) => t.columns.map((c, j) => wide([c, ...rows.map((o) => o.segs[i]?.[j] ?? "")]))), out: names.map((c, j) => wide([c, ...outs.map((o) => o.out[j])])) };
  });
  const sum = (a) => a.reduce((x, y) => x + y, 0);

  const mats = Object.fromEntries(Object.entries(PAINT).map(([k, color]) => [k, new THREE.MeshPhysicalMaterial({
    color, roughness: 0.42, clearcoat: 0.5, clearcoatRoughness: 0.22, transparent: k === "none", opacity: k === "none" ? 0.45 : 1 })]));
  const red = new THREE.MeshPhysicalMaterial({ color: "#b3261e", roughness: 0.4, clearcoat: 0.5 });
  const amber = new THREE.MeshPhysicalMaterial({ color: "#ffbe4d", roughness: 0.4, clearcoat: 0.5 });
  const pink = new THREE.MeshPhysicalMaterial({ color: "#ff9ecb", roughness: 0.4, clearcoat: 0.5 });
  const boxes = new Map(), inks = new Map();
  const box = (w) => { const k = w.toFixed(3); if (!boxes.has(k)) boxes.set(k, new RoundedBoxGeometry(w, H, D, 4, 0.07)); return boxes.get(k); };
  const ink = (widths, texts, dark, bold) => {
    const key = JSON.stringify([widths, texts, dark, bold]);
    if (inks.has(key)) return inks.get(key);
    const cv = document.createElement("canvas"); cv.width = Math.ceil(sum(widths) * PX); cv.height = Math.ceil(D * PX);
    const g = cv.getContext("2d"); let x = 0;
    g.font = `${bold ? 600 : 500} 39px Outfit,"Segoe UI",Roboto,Helvetica,Arial,sans-serif`; g.textBaseline = "middle";
    widths.forEach((w, i) => {
      let t = str(texts[i]); const room = w * PX - 30, full = t;
      while (t.length > 1 && g.measureText(t).width > room) t = t.slice(0, -1);
      if (t !== full) t = t.slice(0, -1) + "\u2026";
      g.fillStyle = dark ? "#1b1a2b" : "#fff"; g.fillText(t, x + 20, cv.height / 2 + 2); x += w * PX;
    });
    const map = new THREE.CanvasTexture(cv); map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = renderer.capabilities.getMaxAnisotropy();
    const m = new THREE.MeshBasicMaterial({ map, transparent: true, toneMapped: false, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2 });
    inks.set(key, m); return m;
  };
  const tile = (widths, texts, kind, bold) => {
    const w = sum(widths), g = new THREE.Group(), body = new THREE.Mesh(box(w), mats[kind]);
    body.castShadow = kind !== "none"; body.receiveShadow = true; body.userData.paint = mats[kind];
    const label = new THREE.Mesh(new THREE.PlaneGeometry(w, D), ink(widths, texts, DARK.has(kind), bold));
    label.rotation.x = -Math.PI / 2; label.position.y = H / 2 + 0.003;
    g.add(body, label); g.userData.w = w; return g;
  };
  const line = (tiles) => {   // put tiles side by side, centered
    const g = new THREE.Group(), total = sum(tiles.map((t) => t.userData.w)) + SEG * (tiles.length - 1);
    let x = -total / 2;
    for (const t of tiles) { t.position.x = x + t.userData.w / 2; x += t.userData.w + SEG; g.add(t); }
    g.userData.w = total; return g;
  };
  const make = (o, a) => o.out ? line([tile(widths[a].out, o.out, "out")])
    : line(o.segs.map((v, i) => v ? tile(widths[a].seg[i], v, "t" + i % 4) : tile([sum(widths[a].seg[i])], ["NULL"], "none")));
  const header = (f) => f.kind === "out" ? line([tile(widths[f.act].out, acts[f.act].names, "head", true)])
    : line(acts[f.act].tables.slice(0, f.objects[0]?.segs.length || acts[f.act].tables.length).map((t, i) => tile(widths[f.act].seg[i], t.columns, "head", true)));

  // Where each object of a frame belongs
  const layout = (f) => {
    const at = new Map(), labels = []; let z = ROW * 1.15;
    if (f.kind === "groups") {
      const piles = new Map();
      f.objects.forEach((o) => piles.set(o.g, [...(piles.get(o.g) || []), o]));
      for (const pile of piles.values()) {
        const start = z;
        pile.forEach((o) => { at.set(o.k, new THREE.Vector3(0, H / 2, z)); z += ROW; });
        labels.push([`${pile[0].label} (${pile.length})`, start]); z += ROW * 0.6;
      }
    } else f.objects.forEach((o) => { at.set(o.k, new THREE.Vector3(o.k === f.focus ? 0.6 : 0, H / 2 + (o.k === f.focus ? 0.12 : 0), z)); z += ROW; });
    return { at, labels, depth: Math.max(z, ROW * 3) };
  };
  const kin = (a, b) => a.k === b.k || a.k.startsWith(b.k + "|") || b.k.startsWith(a.k + "|") || (a.g && a.g === b.k) || (b.g && b.g === a.k);

  const span = 13;
  const key = new THREE.DirectionalLight("#fff0da", 3.1);
  key.castShadow = true; key.shadow.mapSize.set(4096, 4096); key.shadow.radius = 5; key.shadow.normalBias = 0.03;
  Object.assign(key.shadow.camera, { left: -span, right: span, top: span, bottom: -span, near: 0.1, far: 80 });
  scene.add(key, key.target);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(200, 200), new THREE.ShadowMaterial({ opacity: 0.55 }));
  floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);

  const camera = new THREE.PerspectiveCamera(26, 1, 0.1, 500);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableZoom = controls.enablePan = false; controls.rotateSpeed = 0.5;   // the page must still scroll
  controls.minPolarAngle = 0.3; controls.maxPolarAngle = 1.15; controls.minAzimuthAngle = -0.6; controls.maxAzimuthAngle = 0.6;
  renderer.domElement.style.touchAction = "pan-y";
  let view = new THREE.Vector3(-0.16, 1, 0.72).normalize();

  let live = new Map(), extras = [], moves = [], running = false, size = { x0: -3, x1: 3, d: 5 }, sideKey = "";
  const draw = () => renderer.render(scene, camera);
  const ease = (k) => 1 - (1 - k) ** 3;
  const loop = (t) => {
    moves = moves.filter((m) => {
      const k = Math.min(1, Math.max(0, (t - m.t0) / m.time));
      if (t >= m.t0) m.step(ease(k), k);
      if (k === 1) m.done?.();
      return k < 1;
    });
    draw();
    if (moves.length) requestAnimationFrame(loop); else { running = false; document.body.dataset.ready = now + 1; }
  };
  const move = (delay, time, step, done) => {
    if (still) { step(1, 1); done?.(); return; }
    moves.push({ t0: performance.now() + delay, time, step, done });
  };
  const run = () => { delete document.body.dataset.ready; if (!running) { running = true; requestAnimationFrame(loop); } };
  const slide = (g, to, delay, time, done) => { let a = null; move(delay, time, (k) => { a ??= g.position.clone(); g.position.lerpVectors(a, to, k); }, done); };
  const paint = (g, m) => g.traverse((x) => { if (x.userData.paint) x.material = m || x.userData.paint; });

  const frameCamera = (delay) => {
    const w = stage.clientWidth, h = stage.clientHeight; if (!w || !h) return;
    camera.aspect = w / h; camera.updateProjectionMatrix();
    const p = new THREE.Vector3(), probe = camera.clone(), z0 = -ROW, z1 = size.d - ROW * 0.4;
    let target = null, d = Infinity;
    for (let part = 0.2; part <= 0.8; part += 0.03) {   // the near end looks larger, so the best center is not the middle
      const t = new THREE.Vector3((size.x0 + size.x1) / 2, 0, z0 + (z1 - z0) * part);
      for (let x = 11; x < Math.min(d, 200); x *= 1.02) {
        probe.position.copy(view).multiplyScalar(x).add(t); probe.lookAt(t); probe.updateMatrixWorld();
        if ([size.x0, size.x1].every((x) => [z0, z1].every((z) => { p.set(x, 0.2, z).project(probe); return Math.abs(p.x) < 0.95 && Math.abs(p.y) < 0.94; }))) { d = x; target = t; break; }
      }
    }
    if (!target) return;
    const t0 = controls.target.clone(), p0 = camera.position.clone(), p1 = view.clone().multiplyScalar(d).add(target);
    const set = (k) => { controls.target.lerpVectors(t0, target, k); camera.position.lerpVectors(p0, p1, k); camera.lookAt(controls.target);
      key.target.position.copy(controls.target); key.position.copy(controls.target).add(new THREE.Vector3(-9, 14, -3)); };
    if (delay === null) set(1); else move(delay, 700, set);
  };
  const fit = () => { renderer.setSize(stage.clientWidth, stage.clientHeight); frameCamera(null); controls.update(); draw(); };
  controls.addEventListener("change", draw);
  controls.addEventListener("start", () => { moves = moves.filter((m) => m.time !== 700); });
  controls.addEventListener("end", () => { view = camera.position.clone().sub(controls.target).normalize(); });

  const dress = (f, plan, delay) => {   // header and group labels
    extras.forEach((e) => scene.remove(e)); extras = [];
    const head = header(f); head.position.set(0, H / 2, 0); scene.add(head); extras.push(head);
    const w = head.userData.w || 4; let lw = 0;
    for (const [text, z] of plan.labels) {
      const lab = line([tile([wide([text])], [text], "label", true)]); lw = Math.max(lw, lab.userData.w);
      lab.position.set(-w / 2 - lab.userData.w / 2 - 0.25, H / 2, z); lab.visible = still;
      scene.add(lab); extras.push(lab);
      move(delay + 500, 250, (k) => { lab.visible = true; lab.scale.setScalar(Math.max(0.01, k)); });
    }
    // Answers of subqueries wait on the right, in pink
    const sides = [...f.side, ...(f.mine ? [f.mine] : [])], key = JSON.stringify(sides), fresh = key !== sideKey;
    let right = w / 2, z = 0, order = 0;
    sideKey = key;
    const boxes3 = sides.map((s) => {
      const cols = s.names.map((c, j) => wide([c, ...s.rows.map((r) => r[j])])), title = [wide([s.title])];
      return { s, cols, title, w: Math.max(sum(cols), title[0]) };
    });
    const gap = 0.9, wideSide = Math.max(0, ...boxes3.map((x) => x.w));
    boxes3.forEach(({ s, cols, title, w: bw }) => {
      const put = (g) => {
        g.position.set(w / 2 + gap + g.userData.w / 2, H / 2, z); z += ROW; scene.add(g); extras.push(g);
        if (!fresh) return;
        const home = g.position.clone(), i = order++; g.visible = still;
        move(delay + 260 + i * 90, 520, (k) => { g.visible = true; g.position.set(home.x + (1 - k) * 2.5, home.y + Math.sin(k * Math.PI) * 0.5, home.z); });
      };
      put(line([tile(title, [s.title], "head", true)]));
      put(line([tile(cols, s.names, "head", true)]));
      if (s.rows.length) s.rows.forEach((r) => put(line([tile(cols, r, "answer")])));
      else put(line([tile([Math.max(1.5, sum(cols))], ["0 rows"], "none")]));
      z += ROW * 0.5;
    });
    if (boxes3.length) right += gap + wideSide;
    size = { x0: -w / 2 - (lw ? lw + 0.4 : 0), x1: right, d: Math.max(plan.depth, z) };
  };
  const settle = () => { moves.forEach((m) => { m.step(1, 1); m.done?.(); }); moves = []; };   // finish a running step at once

  const change = (from, to) => {
    settle();
    const A = from === null ? { objects: [] } : frames[from], B = frames[to], plan = layout(B);
    const jump = from !== null && A.act !== B.act;   // another query starts, so no tile continues
    const next = new Map(), taken = new Set();
    const leaving = jump ? [] : A.objects.filter((o) => !B.objects.some((x) => kin(o, x)));
    const wait = leaving.length && !still && to > from ? 750 : 0;
    A.objects.forEach((o) => paint(live.get(o.k)));
    if (jump) A.objects.forEach((o) => {   // the old tiles slide to the side where the answer waits
      const g = live.get(o.k), away = g.position.clone(); away.x += to > from ? 9 : -9;
      slide(g, away, 0, 420, () => scene.remove(g));
    });
    B.objects.forEach((o, i) => {
      const old = live.get(o.k), source = !jump && A.objects.find((x) => x.k === o.k), home = plan.at.get(o.k);
      const same = source && JSON.stringify([source.segs, source.out]) === JSON.stringify([o.segs, o.out]);
      let g;
      if (same) { g = old; taken.add(o.k); slide(g, home, wait + i * 25, 800); }
      else {
        const parents = jump ? [] : A.objects.filter((x) => kin(x, o)), parent = parents[0] && live.get(parents[0].k);
        g = make(o, B.act); scene.add(g);
        g.position.copy(parent ? parent.position : home); if (!parent) g.position.y += 4;
        g.visible = still;
        const delay = wait + (jump ? 320 : 0) + (parent ? 420 + i * 30 : i * 70);
        move(delay, 1, () => { g.visible = true; });
        slide(g, home, delay, parent ? 560 : 620);
        for (const p of parents) if (!B.objects.some((x) => x.k === p.k && x.k !== o.k)) {
          const pg = live.get(p.k); if (taken.has(p.k)) continue; taken.add(p.k);
          slide(pg, parent.position.clone(), wait, 420, () => scene.remove(pg));
        }
      }
      if (o.k === B.focus) paint(g, pink);
      g.userData.o = o; next.set(o.k, g);
    });
    leaving.forEach((o, i) => {
      const g = live.get(o.k), side = 5 + (g.userData.w || 4);
      if (!wait) { scene.remove(g); return; }
      paint(g, red);
      const a = g.position.clone();
      move(500 + i * 45, 750, (_, k) => { g.position.set(a.x + side * k, a.y + Math.sin(k * 2.2) * 1.1 - k * k * 3.2, a.z); g.rotation.z = -k * 1.6; }, () => scene.remove(g));
    });
    live = next; dress(B, plan, wait); frameCamera(from === null ? null : wait); run();
  };

  // Click a row to guess that WHERE will remove it
  const ray = new THREE.Raycaster(), m2 = new THREE.Vector2(); let down = null;
  const hit = (e) => { const r = renderer.domElement.getBoundingClientRect();
    m2.set(((e.clientX - r.left) / r.width) * 2 - 1, 1 - ((e.clientY - r.top) / r.height) * 2); ray.setFromCamera(m2, camera);
    let x = ray.intersectObjects([...live.values()])[0]?.object; while (x && !x.userData.o) x = x.parent; return x; };
  renderer.domElement.addEventListener("pointerdown", (e) => { down = [e.clientX, e.clientY]; });
  renderer.domElement.addEventListener("pointerup", (e) => {
    if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 6 || !canGuess()) return;
    const g = hit(e); if (!g) return;
    const k = g.userData.o.k, on = !marks.has(k); on ? marks.add(k) : marks.delete(k); stop();
    paint(g, on ? amber : null); draw();
    $("note").textContent = say("marked", { n: marks.size });
  });
  renderer.domElement.addEventListener("pointermove", (e) => { if (!e.buttons) renderer.domElement.style.cursor = canGuess() && hit(e) ? "pointer" : "grab"; });

  change(null, 0);
  new ResizeObserver(fit).observe(stage); fit();
  window.flowTest = { screen: (k) => { const p = live.get(k).position.clone(); p.y += H / 2; p.project(camera); const r = renderer.domElement.getBoundingClientRect(); return [r.left + (p.x + 1) / 2 * r.width, r.top + (1 - p.y) / 2 * r.height]; } };
  return { change };
}

show();
// The tile labels are drawn once, so the font must be ready first
document.fonts.load("500 39px Outfit").catch(() => {}).then(() => { scene3d = build3d(); if (now) scene3d.change(0, now); }).catch((err) => {
  console.error(err);
  stage.textContent = "This browser cannot show the 3D view. You can still read each step and the result.";
});
