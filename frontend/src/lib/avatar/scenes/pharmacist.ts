import { Group, Mesh, MeshBasicMaterial, PlaneGeometry, DoubleSide, PointLight, Vector3 } from "three";
import { type Act, between, box, drift, during, glow, hand, type Hold, lerp, picture, posture, ramp, type Scene, solid, spark, v } from "./parts";

const LOOP = 7.5, COLOURS = ["#ff5c9a", "#52e6c4", "#6358e0", "#f5c274", "#8f86ff", "#3a9fd8"];

/** A medicine box with a plain cross, no real product. */
function carton(colour: string, size = 1) {
  const art = picture(192, 128, (g) => { g.fillStyle = "#ffffff"; g.fillRect(0, 0, 192, 128); g.fillStyle = colour; g.fillRect(0, 86, 192, 42); g.fillRect(24, 26, 12, 40); g.fillRect(10, 40, 40, 12); g.fillStyle = "#8b88a8"; g.fillRect(66, 30, 96, 10); g.fillRect(66, 50, 64, 8); }).map;
  const pack = new Group();
  box(0.13 * size, 0.085 * size, 0.05 * size, solid("#ffffff", 0.55), v(0, 0, 0), pack, 0.003);
  for (const side of [1, -1]) { const face = new Mesh(new PlaneGeometry(0.128 * size, 0.083 * size), solid("#ffffff", 0.5, { map: art })); face.position.z = side * 0.0256 * size; if (side < 0) face.rotation.y = Math.PI; pack.add(face); }
  return pack;
}

