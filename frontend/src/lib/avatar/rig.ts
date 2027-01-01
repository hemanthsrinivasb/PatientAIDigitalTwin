import { Bone, Color, DoubleSide, Group, MathUtils, Matrix4, MeshStandardMaterial, NoColorSpace, type Plane, Quaternion, SkinnedMesh, SRGBColorSpace, type Texture, TextureLoader, Vector3 } from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import type { Tone } from "./person";
import { type ScanKind, type ScanUniforms, survey } from "./scan";

export interface Entry { height: number; outfit: string; normal: string; shoes: string; hair: string; hairColour: string; brows: string; skin: string; sites: Record<string, { bone: string; at: [number, number, number] }> }
/** Work clothes and other changes to one of the people in the manifest. */
export type Dress = Partial<Pick<Entry, "outfit" | "skin" | "hairColour">>;
export type Limb = "L" | "R";
export const SIDES = ["L", "R"] as const;

const ROOT = "/avatars";
let manifest: Promise<Record<string, Entry>> | null = null;
const readManifest = () => (manifest ??= fetch(`${ROOT}/manifest.json`).then((r) => { if (!r.ok) throw new Error("No avatars"); return r.json(); }).catch((e) => { manifest = null; throw e; }));

const { damp, clamp } = MathUtils;
const X = new Vector3(1, 0, 0), Y = new Vector3(0, 1, 0), Z = new Vector3(0, 0, 1);
const q = new Quaternion();

/** One person: the model, its materials and its bones. The stages decide how it moves. */
export class Rig {
  readonly group = new Group();
  readonly bones: Record<string, Bone> = {};
  readonly skins: SkinnedMesh[] = [];
  hair: MeshStandardMaterial | null = null;
  entry: Entry | null = null;
  /** How far each limb must turn from the model's own stance, arms out, to hang naturally. */
  readonly rest = { L: 0, R: 0 }; readonly fore = { L: 0, R: 0 }; readonly leg = { L: 0, R: 0 };
  blinkAt = 2.2;
  private skin: MeshStandardMaterial | null = null;
  private faces: SkinnedMesh[] = [];
  private textures: Texture[] = [];
  private gone = false;
  /** Joint positions in the model's own stance, for reaching. */
  private stance: Record<string, Vector3> = {};

  private async texture(name: string, colour = true) {
    const map = await new TextureLoader().loadAsync(`${ROOT}/textures/${name}.webp`);
    map.flipY = false; map.colorSpace = colour ? SRGBColorSpace : NoColorSpace; map.anisotropy = 8;
    if (this.gone) map.dispose(); else this.textures.push(map);
    return map;
  }

