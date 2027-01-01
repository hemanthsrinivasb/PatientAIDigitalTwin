import { AdditiveBlending, CanvasTexture, Color, DoubleSide, Group, MathUtils, Mesh, MeshBasicMaterial, MeshStandardMaterial, type Object3D, PlaneGeometry, SRGBColorSpace, Vector3 } from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import type { Dress, Limb, Rig } from "../rig";

export type Role = "doctor" | "admin" | "pharmacist" | "nurse" | "caregiver";
/** What the visitor does: where the pointer is, how long ago they clicked, and a number the page wants shown. */
export interface Mood { x: number; y: number; poked: number; count: number }
export interface Act {
  /** The middle of the picture, how much must fit in it, and how far the set is turned. */
  view: { at: Vector3; tall: number; wide: number; yaw: number };
  /** The moment shown to people who asked for less motion. */
  still: number;
  update: (time: number, step: number, mood: Mood) => void;
}
export interface Player { key: string; dress?: Dress }
export interface Character { id: string; label: string; players: Player[] }
export type Scene = (rigs: Rig[], set: Group) => Act;

export const { clamp, lerp, smoothstep } = MathUtils;
export const v = (x: number, y: number, z: number) => new Vector3(x, y, z);
/** 0 before `from`, 1 after `to`, smooth between. */
export const ramp = (t: number, from: number, to: number) => smoothstep(t, from, to);
/** Up and down again. */
export const during = (t: number, a: number, b: number, ease = 0.4) => ramp(t, a, a + ease) * (1 - ramp(t, b - ease, b));

// ---- things ----
export function solid(color: string, rough = 0.6, extra: ConstructorParameters<typeof MeshStandardMaterial>[0] = {}) { return new MeshStandardMaterial({ color, roughness: rough, ...extra }); }
export const glow = (color: string, strength = 1) => new MeshBasicMaterial({ color: new Color(color).multiplyScalar(strength), toneMapped: false });
export function box(w: number, h: number, d: number, material: MeshStandardMaterial | MeshBasicMaterial, at: Vector3, into: Object3D, round = 0.006) {
  const mesh = new Mesh(new RoundedBoxGeometry(w, h, d, 3, Math.min(round, w / 2.1, h / 2.1, d / 2.1)), material);
  mesh.position.copy(at); into.add(mesh); return mesh;
}
/** A picture drawn with canvas. Redraw it by calling `paint` again. */
export function picture(w: number, h: number, draw: (g: CanvasRenderingContext2D, t: number) => void) {
  const canvas = document.createElement("canvas"); canvas.width = w; canvas.height = h;
  const g = canvas.getContext("2d")!, map = new CanvasTexture(canvas);
  map.colorSpace = SRGBColorSpace; map.anisotropy = 8;
  const paint = (t = 0) => { draw(g, t); map.needsUpdate = true; };
  paint(); return { map, paint };
}
/** A report without a single real word or value on it. */
function report(kind: number) {
  return picture(420, 594, (g) => {
    g.fillStyle = "#ffffff"; g.fillRect(0, 0, 420, 594);
    g.fillStyle = "#4b45a8"; g.fillRect(0, 0, 420, 14); g.beginPath(); g.arc(58, 66, 22, 0, 7); g.fill();
    g.fillStyle = "#17132f"; g.fillRect(96, 48, 180, 14); g.fillStyle = "#a9a5c6"; g.fillRect(96, 72, 120, 9);
    const line = (y: number, wide: number, hot = false) => { g.fillStyle = hot ? "#d63f78" : "#c9c6dc"; g.fillRect(36, y, wide, 9); g.fillStyle = hot ? "#d63f78" : "#8b88a8"; g.fillRect(320, y, 60, 9); };
    if (kind % 3 === 0) for (let i = 0; i < 6; i++) line(124 + i * 28, 150 + ((i * 53) % 90), i === 2);
    if (kind % 3 === 1) { g.fillStyle = "#e5e3f6"; g.fillRect(36, 116, 348, 170); [70, 120, 90, 145, 110, 130].forEach((n, i) => { g.fillStyle = i === 3 ? "#d63f78" : "#6358e0"; g.fillRect(58 + i * 54, 274 - n, 32, n); }); }
    if (kind % 3 === 2) { g.fillStyle = "#0a0820"; g.fillRect(36, 116, 348, 170); g.strokeStyle = "#52e6c4"; g.lineWidth = 5; g.beginPath(); for (let x = 0; x < 348; x++) { const p = x % 116; g.lineTo(36 + x, 206 - (p > 46 && p < 54 ? 62 : p >= 54 && p < 62 ? -34 : Math.sin(p / 9) * 5)); } g.stroke(); }
    for (let i = 0; i < 7; i++) line(320 + i * 28, 130 + ((i * 71 + kind * 37) % 130), i === kind % 7);
    g.strokeStyle = "#0f6b55"; g.lineWidth = 6; g.beginPath(); g.arc(340, 548, 20, 0, 7); g.moveTo(331, 548); g.lineTo(338, 556); g.lineTo(351, 540); g.stroke();
  }).map;
}
/** One sheet, printed on both sides and slightly bent, so it looks like paper from anywhere. */
export function sheet(kind: number, size = 1) {
  const page = new Group(), w = 0.215 * size, h = 0.304 * size, map = report(kind);
  const material = new MeshStandardMaterial({ map, roughness: 0.75, emissive: "#ffffff", emissiveMap: map, emissiveIntensity: 0.16, transparent: true });
  for (const back of [false, true]) {
    const flat = new PlaneGeometry(w, h, 10, 6), at = flat.getAttribute("position");
    for (let i = 0; i < at.count; i++) at.setZ(i, Math.cos((at.getX(i) / w) * Math.PI) * (back ? -1 : 1) * 0.012 * size + (back ? 0.0006 : -0.0006) * -1);
    flat.computeVertexNormals();
    const side = new Mesh(flat, material); if (back) side.rotation.y = Math.PI; page.add(side);
  }
  return { page, material };
}
/** A glowing tick or heart that floats up from something. */
export function spark(shape: "tick" | "heart" | "plus", colour: string, size = 0.09) {
  const { map } = picture(96, 96, (g) => {
    g.clearRect(0, 0, 96, 96); g.strokeStyle = g.fillStyle = "#ffffff"; g.lineWidth = 9; g.lineCap = g.lineJoin = "round";
    if (shape === "tick") { g.globalAlpha = 0.25; g.beginPath(); g.arc(48, 48, 38, 0, 7); g.fill(); g.globalAlpha = 1; g.beginPath(); g.moveTo(30, 50); g.lineTo(43, 63); g.lineTo(67, 35); g.stroke(); }
    if (shape === "plus") { g.beginPath(); g.moveTo(48, 24); g.lineTo(48, 72); g.moveTo(24, 48); g.lineTo(72, 48); g.stroke(); }
    if (shape === "heart") { g.beginPath(); g.moveTo(48, 78); g.bezierCurveTo(-6, 42, 22, 6, 48, 32); g.bezierCurveTo(74, 6, 102, 42, 48, 78); g.fill(); }
  });
  const mesh = new Mesh(new PlaneGeometry(size, size), new MeshBasicMaterial({ map, color: colour, transparent: true, depthWrite: false, side: DoubleSide, toneMapped: false, blending: AdditiveBlending }));
  mesh.visible = false; return mesh;
}
/** `age` from 0 to 1: appear, drift up and fade. */
export function drift(mesh: Mesh, age: number, from: Vector3, rise = 0.5, seed = 0) {
  mesh.visible = age > 0 && age < 1;
  if (!mesh.visible) return;
  mesh.position.set(from.x + Math.sin(age * 5 + seed) * 0.05 + Math.sin(seed * 7) * 0.08 * age, from.y + age * rise, from.z);
  mesh.scale.setScalar(0.4 + ramp(age, 0, 0.18) * 0.6); (mesh.material as MeshBasicMaterial).opacity = ramp(age, 0, 0.12) * (1 - ramp(age, 0.55, 1));
}

