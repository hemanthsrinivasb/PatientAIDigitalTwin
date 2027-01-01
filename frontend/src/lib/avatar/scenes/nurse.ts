import { Group, Mesh, MeshBasicMaterial, PlaneGeometry, PointLight, Quaternion } from "three";
import { type Act, between, box, drift, during, hand, type Hold, lerp, picture, posture, type Scene, solid, spark, v } from "./parts";

const TAP = 1.9, ROWS = 5;

/** Works through a list on a tablet. Each tap sends a tick into the air. */
export const nurse: Scene = ([rig], set): Act => {
  const u = rig.entry!.height / 1.7, tablet = new Group(); set.add(tablet);
  let done = 0;
  const screen = picture(300, 400, (g) => {
    g.fillStyle = "#100c30"; g.fillRect(0, 0, 300, 400); g.fillStyle = "#6358e0"; g.fillRect(0, 0, 300, 54); g.fillStyle = "#ffffff"; g.fillRect(22, 22, 130, 11);
    for (let i = 0; i < ROWS; i++) { const on = i < done; g.fillStyle = "#1f1a4c"; g.beginPath(); g.roundRect(16, 72 + i * 63, 268, 50, 12); g.fill(); g.fillStyle = on ? "#52e6c4" : "#3a3470"; g.beginPath(); g.arc(44, 97 + i * 63, 13, 0, 7); g.fill(); if (on) { g.strokeStyle = "#0a0820"; g.lineWidth = 4; g.beginPath(); g.moveTo(38, 97 + i * 63); g.lineTo(43, 102 + i * 63); g.lineTo(51, 92 + i * 63); g.stroke(); } g.fillStyle = on ? "#716da0" : "#d9d6f5"; g.fillRect(70, 86 + i * 63, 110 + ((i * 47) % 80), 9); g.fillStyle = "#716da0"; g.fillRect(70, 102 + i * 63, 70 + ((i * 31) % 50), 7); }
  });
  box(0.2, 0.27, 0.011, solid("#23204a", 0.35, { metalness: 0.5 }), v(0, 0, 0), tablet, 0.01);
  const lit = new Mesh(new PlaneGeometry(0.182, 0.25), new MeshBasicMaterial({ map: screen.map, toneMapped: false })); lit.position.z = 0.0062; tablet.add(lit);
  const cross = new Mesh(new PlaneGeometry(0.06, 0.06), new MeshBasicMaterial({ transparent: true, map: picture(64, 64, (g) => { g.fillStyle = "#ff7fae"; g.fillRect(25, 8, 14, 48); g.fillRect(8, 25, 48, 14); }).map })); cross.position.z = -0.0062; cross.rotation.y = Math.PI; tablet.add(cross);
  const shine = new PointLight("#8f86ff", 0.06, 1); set.add(shine);
  const ticks = Array.from({ length: 4 }, (_, i) => { const s = spark("tick", i % 2 ? "#a79fff" : "#52e6c4", 0.12); set.add(s); return s; });
  const wave: Hold = { at: v(-0.4 * u, 1.45 * u, 0.24 * u), fingers: v(0, 1, 0.1), palm: v(0, 0, 1) };
  let shown = -1;
  return {
    view: { at: v(0, 1.2 * u, 0), tall: 1.42 * u, wide: 1.35, yaw: -0.35 }, still: 2.4,
    update(time, step, mood) {
      const turn = Math.floor(time / TAP), t = time - turn * TAP, round = turn % (ROWS + 2), working = round < ROWS;
      const press = during(t, 0.55, 1.05, 0.2) * +working, glance = Math.max(during(mood.poked, 0, 2.2, 0.45), during(time % (TAP * (ROWS + 2)), TAP * ROWS + 0.1, TAP * (ROWS + 2) - 0.1, 0.5)), hello = during(mood.poked, 0, 2.2, 0.45);
      done = working ? round + (t > 0.8 ? 1 : 0) : ROWS;
      if (done !== shown) { shown = done; screen.paint(); }
      const p = v(0.05 * u, (1.13 + Math.sin(time * 1.5) * 0.004) * u, 0.33 * u);
      // The screen faces the nurse, tipped back.
      tablet.position.copy(p); tablet.quaternion.setFromAxisAngle(v(0, 1, 0), Math.PI - 0.16).multiply(new Quaternion().setFromAxisAngle(v(1, 0, 0), -0.75));
      shine.position.set(p.x, p.y + 0.12, p.z - 0.12);
      hand(rig, "L", { at: p.clone().add(v(0.17 * u, -0.09 * u, -0.045 * u)), fingers: v(-1, 0.1, 0.5), palm: v(-0.25, 0.8, -0.5) });
      const row = lerp(0.07, -0.08, Math.min(round, ROWS - 1) / (ROWS - 1)), over: Hold = { at: v(-0.08 * u, (1.24 + row * 0.75) * u, (0.225 + row * 0.55) * u), fingers: v(0.42, -0.5, 0.75), palm: v(0.35, -0.8, -0.5) };
      over.at.addScaledVector(v(0.35, -0.6, 0.7), press * 0.035);
      wave.fingers.x = -0.15 + Math.sin(time * 11) * 0.45;
      hand(rig, "R", between(over, wave, hello));
      rig.grip("L", 0.3, 0.3); rig.grip("R", 0.62 * (1 - hello), 0.35 * (1 - hello)); rig.curl("R", 2, 0.06);
      posture(rig, time, mood, { nod: lerp(0.42, 0, glance), turn: lerp(0.08, 0.35, glance), follow: 0.15 + glance * 0.85 });
      rig.group.position.x = Math.sin(time * 0.55) * 0.006;
      rig.face(time, step, Math.max(glance, 0.25));
      ticks.forEach((s, i) => { const mine = Math.floor((turn - i) / ticks.length) * ticks.length + i, age = (time - mine * TAP - 0.8) / 3.2; drift(s, mine >= 0 && mine % (ROWS + 2) < ROWS ? age : 0, v(p.x - 0.3, p.y + 0.1, p.z), 0.55, i * 1.7); });
    },
  };
};