  /** False when the stage was closed while the files were on their way. */
  async load(key: string, tone: Tone, { dress, planes = [], scan }: { dress?: Dress; planes?: Plane[]; scan?: ScanUniforms } = {}) {
    const found = (await readManifest())[key];
    if (!found) throw new Error(`No avatar ${key}`);
    const entry = { ...found, ...dress };
    const [model, skin, outfit, normal, shoes, hair, brows, lashes, eyes] = await Promise.all([
      new GLTFLoader().loadAsync(`${ROOT}/${key}.glb`), this.texture(`${entry.skin}-${tone}`), this.texture(entry.outfit), this.texture(entry.normal, false),
      this.texture(entry.shoes), this.texture(entry.hair), this.texture(entry.brows), this.texture("lashes"), this.texture("eyes")]);
    if (this.gone) return false;
    const strands = new Color(entry.hairColour);
    const cutout = { alphaTest: 0.35, side: DoubleSide, alphaToCoverage: true, clippingPlanes: planes };
    const paint: Record<string, MeshStandardMaterial> = {
      skin: this.skin = new MeshStandardMaterial({ map: skin, roughness: 0.56, clippingPlanes: planes }),
      outfit: new MeshStandardMaterial({ map: outfit, normalMap: normal, roughness: 0.86, side: DoubleSide, clippingPlanes: planes }),
      shoes: new MeshStandardMaterial({ map: shoes, roughness: 0.6, side: DoubleSide, clippingPlanes: planes }),
      eyes: new MeshStandardMaterial({ map: eyes, roughness: 0.12, clippingPlanes: planes, transparent: true, alphaTest: 0.1 }),
      hair: new MeshStandardMaterial({ map: hair, color: strands, roughness: 0.62, ...cutout }),
      brows: new MeshStandardMaterial({ map: brows, color: strands, roughness: 0.9, transparent: true, depthWrite: false, clippingPlanes: planes }),
      lashes: new MeshStandardMaterial({ map: lashes, color: "#1a1212", roughness: 0.9, ...cutout }),
    };
    if (scan) {
      const looks: Record<string, ScanKind> = { hair: "strands", brows: "none", lashes: "none" };
      for (const [name, material] of Object.entries(paint)) survey(material, looks[name] ?? "body", scan);
      scan.uTall.value = entry.height;
    }
    this.hair = paint.hair;
    model.scene.traverse((node) => {
      if (node instanceof Bone) this.bones[node.name] = node;
      if (node instanceof SkinnedMesh) {
        const name = (node.material as MeshStandardMaterial).name;
        (node.material as MeshStandardMaterial).dispose();
        node.material = paint[name]; node.frustumCulled = false;
        this.skins.push(node);
        if (node.morphTargetInfluences?.length) this.faces.push(node);
      }
    });
    this.group.add(model.scene);
    this.entry = entry;
    this.group.updateWorldMatrix(true, true);
    for (const name of Object.keys(this.bones)) this.stance[name] = this.group.worldToLocal(this.spot(name));
    // The models stand with their arms out; measure how far each arm must drop to hang naturally.
    const slant = (from: string, to: string) => { const d = this.spot(to).sub(this.spot(from)); return Math.atan2(d.x, -d.y); };
    for (const side of SIDES) {
      const out = side === "L" ? 1 : -1;
      this.rest[side] = out * 0.13 - slant(`upperarm01_${side}`, `lowerarm01_${side}`);
      this.fore[side] = out * 0.05 - slant(`lowerarm01_${side}`, `wrist_${side}`) - this.rest[side];
      this.leg[side] = out * 0.05 - slant(`upperleg01_${side}`, `foot_${side}`);
      this.stand(side);
    }
    // Straighter legs reach lower, so lift the person back onto the floor.
    const before = this.spot("foot_L").y;
    this.group.updateWorldMatrix(true, true);
    const lift = model.scene.position.y = before - this.spot("foot_L").y;
    for (const at of Object.values(this.stance)) at.y += lift;
    return true;
  }

  spot(bone: string) { return this.bones[bone].getWorldPosition(new Vector3()); }

  async setTone(tone: Tone) {
    if (!this.entry || !this.skin) return false;
    const map = await this.texture(`${this.entry.skin}-${tone}`);
    if (this.gone) return false;
    this.skin.map = map; this.skin.needsUpdate = true;
    return true;
  }

  set(name: string, x = 0, y = 0, z = 0) {
    const bone = this.bones[name];
    if (bone) bone.quaternion.setFromAxisAngle(Z, z).multiply(q.setFromAxisAngle(Y, y)).multiply(q.setFromAxisAngle(X, x));
  }

  /** Eyes that close now and then, and a smile from 0 to 1. */
  face(time: number, step: number, smile: number) {
    let shut = 0;
    if (time > this.blinkAt) { shut = Math.sin(clamp((time - this.blinkAt) / 0.17, 0, 1) * Math.PI); if (time > this.blinkAt + 0.17) this.blinkAt = time + 1.8 + Math.random() * 3.6; }
    for (const face of this.faces) {
      face.morphTargetInfluences![0] = shut;
      face.morphTargetInfluences![1] = damp(face.morphTargetInfluences![1], smile * 0.9, 6, step);
    }
  }

  stand(side: Limb) { this.set(`upperleg01_${side}`, 0, 0, this.leg[side]); this.set(`lowerleg01_${side}`); this.set(`foot_${side}`, 0, 0, -this.leg[side]); }
  /** Thighs forward and shins down. Returns how high the hips are above the floor when the feet rest on it. */
  sit(apart = 0.1) {
    for (const side of SIDES) {
      const out = side === "L" ? 1 : -1;
      this.set(`upperleg01_${side}`, -Math.PI / 2 + 0.06, out * apart, 0); this.set(`lowerleg01_${side}`, Math.PI / 2 - 0.02); this.set(`foot_${side}`);
    }
    return this.stance.lowerleg01_L.y;
  }
  get hips() { return this.stance.upperleg01_L.y; }

