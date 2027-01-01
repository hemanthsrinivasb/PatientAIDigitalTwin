import { type Act, between, drift, during, hand, hang, type Hold, posture, type Scene, spark, v } from "./parts";

/** Two people hand in hand. The caregiver waves; the other looks up and smiles. */
export const caregiver: Scene = ([rig, other], set): Act => {
  const u = rig.entry!.height / 1.7, w = (other.entry!.height / 1.7) * 0.92;
  rig.group.position.set(-0.3, 0, 0); rig.group.rotation.y = 0.16; other.group.position.set(0.3, 0, 0.03); other.group.rotation.y = -0.16; other.group.scale.setScalar(0.92);
  const hearts = Array.from({ length: 5 }, (_, i) => { const s = spark(i % 3 === 2 ? "plus" : "heart", ["#ff7fae", "#ff5c9a", "#8f86ff"][i % 3], 0.075 + (i % 2) * 0.03); set.add(s); return s; });
  return {
    view: { at: v(0, 1.17 * u, 0), tall: 1.5 * u, wide: 1.8, yaw: 0 }, still: 2,
    update(time, step, mood) {
      const t = time % 9, up = Math.max(during(t, 0.7, 3.4, 0.6), during(mood.poked, 0, 2.6, 0.4)), fond = during(t, 4.2, 8, 0.8);
      posture(rig, time, mood, { turn: fond * 0.85, nod: fond * 0.08, follow: 1 - fond });
      posture(other, time, mood, { turn: fond * -0.8, nod: fond * -0.04, lean: 0.06, follow: 1 - fond, seed: 2 });
      // Joined hands between them, swinging a little.
      set.updateMatrixWorld(true);
      const join = v(0, (0.88 + Math.sin(time * 1.1) * 0.006) * u, 0.17 + Math.sin(time * 1.1) * 0.02), mine = rig.group.worldToLocal(set.localToWorld(join.clone().add(v(-0.028, 0.09, 0)))), theirs = other.group.worldToLocal(set.localToWorld(join.clone().add(v(0.028, 0.09, 0.012))));
      hand(rig, "L", { at: mine, fingers: v(0.12, -1, 0.3), palm: v(1, 0.1, 0) }); hand(other, "R", { at: theirs, fingers: v(-0.12, -1, 0.2), palm: v(-1, 0, 0) });
      rig.grip("L", 0.45, 0.3); other.grip("R", 0.45, 0.3); hang(other, "L", time);
      const down: Hold = { at: v(-0.27 * u, 0.86 * u, 0.12 * u), fingers: v(0.05, -1, 0.3), palm: v(1, 0, 0) }, wave: Hold = { at: v(-0.4 * u, 1.48 * u, 0.22 * u), fingers: v(-0.1 + Math.sin(time * 10) * 0.42, 1, 0.1), palm: v(0, 0, 1) };
      hand(rig, "R", between(down, wave, up)); rig.grip("R", 0.22 * (1 - up), 0.1);
      rig.face(time, step, Math.max(up, fond)); other.face(time, step, Math.max(fond, up * 0.7));
      hearts.forEach((s, i) => drift(s, (((time + i * 1.1) % 5.5) / 5.5) * 1.5 - 0.2, v((i - 2) * 0.05, 1.2 * w, 0.1), 0.75, i * 2.3));
    },
  };
};