/** A box comes off the shelf, crosses the counter and drops into the bag. */
export const pharmacist: Scene = ([rig], set): Act => {
  const u = rig.entry!.height / 1.7, frame = solid("#332c62", 0.45), top = solid("#ece9fb", 0.35);
  // Shelves on the person's right.
  const shelf = new Group(); shelf.position.set(-0.8 * u, 0, 0.02); shelf.rotation.y = 0.5; set.add(shelf);
  for (const x of [-0.42, 0.42]) box(0.025, 2.0 * u, 0.24, frame, v(x, 1.0 * u, 0), shelf);
  box(0.84, 2.0 * u, 0.012, solid("#1b1645", 0.7), v(0, 1.0 * u, -0.12), shelf);
  const rows = [0.72, 1.02, 1.32, 1.62, 1.92];
  rows.forEach((y, r) => { box(0.84, 0.02, 0.24, frame, v(0, y * u, 0), shelf); box(0.82, 0.006, 0.006, glow("#7a6ff2", 1.4), v(0, y * u - 0.012, 0.12), shelf, 0.002);
    if (r < 4) for (let i = 0; i < 5; i++) { if (r === 2 && i === 3) continue; const pack = carton(COLOURS[(r * 2 + i) % 6], 1 + ((i + r) % 3) * 0.12); pack.position.set(-0.31 + i * 0.155, y * u + 0.058, 0.03); pack.rotation.y = ((i * 7 + r) % 5 - 2) * 0.05; shelf.add(pack); } });
  shelf.updateMatrixWorld(true);
  // Counter and bag.
  box(1.9, 0.045, 0.42, top, v(0.22, 0.93 * u, 0.56 * u), set, 0.015); box(1.8, 0.9 * u, 0.34, frame, v(0.22, 0.455 * u, 0.56 * u), set, 0.02); box(1.84, 0.01, 0.01, glow("#ff5c9a", 1.2), v(0.22, 0.9 * u, 0.56 * u + 0.2), set, 0.003);
  const bag = new Group(); bag.position.set(0.32 * u, 0.955 * u, 0.55 * u); bag.rotation.y = -0.2; set.add(bag);
  const paper = solid("#f3e3cc", 0.9, { side: DoubleSide });
  for (const [w, x, z, turn] of [[0.23, 0, 0.065, 0], [0.23, 0, -0.065, 0], [0.13, 0.115, 0, Math.PI / 2], [0.13, -0.115, 0, Math.PI / 2]] as const) { const side = new Mesh(new PlaneGeometry(w, 0.25), paper); side.position.set(x, 0.125, z); side.rotation.y = turn; bag.add(side); }
  const mark = new Mesh(new PlaneGeometry(0.1, 0.1), new MeshBasicMaterial({ transparent: true, map: picture(96, 96, (g) => { g.fillStyle = "#0f6b55"; g.fillRect(38, 14, 20, 68); g.fillRect(14, 38, 68, 20); }).map })); mark.position.set(0, 0.12, 0.067); bag.add(mark);
  const packs = COLOURS.map((c) => { const p = carton(c, 1.12); p.visible = false; set.add(p); return p; });
  const ticks = [0, 1, 2].map((i) => { const s = spark("plus", i % 2 ? "#ff7fae" : "#52e6c4", 0.08); set.add(s); return s; });
  const lamp = new PointLight("#b9b2ff", 0.8, 2.4); lamp.position.set(-0.5, 1.9 * u, 0.6); set.add(lamp);

  const from = shelf.localToWorld(v(0.155, 1.32 * u + 0.058, 0.12)).applyMatrix4(set.matrixWorld.clone().invert()), over = v(0.24 * u, 1.36 * u, 0.5 * u), inside = v(0.32 * u, 1.06 * u, 0.55 * u);
  const rest: Hold = { at: v(-0.2 * u, 1.03 * u, 0.36 * u), fingers: v(0.35, -0.12, 1), palm: v(0.1, -1, 0) }, steady: Hold = { at: v(0.45 * u, 1.13 * u, 0.4 * u), fingers: v(-0.35, 0.05, 1), palm: v(-1, -0.15, -0.2) };
  const wave: Hold = { at: v(0.42 * u, 1.46 * u, 0.24 * u), fingers: v(0, 1, 0.1), palm: v(0, 0, 1) };
  return {
    view: { at: v(-0.16 * u, 1.24 * u, 0), tall: 1.5 * u, wide: 1.95, yaw: 0.12 }, still: 3.5,
    update(time, step, mood) {
      const t = time % LOOP, turn = Math.floor(time / LOOP), pack = packs[turn % packs.length];
      const out = ramp(t, 0.4, 1.7), carry = ramp(t, 2.1, 4.0), drop = ramp(t, 4.4, 4.85), back = ramp(t, 4.7, 6), hello = during(mood.poked, 0, 2.2, 0.45);
      const p = new Vector3().copy(from).lerp(over, carry); p.z += Math.sin(carry * Math.PI) * 0.16; p.y += Math.sin(carry * Math.PI) * 0.05;
      packs.forEach((x) => { x.visible = x === pack && t < 4.9; });
      pack.position.copy(p).lerp(inside, drop * drop); pack.rotation.set(drop * 0.8, lerp(0.5, 0.05, carry), 0); pack.scale.setScalar(ramp(t, 0, 0.35) * (1 - drop * 0.25) || 0.001);
      // The hand closes on the box from the right.
      const grab = (at: Vector3): Hold => ({ at: at.clone().add(v(-0.1 * u, 0.02, -0.1 * u)), fingers: v(0.55, 0.12, 1), palm: v(1, 0, -0.35) });
      hand(rig, "R", between(between(rest, grab(p), out), rest, back));
      wave.fingers.x = 0.15 + Math.sin(time * 11) * 0.45;
      hand(rig, "L", between(steady, wave, hello));
      rig.grip("R", lerp(0.1, 0.34, ramp(t, 1.6, 2)) * (1 - ramp(t, 4.4, 4.7)) + 0.1, 0.3); rig.grip("L", 0.18 * (1 - hello), 0.2);
      const atShelf = ramp(t, 0.1, 0.8) * (1 - carry), glance = Math.max(hello, during(t, 5.3, 7.2, 0.5));
      posture(rig, time, mood, { turn: atShelf * -1.15 + (1 - atShelf) * (1 - glance) * 0.6 * ramp(t, 2, 3.2), nod: lerp(0.32 * carry, 0, glance) - atShelf * 0.02, follow: glance });
      rig.face(time, step, glance);
      const thud = during(t, 4.8, 5.3, 0.15); bag.scale.set(1 + thud * 0.05, 1 - thud * 0.05, 1 + thud * 0.05);
      ticks.forEach((s, i) => drift(s, (t - 4.85 - i * 0.18) / 1.7, v(0.32 * u, 1.2 * u, 0.58 * u), 0.42, i + 1));
    },
  };
};