  // ---- reaching: the hand goes to a place, and the shoulder and elbow follow ----
  private turnTo(bone: Bone, from: Vector3, to: Vector3) {
    // The parent's turn first, then the smallest turn that lines the limb up with its new direction.
    const parent = bone.parent!.getWorldQuaternion(new Quaternion()), now = from.clone().applyQuaternion(parent).normalize();
    const world = new Quaternion().setFromUnitVectors(now, to.clone().normalize()).multiply(parent);
    bone.quaternion.copy(parent.invert().multiply(world));
    bone.updateWorldMatrix(false, true);
  }
  /**
   * Put one wrist at a point, in the group's own space. `elbow` is the side the elbow points to.
   * `fingers` and `palm` say where the hand points and what the palm faces.
   */
  reach(side: Limb, at: Vector3, { elbow, fingers, palm }: { elbow: Vector3; fingers: Vector3; palm: Vector3 }) {
    const names = [`upperarm01_${side}`, `lowerarm01_${side}`, `wrist_${side}`], [upper, lower, wrist] = names.map((n) => this.bones[n]), [a, b, c] = names.map((n) => this.stance[n]);
    const turned = this.group.getWorldQuaternion(new Quaternion()), scale = this.group.getWorldScale(new Vector3()).x;
    for (const n of [`upperarm02_${side}`, `lowerarm02_${side}`]) this.bones[n].quaternion.identity();
    upper.parent!.updateWorldMatrix(true, false); upper.updateWorldMatrix(false, true);
    const from = upper.getWorldPosition(new Vector3()), goal = this.group.localToWorld(at.clone()), first = b.distanceTo(a) * scale, second = c.distanceTo(b) * scale;
    const way = goal.sub(from), long = clamp(way.length(), Math.abs(first - second) + 0.001, (first + second) * 0.995); way.normalize();
    const along = (first * first - second * second + long * long) / (2 * long), off = Math.sqrt(Math.max(0, first * first - along * along));
    const pole = elbow.clone().applyQuaternion(turned); pole.addScaledVector(way, -pole.dot(way)).normalize();
    const bend = way.clone().multiplyScalar(along).addScaledVector(pole, off);
    this.turnTo(upper, b.clone().sub(a), bend);
    this.turnTo(lower, c.clone().sub(b), way.clone().multiplyScalar(long).sub(bend));
    // The hand: from its own directions in the model's stance to the wanted ones.
    const mine = this.frame(side, this.stance[`finger3-1_${side}`].clone().sub(c), this.stance[`finger2-1_${side}`].clone().sub(this.stance[`finger5-1_${side}`]));
    const point = fingers.clone().normalize(), up = palm.clone().addScaledVector(point, -palm.dot(point)).normalize();
    const wanted = new Matrix4().makeBasis(point, up, point.clone().cross(up));
    const world = turned.multiply(new Quaternion().setFromRotationMatrix(wanted).multiply(new Quaternion().setFromRotationMatrix(mine).invert()));
    // Half of the twist belongs to the forearm, or the wrist would look wrung.
    const arm = lower.getWorldQuaternion(new Quaternion()), local = arm.clone().invert().multiply(world), axis = c.clone().sub(b).normalize();
    const share = axis.dot(new Vector3(local.x, local.y, local.z)), twist = new Quaternion(axis.x * share, axis.y * share, axis.z * share, local.w).normalize();
    const fold = this.bones[`lowerarm02_${side}`]; fold.quaternion.identity().slerp(twist, 0.6);
    fold.updateWorldMatrix(false, false);
    wrist.quaternion.copy(fold.getWorldQuaternion(new Quaternion()).invert().multiply(world));
    wrist.updateWorldMatrix(false, true);
  }
  /** Directions of a hand: fingers, palm, and the rest of the frame. */
  private frame(side: Limb, fingers: Vector3, toThumb: Vector3) {
    const f = fingers.normalize(), palm = f.clone().cross(toThumb).multiplyScalar(side === "L" ? 1 : -1);
    palm.addScaledVector(f, -palm.dot(f)).normalize();
    return new Matrix4().makeBasis(f, palm, f.clone().cross(palm));
  }
  /** Bend one finger, 2 (index) to 5 (little), by the same amount at each joint. 1 is the thumb. */
  curl(side: Limb, finger: number, by: number, first = by) {
    const out = side === "L" ? 1 : -1;
    for (let j = 1; j <= 3; j++) {
      if (finger === 1) this.set(`finger1-${j}_${side}`, 0, -out * (j === 1 ? first : by) * 0.6, -out * (j === 1 ? first : by) * 0.3);
      else this.set(`finger${finger}-${j}_${side}`, 0, 0, -out * (j === 1 ? first : by));
    }
  }
  grip(side: Limb, by: number, thumb = by) { for (let f = 2; f <= 5; f++) this.curl(side, f, by); this.curl(side, 1, thumb); }

  dispose() { this.gone = true; this.textures.forEach((t) => t.dispose()); }
}