// ---- people ----
/** Breathing, balance, and where the head and eyes go. `nod` looks down, `turn` looks to the person's left. */
export function posture(rig: Rig, t: number, mood: Mood, { nod = 0, turn = 0, lean = 0, follow = 1, seed = 0 } = {}) {
  const breath = Math.sin(t * 1.5 + seed), sway = Math.sin(t * 0.55 + seed), slow = Math.sin(t * 0.37 + 1 + seed), x = mood.x * follow + turn, y = mood.y * follow;
  rig.set("spine05", lean * 0.4, sway * 0.012 + turn * 0.06, sway * 0.01);
  rig.set("spine03", lean * 0.35 - 0.006 * breath, x * 0.05, -sway * 0.01);
  rig.set("spine01", lean * 0.25 + 0.012 * breath, x * 0.06, 0);
  rig.set("neck02", nod * 0.42 + y * 0.08 - 0.008 * breath - lean * 0.2, x * 0.2, slow * 0.012);
  rig.set("head", nod * 0.58 + y * 0.14 - lean * 0.25, x * 0.34, slow * 0.02 - x * 0.03);
  for (const side of ["L", "R"]) rig.set(`eye_${side}`, clamp(nod * 0.35 + y * 0.12, -0.3, 0.4), clamp(x * 0.2, -0.4, 0.4));
}
/** An arm that just hangs. */
export function hang(rig: Rig, side: Limb, t: number) {
  const out = side === "L" ? 1 : -1, by = rig.rest[side] + out * (0.015 * Math.sin(t * 1.5) + 0.01 * Math.sin(t * 0.55));
  rig.set(`shoulder01_${side}`, 0, 0, by * 0.12); rig.set(`upperarm01_${side}`, 0.03, 0, by * 0.88); rig.set(`lowerarm01_${side}`, -0.2, 0, rig.fore[side]);
  rig.set(`lowerarm02_${side}`); rig.set(`wrist_${side}`);
  for (let f = 2; f <= 5; f++) rig.curl(side, f, 0.1 + f * 0.035);
}
export interface Hold { at: Vector3; fingers: Vector3; palm: Vector3 }
/** From one hold to another. */
export const between = (a: Hold, b: Hold, k: number): Hold => ({ at: a.at.clone().lerp(b.at, k), fingers: a.fingers.clone().normalize().lerp(b.fingers.clone().normalize(), k), palm: a.palm.clone().normalize().lerp(b.palm.clone().normalize(), k) });
/** Elbows point down, out and a little back unless told otherwise. */
export function hand(rig: Rig, side: Limb, hold: Hold, elbow = v(side === "L" ? 0.55 : -0.55, -1, -0.35)) { rig.reach(side, hold.at, { elbow, fingers: hold.fingers, palm: hold.palm }); }
