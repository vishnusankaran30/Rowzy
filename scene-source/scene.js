// Source of ../scene.bundle.js. Each part of the query is a stack of ceramic discs.
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

const stages = JSON.parse(document.getElementById("data").textContent);
const stage = document.getElementById("stage");
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
const COLORS = { "": "#f5f2ff", Low: "#ffbe4d", Medium: "#ffbe4d", High: "#b3261e" };
const R = 0.92, DISC = 0.2, STEP = 0.215, PITCH = 2.3;

function start() {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.VSMShadowMap;
  stage.appendChild(renderer.domElement);

  const scene = new THREE.Scene();
  scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.03).texture;
  scene.environmentIntensity = 0.36;

  // Disc count uses a log scale, so 60,000 rows and 10 rows both fit
  const discs = (rows) => rows === null ? 3 : rows === 0 ? 0 : Math.min(22, 1 + Math.round(Math.log10(rows) * 3));
  const n = stages.length, width = n * PITCH + 0.5, depth = 3.5;
  const top = Math.max(1, ...stages.map((s) => discs(s.rows))) * STEP;
  const span = Math.max(width, 9);

  const key = new THREE.DirectionalLight("#fff0da", 3.1);
  key.position.set(-span * 0.55, span * 0.9, span * 0.45);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.radius = 5; key.shadow.normalBias = 0.03;
  const b = span * 0.72;
  Object.assign(key.shadow.camera, { left: -b, right: b, top: b, bottom: -b, near: 0.1, far: span * 4 });
  scene.add(key);

  const table = new THREE.Mesh(new THREE.PlaneGeometry(200, 200), new THREE.ShadowMaterial({ opacity: 0.55 }));
  table.rotation.x = -Math.PI / 2; table.position.y = -0.5; table.receiveShadow = true;
  scene.add(table);

  const base = new THREE.Mesh(new RoundedBoxGeometry(width, 0.5, depth, 5, 0.12),
    new THREE.MeshPhysicalMaterial({ color: "#3d3968", roughness: 0.5, clearcoat: 0.4, clearcoatRoughness: 0.3 }));
  base.position.y = -0.25; base.castShadow = base.receiveShadow = true;
  scene.add(base);

  // A disc with rounded edges
  const c = 0.05, h = DISC / 2, outline = [new THREE.Vector2(0, -h)];
  for (let i = 0; i <= 5; i++) { const a = -Math.PI / 2 + i / 5 * Math.PI / 2; outline.push(new THREE.Vector2(R - c + c * Math.cos(a), -h + c + c * Math.sin(a))); }
  for (let i = 0; i <= 5; i++) { const a = i / 5 * Math.PI / 2; outline.push(new THREE.Vector2(R - c + c * Math.cos(a), h - c + c * Math.sin(a))); }
  outline.push(new THREE.Vector2(0, h));
  const disc = new THREE.LatheGeometry(outline, 72);
  const mats = Object.fromEntries(Object.entries(COLORS).map(([k, color]) => [k,
    new THREE.MeshPhysicalMaterial({ color, roughness: 0.4, clearcoat: 0.55, clearcoatRoughness: 0.2 })]));

  const moving = [];
  stages.forEach((s, i) => {
    const x = (i + 0.5) * PITCH - n * PITCH / 2;
    const count = discs(s.rows);
    for (let k = 0; k < count; k++) {
      const m = new THREE.Mesh(disc, mats[s.level] || mats[""]);
      m.castShadow = m.receiveShadow = true;
      m.position.set(x, DISC / 2 + k * STEP, -0.55);
      m.userData = { y: m.position.y, delay: i * 130 + k * 26 };
      scene.add(m); moving.push(m);
    }
    const cv = document.createElement("canvas");
    cv.width = 640; cv.height = 300;
    const g = cv.getContext("2d");
    const font = 'Outfit,"Segoe UI",Roboto,Helvetica,Arial,sans-serif';
    g.textAlign = "center"; g.fillStyle = "#fff";
    g.font = `600 104px ${font}`;
    g.fillText(s.name, 320, 120, 610);
    g.font = `400 84px ${font}`; g.fillStyle = "#d6cdfb";
    const rows = s.rows === null ? "" : s.rows.toLocaleString("en-IN") + (s.rows === 1 ? " row" : " rows");
    g.fillText(rows, 320, 235, 610);
    const map = new THREE.CanvasTexture(cv);
    map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = renderer.capabilities.getMaxAnisotropy();
    const label = new THREE.Mesh(new THREE.PlaneGeometry(2.14, 1.0), new THREE.MeshBasicMaterial({ map, transparent: true, toneMapped: false }));
    label.rotation.x = -Math.PI / 2; label.position.set(x, 0.006, 1.1);
    scene.add(label);
  });

  const camera = new THREE.PerspectiveCamera(26, 1, 0.1, 500);
  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableZoom = controls.enablePan = false;   // the page must still scroll
  controls.minPolarAngle = 0.5; controls.maxPolarAngle = 1.25;
  controls.minAzimuthAngle = -0.6; controls.maxAzimuthAngle = 0.6; controls.rotateSpeed = 0.5;
  renderer.domElement.style.touchAction = "pan-y";
  const target = new THREE.Vector3(0, top * 0.36, 0);
  controls.target.copy(target);
  const view = new THREE.Vector3(-0.28, 0.72, 1).normalize();

  const draw = () => renderer.render(scene, camera);
  const fit = () => {
    const w = stage.clientWidth, hgt = stage.clientHeight;
    if (!w || !hgt) return;
    renderer.setSize(w, hgt);
    camera.aspect = w / hgt; camera.updateProjectionMatrix();
    if (camera.position.lengthSq() > 0) view.copy(camera.position).sub(target).normalize();
    const p = new THREE.Vector3();
    for (let d = 17; d < 400; d *= 1.02) {
      camera.position.copy(view).multiplyScalar(d).add(target); camera.lookAt(target); camera.updateMatrixWorld();
      const ok = [-1, 1].every((sx) => [-1, 1].every((sz) => [-0.5, top + 0.2].every((y) => {
        p.set(sx * width / 2, y, y > 0 ? -0.55 + sz * R : sz * depth / 2).project(camera);
        return Math.abs(p.x) < 0.95 && Math.abs(p.y) < 0.92;
      })));
      if (ok) break;
    }
    controls.update(); draw();
  };
  controls.addEventListener("change", draw);
  new ResizeObserver(fit).observe(stage);
  fit();

  if (still) { document.body.dataset.ready = "1"; return; }
  const t0 = performance.now();
  const tick = (now) => {
    let busy = false;
    for (const m of moving) {
      const k = Math.min(1, Math.max(0, (now - t0 - m.userData.delay) / 480));
      if (k < 1) busy = true;
      m.visible = k > 0; m.position.y = m.userData.y + (1 - k) ** 3 * 4;
    }
    draw();
    if (busy) requestAnimationFrame(tick); else document.body.dataset.ready = "1";
  };
  requestAnimationFrame(tick);
}

document.fonts.load("600 104px Outfit").catch(() => {}).then(start).catch((err) => {
  console.error(err);
  stage.textContent = "This browser cannot show the 3D view. All results are still listed on this page.";
});
