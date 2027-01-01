import { CatmullRomCurve3, CylinderGeometry, Group, Mesh, Quaternion, TubeGeometry, Vector3 } from "three";
import type { Rig } from "../rig";
import { type Act, between, clamp, during, hand, type Hold, lerp, posture, ramp, type Scene, sheet, solid, v } from "./parts";

const LOOP = 11;

function stethoscope(rig: Rig) {
  const hung = new Group(), heart = rig.entry!.sites.heart.at, front = heart[2], black = solid("#20242f", 0.35), steel = solid("#d9dde6", 0.2, { metalness: 0.9 });
  const path = new CatmullRomCurve3([v(0.075, heart[1] - 0.06, front + 0.022), v(0.09, heart[1] + 0.05, front + 0.02), v(0.1, 0.13, front * 0.55 + 0.035), v(0.088, 0.21, 0.03), v(0, 0.235, -0.065), v(-0.088, 0.21, 0.03), v(-0.1, 0.13, front * 0.55 + 0.035), v(-0.09, heart[1] + 0.03, front + 0.02), v(-0.072, heart[1] - 0.12, front + 0.022)]);
  hung.add(new Mesh(new TubeGeometry(path, 80, 0.0065, 10), black));
  const bell = new Mesh(new CylinderGeometry(0.021, 0.024, 0.014, 28), steel); bell.rotation.x = Math.PI / 2; bell.position.set(-0.072, heart[1] - 0.135, front + 0.024); hung.add(bell);
  rig.bones.spine01.add(hung);
}

/** Reports fly past. The doctor catches one, reads it, nods, looks up at you, and sends it on. */
export const doctor: Scene = ([rig], set): Act => {
  const tall = rig.entry!.height, u = tall / 1.7;
  stethoscope(rig);
  const caught = sheet(0), { page } = caught; set.add(page);
  const flock = Array.from({ length: 9 }, (_, i) => { const s = sheet(i + 1, 0.8); set.add(s.page); return s; });

  const reading = v(0, 1.19 * u, 0.4 * u), tilt = new Quaternion().setFromAxisAngle(v(1, 0, 0), -0.42);
  const start = v(-1.25, 2.0 * u, -0.3), snatch = v(-0.5 * u, 1.5 * u, 0.32 * u), away = v(1.3, 2.05 * u, -0.4);
  const restR: Hold = { at: v(-0.3 * u, 0.92 * u, 0.14 * u), fingers: v(0.1, -1, 0.35), palm: v(1, 0, 0) }, restL: Hold = { at: v(0.3 * u, 0.92 * u, 0.14 * u), fingers: v(-0.1, -1, 0.35), palm: v(-1, 0, 0) };
  const ready: Hold = { at: v(-0.47 * u, 1.36 * u, 0.27 * u), fingers: v(-0.25, 1, 0.25), palm: v(-0.2, 0.1, 1) };
  // Fingers behind the page, thumbs in front of it.
  const heldR = (p: Vector3): Hold => ({ at: p.clone().add(v(-0.168 * u, -0.1 * u, 0.035 * u)), fingers: v(1, 0.62, 0.05), palm: v(0.1, 0.12, -1) });
  const heldL = (p: Vector3): Hold => ({ at: p.clone().add(v(0.168 * u, -0.1 * u, 0.035 * u)), fingers: v(-1, 0.62, 0.05), palm: v(-0.1, 0.12, -1) });

  return {
    view: { at: v(0, 1.2 * u, 0), tall: 1.42 * u, wide: 1.5, yaw: 0.28 }, still: 5,
    update(time, step, mood) {
      const t = time % LOOP, fly = clamp(t / 1.7, 0, 1), take = ramp(t, 1.75, 2.7), go = ramp(t, 8.7, 10.2), read = during(t, 2.3, 7.2, 0.7);
      // The page: in on an arc, held, then away to the other side.
      const p = new Vector3();
      if (t < 1.7) { p.lerpVectors(start, snatch, 1 - (1 - fly) ** 2); p.y += Math.sin(fly * Math.PI) * 0.22; p.x += Math.sin(t * 7) * 0.05 * (1 - fly); }
      else p.lerpVectors(snatch, reading, take);
      p.y += read * Math.sin(time * 1.5) * 0.004;
      if (go) { p.lerp(away, go * go); p.y += Math.sin(go * Math.PI) * 0.18; }
      page.position.copy(p); page.position.z += 0.035 * (1 - take); page.quaternion.copy(tilt);
      const loose = (1 - ramp(t, 1.3, 2.4)) + go;
      if (loose) page.rotateZ(Math.sin(t * 5) * 0.5 * loose).rotateY(loose * 0.55).rotateX(Math.sin(t * 4) * 0.6 * loose);
      caught.material.opacity = ramp(t, 0, 0.4) * (1 - ramp(t, 9.7, 10.2));

      const up = during(t, 0.35, 9.3, 0.9), hold = ramp(t, 1.6, 2.2) * (1 - ramp(t, 8.6, 9.2)), second = ramp(t, 2.0, 2.8) * (1 - ramp(t, 8.5, 9.3));
      const rest = p.clone(); if (go) rest.copy(reading);
      const hello = during(mood.poked, 0, 2.2, 0.45), nod = during(t, 5.3, 6.6, 0.3) * Math.sin((t - 5.3) * 7) * 0.09;
      const watch = (1 - ramp(t, 1.9, 2.6)) * ramp(t, 0.1, 0.6), after = ramp(t, 8.9, 9.4) * (1 - ramp(t, 10.1, 10.8));
      posture(rig, time, mood, { nod: read * 0.44 * (1 - hello * 0.8) + nod - watch * 0.16 - after * 0.1, turn: watch * -0.95 + after * 0.9 + read * Math.sin(time * 1.9) * 0.05, follow: 1 - Math.max(read * 0.85, watch, after) });
      hand(rig, "R", between(between(restR, ready, up), heldR(rest), hold));
      const wave: Hold = { at: v(0.36 * u, 1.46 * u, 0.24 * u), fingers: v(0.15 + Math.sin(time * 11) * 0.45, 1, 0.1), palm: v(0, 0, 1) };
      hand(rig, "L", between(between(restL, heldL(reading), second), wave, hello));
      rig.grip("R", lerp(0.2, lerp(0.05, 0.3, hold), up), 0.35 * hold); rig.grip("L", lerp(0.2, 0.3, second) * (1 - hello), 0.35 * second);
      rig.face(time, step, Math.max(during(t, 7, 9.6, 0.5), hello));

      // As many pages in the air as there are values waiting, within reason.
      const many = clamp(mood.count || 4, 3, flock.length);
      flock.forEach((s, i) => {
        s.page.visible = i < many;
        const a = (i / many) * Math.PI * 2 + time * 0.16, wide = 1.02 + (i % 3) * 0.17;
        s.page.position.set(Math.sin(a) * wide, (1.2 + Math.sin(time * 0.5 + i * 2.1) * 0.13 + ((i * 0.37) % 0.6) - 0.22) * u, Math.cos(a) * 0.55 - 0.75);
        s.page.rotation.set(Math.sin(time * 0.6 + i) * 0.35, a * 0.4 + Math.sin(time * 0.4 + i) * 0.5, Math.sin(time * 0.5 + i * 1.7) * 0.3);
        s.material.opacity = 0.9;
      });
    },
  };
};
