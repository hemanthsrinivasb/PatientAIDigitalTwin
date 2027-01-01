import { AdditiveBlending, CylinderGeometry, DoubleSide, Group, Mesh, MeshBasicMaterial, PlaneGeometry, PointLight, RingGeometry } from "three";
import { type Act, box, clamp, during, glow, hand, lerp, picture, posture, ramp, type Scene, solid, v } from "./parts";

const LOOP = 12;
const wobble = (n: number) => Math.abs(Math.sin(n * 12.9898) * 43758.5453) % 1;

/** The screen shows made-up shapes only, never figures from the platform. */
function dashboard(g: CanvasRenderingContext2D, t: number) {
  g.fillStyle = "#0d0a28"; g.fillRect(0, 0, 768, 432);
  g.fillStyle = "#1b1645"; g.fillRect(0, 0, 118, 432); for (let i = 0; i < 6; i++) { g.fillStyle = i === Math.floor(t / 4) % 6 ? "#ff5c9a" : "#4b45a8"; g.fillRect(24, 40 + i * 44, 70, 12); }
  g.strokeStyle = "#52e6c4"; g.lineWidth = 6; g.beginPath(); for (let x = 0; x <= 380; x += 8) g.lineTo(150 + x, 120 - Math.sin(x / 42 + t * 1.3) * 26 - Math.sin(x / 17 + t) * 10); g.stroke();
  for (let i = 0; i < 12; i++) { const h = 40 + Math.sin(t * 0.9 + i * 0.8) * 22 + wobble(i) * 40; g.fillStyle = i % 4 === 1 ? "#ff5c9a" : "#7a6ff2"; g.fillRect(152 + i * 31, 392 - h, 20, h); }
  g.lineWidth = 20; g.strokeStyle = "#2b2752"; g.beginPath(); g.arc(648, 112, 56, 0, 7); g.stroke(); g.strokeStyle = "#ff5c9a"; g.beginPath(); g.arc(648, 112, 56, -1.57, -1.57 + 4 + Math.sin(t * 0.6)); g.stroke();
  // Lines being typed.
  const typed = (t * 1.1) % 6;
  for (let i = 0; i < 6; i++) { const full = 90 + wobble(i + 3) * 80, now = clamp(typed - i, 0, 1); g.fillStyle = "#ada6ff"; g.fillRect(556, 236 + i * 27, full * now, 10); if (typed > i && typed < i + 1) { g.fillStyle = "#ffffff"; g.fillRect(560 + full * now, 231 + i * 27, 8, 20); } }
}

/** At the desk, typing. Now and then a glance up at the visitor. */
export const admin: Scene = ([rig], set): Act => {
  const u = rig.entry!.height / 1.7, seat = rig.sit(0.12), drop = seat - rig.hips;
  rig.group.position.y = drop;
  const top = 0.7 * u, wood = solid("#e4def8", 0.4), dark = solid("#1a1738", 0.4, { metalness: 0.3 }), pale = solid("#e9e7f7", 0.5), violet = glow("#7a6ff2", 1.3);
  const desk = new Group(); set.add(desk);
  box(0.78, 0.035, 1.5, wood, v(0, top - 0.018, 0), desk, 0.012); desk.rotation.y = Math.PI / 2; desk.position.set(0, 0, 0.72 * u);
  box(0.012, 0.012, 1.46, violet, v(0.392, top - 0.03, 0), desk, 0.004);
  for (const z of [-0.68, 0.68]) { for (const x of [-0.3, 0.3]) box(0.032, top - 0.04, 0.032, pale, v(x, (top - 0.04) / 2, z), desk, 0.008); box(0.62, 0.028, 0.032, pale, v(0, 0.02, z), desk, 0.008); }
  // Chair.
  const chair = solid("#5b53c4", 0.7), back = box(0.46 * u, 0.56 * u, 0.06, chair, v(0, seat + 0.42 * u, -0.2 * u), set, 0.05); back.rotation.x = -0.1;
  box(0.48 * u, 0.07, 0.46 * u, chair, v(0, seat - 0.115 * u, 0.02), set, 0.03);
  const pole = new Mesh(new CylinderGeometry(0.03, 0.03, seat - 0.2, 16), dark); pole.position.set(0, (seat - 0.12) / 2, 0); set.add(pole);
  for (let i = 0; i < 5; i++) { const foot = box(0.28, 0.03, 0.04, dark, v(0, 0.035, 0), set); foot.rotation.y = (i / 5) * Math.PI * 2; foot.translateX(0.13); }
  // Screen, turned a little towards the visitor.
  const display = new Group(), face = picture(768, 432, dashboard); display.position.set(0.36 * u, top, 0.76 * u); display.rotation.y = Math.PI + 0.85; set.add(display);
  box(0.78, 0.45, 0.022, dark, v(0, 0.36, 0), display, 0.012); box(0.045, 0.14, 0.02, dark, v(0, 0.08, -0.02), display); box(0.24, 0.012, 0.16, dark, v(0, 0.006, -0.02), display);
  const lit = new Mesh(new PlaneGeometry(0.752, 0.423), new MeshBasicMaterial({ map: face.map, toneMapped: false })); lit.position.set(0, 0.36, 0.0125); display.add(lit);
  const light = new PointLight("#8f86ff", 0.7, 2); light.position.set(0.15 * u, top + 0.35, 0.55 * u); set.add(light);
  // Keyboard. Keys light up where a finger lands.
  const board = new Group(); board.position.set(0, top + 0.008, 0.5 * u); set.add(board);
  box(0.4, 0.014, 0.14, dark, v(0, 0, 0), board, 0.006);
  const keys = Array.from({ length: 48 }, (_, i) => box(0.026, 0.008, 0.024, solid("#cfcaf6", 0.5, { emissive: "#ff5c9a", emissiveIntensity: 0 }), v(-0.176 + (i % 12) * 0.032, 0.01, -0.048 + Math.floor(i / 12) * 0.032), board, 0.003));
  // Mug, plant and notes.
  const mug = new Mesh(new CylinderGeometry(0.036, 0.032, 0.085, 28), solid("#ff5c9a", 0.4)); mug.position.set(-0.5 * u, top + 0.043, 0.86 * u); set.add(mug);
  const pot = new Mesh(new CylinderGeometry(0.055, 0.042, 0.09, 24), pale); pot.position.set(0.6 * u, top + 0.045, 0.42 * u); set.add(pot);
  const leaf = solid("#2fa98c", 0.6, { side: DoubleSide }), leaves = Array.from({ length: 9 }, (_, i) => { const l = box(0.034, 0.2, 0.004, leaf, v(0, 0.03, 0), pot, 0.002); l.geometry.translate(0, 0.1, 0); l.rotation.set(0.2 + (i % 3) * 0.22, i * 0.7, 0, "YXZ"); return l; });
  // Panels of light over the desk.
  const panels = [0, 1, 2].map((i) => {
    const art = picture(256, 160, (g, t) => { g.clearRect(0, 0, 256, 160); g.fillStyle = "rgba(122,111,242,.22)"; g.beginPath(); g.roundRect(4, 4, 248, 152, 18); g.fill(); g.strokeStyle = "rgba(173,166,255,.9)"; g.lineWidth = 3; g.stroke();
      if (i === 0) for (let b = 0; b < 7; b++) { const h = 30 + (Math.sin(t + b) + 1) * 34; g.fillStyle = b === 4 ? "#ff5c9a" : "#52e6c4"; g.fillRect(28 + b * 30, 136 - h, 18, h); }
      if (i === 1) { g.strokeStyle = "#52e6c4"; g.lineWidth = 6; g.beginPath(); for (let x = 0; x < 210; x += 6) g.lineTo(24 + x, 84 - Math.sin(x / 24 + t * 1.6) * 32); g.stroke(); }
      if (i === 2) for (let r = 0; r < 4; r++) { g.fillStyle = "#ada6ff"; g.fillRect(62, 34 + r * 29, 100 + wobble(r) * 60, 9); g.fillStyle = (t * 0.8) % 5 > r ? "#52e6c4" : "#4b45a8"; g.beginPath(); g.arc(38, 38 + r * 29, 9, 0, 7); g.fill(); } });
    const mesh = new Mesh(new PlaneGeometry(0.3, 0.19), new MeshBasicMaterial({ map: art.map, transparent: true, side: DoubleSide, depthWrite: false, toneMapped: false })); set.add(mesh); return { art, mesh };
  });
  const ring = new Mesh(new RingGeometry(0.9, 0.906, 96), new MeshBasicMaterial({ color: "#7a6ff2", transparent: true, opacity: 0.5, blending: AdditiveBlending, side: DoubleSide })); ring.rotation.x = -Math.PI / 2; ring.position.set(0, 0.004, 0.4); set.add(ring);

  let painted = -1;
  return {
    view: { at: v(0.38, 0.85 * u, 0), tall: 1.5 * u, wide: 1.95, yaw: 1.2 }, still: 3,
    update(time, step, mood) {
      const t = time % LOOP, glance = Math.max(during(t, 7.6, 10.4, 0.5), during(mood.poked, 0, 2.4, 0.4)), busy = 1 - glance * 0.85, wave = during(mood.poked, 0.1, 2.2, 0.4);
      posture(rig, time, mood, { nod: lerp(0.2 + Math.sin(time * 0.9) * 0.03, -0.02, glance), turn: lerp(0.3 + Math.sin(time * 0.5) * 0.15, -2, glance), lean: 0.13, follow: 0.25 + glance * 0.5 });
      if (time - painted > 0.06 || time < painted || !step) { painted = time; face.paint(time); panels.forEach((p) => p.art.paint(time)); }

      keys.forEach((k) => { const m = k.material as ReturnType<typeof solid>; m.emissiveIntensity = Math.max(0, m.emissiveIntensity - step * 6); k.position.y += (0.01 - k.position.y) * Math.min(1, step * 18); });
      for (const side of ["L", "R"] as const) {
        const out = side === "L" ? 1 : -1, beat = time * 7.2 + (side === "L" ? 0 : 0.5), strike = Math.floor(beat), phase = beat - strike, finger = 2 + Math.floor(wobble(strike + (side === "L" ? 0 : 91)) * 4);
        const slide = Math.sin(time * 1.3 + out) * 0.018, lift = Math.sin(time * 2.6 + out * 2) * 0.004;
        // The wrist floats above the keyboard; the group sits lower than the floor plan, hence `drop`.
        const typing = { at: v(out * (0.105 + slide * out) * u, top + 0.075 * u + lift - drop, 0.375 * u), fingers: v(out * -0.12, -0.2, 1), palm: v(0, -1, -0.15) };
        const waving = { at: v(-0.36 * u, 1.36 * u, 0.24 * u), fingers: v(-0.2 + Math.sin(time * 11) * 0.45, 1, 0.05), palm: v(-0.8, 0, 0.6) };
        const k = side === "R" ? wave : 0;
        hand(rig, side, { at: typing.at.lerp(waving.at, k), fingers: typing.fingers.lerp(waving.fingers, k), palm: typing.palm.lerp(waving.palm, k) }, v(out * 0.8, -1, -0.5));
        for (let f = 2; f <= 5; f++) rig.curl(side, f, (0.36 + (f === finger ? Math.sin(phase * Math.PI) * 0.3 * busy : 0)) * (1 - k), (0.12 + (f === finger ? Math.sin(phase * Math.PI) * 0.22 * busy : 0)) * (1 - k));
        rig.curl(side, 1, 0.25);
        if (phase < 0.3 && step && busy > 0.5) { const key = keys[Math.floor(wobble(strike * 3 + out) * 24) % 24 + (wobble(strike) > 0.5 ? 12 : 0)]; const col = keys.indexOf(key) % 12; const hit = keys[keys.indexOf(key) - col + (side === "L" ? 11 - (col % 6) : col % 6)]; (hit.material as ReturnType<typeof solid>).emissiveIntensity = 1.6; hit.position.y = 0.006; }
      }
      rig.face(time, step, glance);
      light.intensity = 0.6 + Math.sin(time * 3) * 0.08;
      leaves.forEach((l, i) => { l.rotation.z = Math.sin(time * 0.8 + i) * 0.05; });
      panels.forEach(({ mesh }, i) => { const inn = ramp(time, 0.5 + i * 0.35, 1.5 + i * 0.35) || (step ? 0 : 1); mesh.position.set((0.42 + i * 0.12) * u, (1.36 + (i % 2) * 0.1 + Math.sin(time * 0.9 + i) * 0.012) * u, (0.3 + i * 0.33) * u); mesh.rotation.y = -1.2 + Math.sin(time * 0.4 + i) * 0.08; mesh.scale.setScalar(Math.max(0.001, inn)); });
      (ring.material as MeshBasicMaterial).opacity = 0.3 + Math.sin(time * 1.4) * 0.15; ring.scale.setScalar(1 + Math.sin(time * 0.7) * 0.02);
    },
  };
};
