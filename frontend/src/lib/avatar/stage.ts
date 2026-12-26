import {
  ACESFilmicToneMapping, AdditiveBlending, Bone, CanvasTexture, Color, DirectionalLight, DoubleSide, Group, HemisphereLight, MathUtils, Mesh,
  MeshBasicMaterial, MeshStandardMaterial, NoColorSpace, PerspectiveCamera, Plane, PlaneGeometry, PMREMGenerator, Quaternion, Raycaster, RingGeometry, Scene, SkinnedMesh,
  SRGBColorSpace, Texture, TextureLoader, Vector2, Vector3, WebGLRenderer,
} from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import type { Side, Spot } from "./body";
import type { Tone } from "./person";
import { type ScanKind, scanUniforms, survey } from "./scan";

interface Entry { height: number; outfit: string; normal: string; shoes: string; hair: string; hairColour: string; brows: string; skin: string; sites: Record<string, { bone: string; at: [number, number, number] }> }
export interface Pinned { x: number; y: number; behind: boolean }
/** A named finding, or any point on the body. */
export type Target = string | Spot;
export interface Hit extends Spot { region: string; side: Side | null }

const ROOT = "/avatars";
let manifest: Promise<Record<string, Entry>> | null = null;
const readManifest = () => (manifest ??= fetch(`${ROOT}/manifest.json`).then((r) => { if (!r.ok) throw new Error("No avatars"); return r.json(); }).catch((e) => { manifest = null; throw e; }));

const { damp, lerp, clamp, smoothstep } = MathUtils;
const X = new Vector3(1, 0, 0), Y = new Vector3(0, 1, 0), Z = new Vector3(0, 0, 1);
const q = new Quaternion();

/** One animated person on a small stage. Moves with bones, so nothing is pre-recorded. */
export class AvatarStage {
  private renderer: WebGLRenderer;
  private scene = new Scene();
  private camera = new PerspectiveCamera(26, 1, 0.1, 30);
  private turntable = new Group();
  private floor: Mesh; private ring: Mesh; private rim: DirectionalLight;
  private bones: Record<string, Bone> = {};
  private faces: SkinnedMesh[] = [];
  private skin: MeshStandardMaterial | null = null;
  private entry: Entry | null = null;
  private clip = new Plane(new Vector3(0, -1, 0), 100);
  private rest = { L: 0, R: 0 }; private fore = { L: 0, R: 0 }; private leg = { L: 0, R: 0 };
  private textures: Texture[] = [];
  private frame = 0; private last = 0; private time = 0; private gone = false; private running = false;
  private look = { x: 0, y: 0, tx: 0, ty: 0 };
  private yaw = { now: -0.35, goal: 0, speed: 0, held: false };
  private view = { focus: new Vector3(0, 0.9, 0), distance: 5, goal: new Vector3(0, 0.9, 0), far: 5 };
  private site: Spot | null = null;
  private skins: SkinnedMesh[] = []; private hair: MeshStandardMaterial | null = null;
  private wave = { at: -10 }; private smile = 0; private blinkAt = 1.5; private reveal = 0;
  private size = { w: 1, h: 1 };
  // The survey look. 1 and above: all natural. 0 and below: all contour lines. Between: the scan line, as a share of the height.
  private scan = scanUniforms(); private level = { now: 1.15, goal: 1.15 }; private halo: Mesh;
  onFrame: (place: (target: Target) => Pinned | null) => void = () => {};

  constructor(private canvas: HTMLCanvasElement, private still: boolean) {
    this.renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "high-performance" });
    this.renderer.outputColorSpace = SRGBColorSpace;
    this.renderer.toneMapping = ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 0.92;
    this.renderer.localClippingEnabled = true;
    const maker = new PMREMGenerator(this.renderer), room = new RoomEnvironment();
    this.scene.environment = maker.fromScene(room, 0.05).texture;
    this.scene.environmentIntensity = 0.42;
    maker.dispose(); room.dispose();
    const key = new DirectionalLight("#fff3ea", 1.7); key.position.set(1.6, 2.6, 3);
    const fill = new DirectionalLight("#b9b4ff", 0.7); fill.position.set(-3, 1.4, 1.6);
    this.rim = new DirectionalLight("#ff7fae", 2.4); this.rim.position.set(-1.6, 2.2, -3);
    const rim2 = new DirectionalLight("#8f86ff", 2.2); rim2.position.set(2.2, 1.6, -2.6);
    this.scene.add(key, fill, this.rim, rim2, new HemisphereLight("#ffffff", "#6b5aa8", 0.35), this.turntable);

    const glow = document.createElement("canvas"); glow.width = glow.height = 256;
    const g = glow.getContext("2d")!, fade = g.createRadialGradient(128, 128, 8, 128, 128, 126);
    fade.addColorStop(0, "rgba(20,14,60,.62)"); fade.addColorStop(0.35, "rgba(40,30,100,.28)"); fade.addColorStop(1, "rgba(75,69,168,0)");
    g.fillStyle = fade; g.fillRect(0, 0, 256, 256);
    this.floor = new Mesh(new PlaneGeometry(1.5, 1.5), new MeshBasicMaterial({ map: new CanvasTexture(glow), transparent: true, depthWrite: false }));
    this.floor.rotation.x = -Math.PI / 2; this.floor.position.y = 0.001;
    this.ring = new Mesh(new RingGeometry(0.4, 0.412, 96), new MeshBasicMaterial({ color: "#ff7fae", transparent: true, opacity: 0, side: DoubleSide, blending: AdditiveBlending, depthWrite: false }));
    this.ring.rotation.x = -Math.PI / 2;
    this.halo = new Mesh(new RingGeometry(0.44, 0.446, 128), new MeshBasicMaterial({ color: "#8ff3dc", transparent: true, opacity: 0, side: DoubleSide, blending: AdditiveBlending, depthWrite: false }));
    this.halo.rotation.x = -Math.PI / 2;
    this.scene.add(this.floor, this.ring, this.halo);
  }

  private async texture(name: string, colour = true) {
    const map = await new TextureLoader().loadAsync(`${ROOT}/textures/${name}.webp`);
    map.flipY = false; map.colorSpace = colour ? SRGBColorSpace : NoColorSpace; map.anisotropy = 8;
    if (this.gone) map.dispose(); else this.textures.push(map);
    return map;
  }

  async load(key: string, tone: Tone) {
    const entry = (await readManifest())[key];
    if (!entry) throw new Error(`No avatar ${key}`);
    const [model, skin, outfit, normal, shoes, hair, brows, lashes, eyes] = await Promise.all([
      new GLTFLoader().loadAsync(`${ROOT}/${key}.glb`), this.texture(`${entry.skin}-${tone}`), this.texture(entry.outfit), this.texture(entry.normal, false),
      this.texture(entry.shoes), this.texture(entry.hair), this.texture(entry.brows), this.texture("lashes"), this.texture("eyes")]);
    if (this.gone) return;
    const planes = [this.clip], strands = new Color(entry.hairColour);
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
    const looks: Record<string, ScanKind> = { hair: "strands", brows: "none", lashes: "none" };
    for (const [name, material] of Object.entries(paint)) survey(material, looks[name] ?? "body", this.scan);
    this.scan.uTall.value = entry.height;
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
    this.turntable.add(model.scene);
    this.entry = entry;
    // The models stand with their arms out; measure how far each arm must drop to hang naturally.
    this.scene.updateMatrixWorld(true);
    const slant = (from: string, to: string) => { const d = this.spot(to).sub(this.spot(from)); return Math.atan2(d.x, -d.y); };
    for (const side of ["L", "R"] as const) {
      const out = side === "L" ? 1 : -1;
      this.rest[side] = out * 0.13 - slant(`upperarm01_${side}`, `lowerarm01_${side}`);
      this.fore[side] = out * 0.05 - slant(`lowerarm01_${side}`, `wrist_${side}`) - this.rest[side];
      this.leg[side] = out * 0.05 - slant(`upperleg01_${side}`, `foot_${side}`);
      this.set(`upperleg01_${side}`, 0, 0, this.leg[side]); this.set(`foot_${side}`, 0, 0, -this.leg[side]);
    }
    // Straighter legs reach lower, so lift the person back onto the floor.
    const before = this.spot("foot_L").y;
    this.scene.updateMatrixWorld(true);
    model.scene.position.y = before - this.spot("foot_L").y;
    this.floor.scale.setScalar(0.55 + entry.height * 0.3);
    this.reveal = this.still ? 1 : 0;
    this.blinkAt = 2.2;
    this.wave.at = this.still ? -10 : 1.5;
    this.frameBody(true);
    this.resize();
  }

  private spot(bone: string) { return this.bones[bone].getWorldPosition(new Vector3()); }

  async setTone(tone: Tone) {
    if (!this.entry || !this.skin) return;
    const map = await this.texture(`${this.entry.skin}-${tone}`);
    if (this.gone) return;
    this.skin.map = map; this.skin.needsUpdate = true; this.once();
  }

  resize() {
    const box = this.canvas.parentElement!.getBoundingClientRect();
    if (!box.width || !box.height) return;
    this.size = { w: box.width, h: box.height };
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.renderer.setSize(box.width, box.height, false);
    this.camera.aspect = box.width / box.height; this.camera.updateProjectionMatrix();
    if (this.site) this.focus(this.site); else this.frameBody(this.still);
    this.once();
  }
  private frameBody(now = false) {
    if (!this.entry) return;
    const tall = this.entry.height * 0.86 + 0.42, slope = Math.tan((this.camera.fov * Math.PI) / 360);
    this.view.far = Math.max(tall / 2 / slope, (this.entry.height * 0.62) / 2 / slope / this.camera.aspect);
    this.view.goal.set(0, this.entry.height * 0.5, 0);
    if (now) { this.view.distance = this.view.far; this.view.focus.copy(this.view.goal); }
  }
  /** Move the camera to one finding, or back to the whole body. */
  focus(target: Target | null) {
    this.site = this.find(target);
    if (this.site) {
      const at = this.site;
      this.view.far = (this.entry!.height * 0.52) / 2 / Math.tan((this.camera.fov * Math.PI) / 360) / Math.min(1, this.camera.aspect);
      // A point on the back or side turns the body until it faces the viewer.
      const local = this.turntable.worldToLocal(this.point(at, new Vector3()));
      this.yaw.goal = typeof target === "string" ? clamp(-Math.atan2(at.at[0], 0.4) * 0.6, -0.5, 0.5) : -Math.atan2(local.x, local.z - this.depth()) * (local.z < this.depth() ? 1 : 0.6);
    } else { this.frameBody(); this.yaw.goal = 0; }
    this.once();
  }
  private find(target: Target | null): Spot | null {
    if (!target || !this.entry) return null;
    if (typeof target === "string") return this.entry.sites[target] ?? null;
    return this.bones[target.bone] ? target : null;
  }
  /** Bone position in the body's own space: x to the person's left, z to the front. */
  private joint(bone: string) { return this.turntable.worldToLocal(this.spot(bone)); }
  private depth() { return this.joint("spine03").z; }
  private hit(ray: Raycaster, hair = true) {
    const meshes = hair ? this.skins : this.skins.filter((m) => m.material !== this.hair);
    for (const mesh of meshes) mesh.computeBoundingSphere();
    return ray.intersectObjects(meshes, false)[0];
  }
  private hitSpot(found: { object: unknown; face?: { a: number } | null; point: Vector3 }): Spot {
    // The bone that moves this bit of skin the most.
    const mesh = found.object as SkinnedMesh, index = mesh.geometry.getAttribute("skinIndex"), weight = mesh.geometry.getAttribute("skinWeight"), v = found.face!.a;
    let best = 0;
    for (let i = 1; i < 4; i++) if (weight.getComponent(v, i) > weight.getComponent(v, best)) best = i;
    const bone = mesh.skeleton.bones[index.getComponent(v, best)], at = bone.worldToLocal(found.point.clone());
    return { bone: bone.name, at: [at.x, at.y, at.z].map((n) => +n.toFixed(4)) as Spot["at"] };
  }
  /** What was touched at this point of the canvas, in plain body parts. */
  pick(x: number, y: number): Hit | null {
    if (!this.entry) return null;
    const ray = new Raycaster();
    ray.setFromCamera(new Vector2((x / this.size.w) * 2 - 1, 1 - (y / this.size.h) * 2), this.camera);
    const found = this.hit(ray);
    if (!found?.face) return null;
    const spot = this.hitSpot(found);
    return { ...spot, ...this.region(spot.bone, this.turntable.worldToLocal(found.point.clone())) };
  }
  private region(bone: string, p: Vector3): { region: string; side: Side | null } {
    const unit = this.entry!.height / 1.7, side: Side = p.x > 0 ? "LEFT" : "RIGHT", s = p.x > 0 ? "L" : "R";
    const neck = this.joint("neck01").y;
    // How far along a limb the point is, from its upper joint and from its lower one.
    const along = (upper: string, lower: string) => { const a = this.joint(`${upper}_${s}`), way = this.joint(`${lower}_${s}`).sub(a), long = way.length(), at = p.clone().sub(a).dot(way) / long; return [at / unit, (long - at) / unit]; };
    // Long hair hangs from the head but covers the back; below the neck, height decides.
    if (/^(head|eye_|neck03)/.test(bone) && p.y > neck) {
      const l = this.joint("eye_L"), r = this.joint("eye_R"), gap = l.distanceTo(r), up = (p.y - (l.y + r.y) / 2) / gap, out = Math.abs(p.x) / gap, front = p.z > l.z - gap * 0.35;
      const nape = this.joint("neck02");
      if (p.y < nape.y) return { region: p.z > nape.z ? "throat" : "neck", side: null };
      if (front && Math.abs(out - 0.5) < 0.42 && Math.abs(up) < 0.36) return { region: "eye", side };
      if (front && out < 0.42 && up <= 0.1 && up > -0.85) return { region: "nose", side: null };
      if (front && out < 0.62 && up <= -0.85 && up > -1.45) return { region: "mouth", side: null };
      if (!front && out > 0.95 && up < 0.45 && up > -1.15 && p.z > l.z - gap * 2.2) return { region: "ear", side };
      return { region: front && up < 0.4 ? "face" : up < -1.6 && !front ? "neck" : "head", side: null };
    }
    if (/^neck/.test(bone)) return { region: p.z > this.joint("neck02").z ? "throat" : "neck", side: null };
    if (/^(wrist|finger)/.test(bone)) return { region: "hand", side };
    if (/^lowerarm/.test(bone)) { const [from, to] = along("lowerarm01", "wrist"); return { region: from < 0.09 ? "elbow" : to < 0.02 ? "hand" : "forearm", side }; }
    if (/^upperarm/.test(bone)) { const [from, to] = along("upperarm01", "lowerarm01"); return { region: to < 0.055 ? "elbow" : from < 0.075 ? "shoulder" : "upper_arm", side }; }
    if (/^foot/.test(bone)) return { region: "foot", side };
    if (/^lowerleg/.test(bone)) { const [from, to] = along("lowerleg01", "foot"); return { region: from < 0.08 ? "knee" : to < 0.04 ? "foot" : "lower_leg", side }; }
    if (/^upperleg/.test(bone) && p.y < this.joint("upperleg01_L").y + 0.02 * unit) { const [from, to] = along("upperleg01", "lowerleg01"); return { region: to < 0.07 ? "knee" : from < 0.1 ? "hip" : "thigh", side }; }
    // The trunk: by height, and whether it is the front or the back.
    const back = p.z < this.depth(), hips = this.joint("upperleg01_L").y, h = (p.y - hips) / (neck - hips);
    if (h > 0.98 && Math.abs(p.x) < 0.09 * unit) return { region: back ? "neck" : "throat", side: null };
    if (/^(shoulder|clavicle)/.test(bone) && Math.abs(p.x) > Math.abs(this.joint("upperarm01_L").x) * 0.72) return { region: "shoulder", side };
    if (back) return { region: h > 0.5 ? "upper_back" : h > 0.08 ? "lower_back" : "hip", side: h > 0.08 ? null : side };
    if (h < 0.16 && Math.abs(p.x) > Math.abs(this.joint("upperleg01_L").x) * 1.15) return { region: "hip", side };
    return { region: h > 0.55 ? "chest" : h > 0.17 ? "abdomen" : "pelvis", side: null };
  }
  /** A point on the skin for a part chosen by name, for people who do not use the 3D figure. */
  anchor(region: string, side: Side | null): Spot | null {
    if (!this.entry) return null;
    const s = side === "RIGHT" ? "R" : "L", out = s === "L" ? 1 : -1, unit = this.entry.height / 1.7, J = (b: string) => this.joint(b), eyes = J("eye_L"), gap = eyes.distanceTo(J("eye_R"));
    const trunk = (h: number) => new Vector3(0, lerp(J("upperleg01_L").y, J("neck01").y, h), 0), mid = (a: string, b: string) => J(a).lerp(J(b), 0.5);
    const middle = eyes.clone().setX(0), at: Record<string, [Vector3, ("front" | "back" | "side")?]> = {
      head: [middle.clone().setY(eyes.y + gap * 1.1)], face: [new Vector3(gap * 0.75, eyes.y - gap * 0.75, 0)], eye: [J(`eye_${s}`)], ear: [new Vector3(0, eyes.y - gap * 0.3, eyes.z - gap * 1.45), "side"], nose: [middle.clone().setY(eyes.y - gap * 0.55)], mouth: [middle.clone().setY(eyes.y - gap * 1.12)],
      throat: [mid("neck01", "neck02")], neck: [J("neck02"), "back"], chest: [trunk(0.74)], upper_back: [trunk(0.74), "back"], abdomen: [trunk(0.35)], lower_back: [trunk(0.28), "back"], pelvis: [trunk(0.08)],
      shoulder: [J(`upperarm01_${s}`)], upper_arm: [mid(`upperarm01_${s}`, `lowerarm01_${s}`)], elbow: [J(`lowerarm01_${s}`)], forearm: [mid(`lowerarm01_${s}`, `wrist_${s}`)], hand: [mid(`wrist_${s}`, `finger3-1_${s}`)],
      hip: [J(`upperleg01_${s}`).add(new Vector3(out * 0.05 * unit, 0, 0))], thigh: [mid(`upperleg01_${s}`, `lowerleg01_${s}`)], knee: [J(`lowerleg01_${s}`)], lower_leg: [mid(`lowerleg01_${s}`, `foot_${s}`)], foot: [J(`foot_${s}`)],
    };
    if (!at[region]) return null;
    const [aim, from = "front"] = at[region], way = from === "side" ? new Vector3(-out, 0, 0) : new Vector3(0, 0, from === "back" ? 1 : -1);
    const start = this.turntable.localToWorld(aim.clone().addScaledVector(way, -2)), end = this.turntable.localToWorld(aim.clone());
    const found = this.hit(new Raycaster(start, end.sub(start).normalize()), false);
    return found?.face ? this.hitSpot(found) : null;
  }
  greet() { if (this.time - this.wave.at > 2.4) this.wave.at = this.time; }
  pointer(x: number, y: number) { this.look.tx = clamp(x, -1, 1); this.look.ty = clamp(y, -1, 1); }
  /** Where the scan line stands: 0 surveys the whole body, 1 shows it as it is. */
  setScan(level: number, now = false) {
    this.level.goal = clamp(level, -0.05, 1) >= 1 ? 1.15 : level <= 0 ? -0.05 : level;
    if (now) this.level.now = this.level.goal;
    this.once();
  }
  setSmile(on: boolean) { this.smile = on ? 1 : 0; }
  hold(on: boolean) { this.yaw.held = on; }
  turn(by: number) { this.yaw.goal += by; if (!this.yaw.held) this.yaw.speed = 0; this.once(); }

  start() { if (this.running || this.still || this.gone) return; this.running = true; this.last = performance.now(); this.frame = requestAnimationFrame(this.tick); }
  stop() { this.running = false; cancelAnimationFrame(this.frame); }
  /** One picture, for people who asked for less motion. */
  once() {
    if (!this.still || !this.entry || this.gone) return;
    this.yaw.now = this.yaw.goal; this.view.distance = this.view.far; this.level.now = this.level.goal;
    this.draw(0); this.draw(0);
  }
  private tick = (now: number) => {
    if (!this.running) return;
    const step = Math.min((now - this.last) / 1000, 0.05);
    this.last = now; this.time += step;
    this.draw(step);
    this.frame = requestAnimationFrame(this.tick);
  };

  private set(name: string, x = 0, y = 0, z = 0) {
    const bone = this.bones[name];
    if (bone) bone.quaternion.setFromAxisAngle(Z, z).multiply(q.setFromAxisAngle(Y, y)).multiply(q.setFromAxisAngle(X, x));
  }
  private pose(step: number) {
    const t = this.time, breath = Math.sin(t * 1.5), sway = Math.sin(t * 0.55), drift = Math.sin(t * 0.37 + 1);
    const { look } = this;
    look.x = damp(look.x, look.tx, 5, step); look.y = damp(look.y, look.ty, 5, step);
    this.set("spine05", 0, sway * 0.015, sway * 0.012);
    this.set("spine03", -0.006 * breath, look.x * 0.05, -sway * 0.01);
    this.set("spine01", 0.012 * breath, look.x * 0.06, 0);
    this.set("neck02", look.y * 0.1 - 0.008 * breath, look.x * 0.16, drift * 0.012);
    this.set("head", look.y * 0.16, look.x * 0.26, drift * 0.02 - look.x * 0.03);
    for (const side of ["L", "R"]) this.set(`eye_${side}`, look.y * 0.14, look.x * 0.22);

    // 0 to 1 and back: how much of the right arm belongs to the greeting.
    const w = t - this.wave.at, up = smoothstep(w, 0, 0.55) * (1 - smoothstep(w, 1.75, 2.35));
    for (const side of ["L", "R"] as const) {
      const out = side === "L" ? 1 : -1, hang = this.rest[side] + out * (0.015 * breath + 0.01 * sway), raise = side === "R" ? up : 0;
      this.set(`clavicle_${side}`, 0, 0, out * 0.012 * breath + raise * -0.12);
      this.set(`shoulder01_${side}`, 0, 0, hang * 0.12 * (1 - raise));
      this.set(`upperarm01_${side}`, 0.03 + raise * -0.25, 0, lerp(hang * 0.88, this.rest.R - 1.0, raise));
      this.set(`lowerarm01_${side}`, -0.2 * (1 - raise), 0, lerp(this.fore[side], -1.72 + Math.sin(w * 11) * 0.26, raise));
      this.set(`lowerarm02_${side}`, 0, raise * -0.5, 0);
      this.set(`wrist_${side}`, 0, 0, raise * Math.sin(w * 11 - 0.6) * 0.18);
      // Relaxed fingers curl a little, more towards the small finger. They open for the greeting.
      for (let f = 2; f <= 5; f++) for (let j = 1; j <= 3; j++) this.set(`finger${f}_${j}_${side}`.replace(/_(\d)_/, "-$1_"), 0, 0, -out * (0.1 + f * 0.035) * (1 - raise));
    }

    let shut = 0;
    if (t > this.blinkAt) { shut = Math.sin(clamp((t - this.blinkAt) / 0.17, 0, 1) * Math.PI); if (t > this.blinkAt + 0.17) this.blinkAt = t + 1.8 + Math.random() * 3.6; }
    for (const face of this.faces) {
      face.morphTargetInfluences![0] = shut;
      face.morphTargetInfluences![1] = damp(face.morphTargetInfluences![1], Math.max(this.smile, up) * 0.9, 6, step);
    }
  }

  private draw(step: number) {
    if (!this.entry || this.gone) return;
    const { yaw, view, entry } = this;
    this.pose(step);
    yaw.now = damp(yaw.now, yaw.goal + (this.site || yaw.held ? 0 : Math.sin(this.time * 0.35) * 0.09), 5, step);
    this.turntable.rotation.y = yaw.now;
    this.turntable.updateMatrixWorld(true);
    if (this.site) this.point(this.site, view.goal);
    view.focus.lerp(view.goal, step ? 1 - Math.exp(-4.5 * step) : 1);
    view.distance = damp(view.distance, view.far, 4, step);
    this.camera.position.set(view.focus.x, view.focus.y + 0.06, view.focus.z + view.distance);
    this.camera.lookAt(view.focus);

    // The person appears from the feet up behind a ring of light.
    this.reveal = Math.min(1, this.reveal + step / 1.5);
    const level = smoothstep(this.reveal, 0, 1) * (entry.height + 0.05), shown = this.reveal < 1;
    this.clip.constant = shown ? level : 100;
    this.ring.position.y = shown ? level : 0.004;
    this.ring.scale.setScalar((shown ? 0.95 : 1 + ((this.time * 0.35) % 1) * 0.7) * (0.55 + entry.height * 0.25));
    (this.ring.material as MeshBasicMaterial).opacity = shown ? 0.95 : this.still ? 0.35 : (1 - ((this.time * 0.35) % 1)) * 0.5;

    // The scan line glides to its place. It glows while it is on the body.
    const { scan, level: line } = this;
    line.now = damp(line.now, line.goal, 3.2, step);
    const high = line.now * entry.height, on = smoothstep(line.now, 0, 0.04) * (1 - smoothstep(line.now, 1, 1.06));
    scan.uEdge.value = high; scan.uGlow.value = on; scan.uTurn.value.set(Math.sin(yaw.now), Math.cos(yaw.now));
    this.halo.position.y = high; this.halo.scale.setScalar(0.55 + entry.height * 0.25);
    (this.halo.material as MeshBasicMaterial).opacity = on * 0.8 * smoothstep(Math.abs(high - this.camera.position.y), 0.06, 0.25); // seen edge-on it would flicker

    this.renderer.render(this.scene, this.camera);
    this.onFrame(this.place);
  }
  private point(spot: Spot, out: Vector3) {
    return this.bones[spot.bone].localToWorld(out.fromArray(spot.at));
  }
  private place = (target: Target): Pinned | null => {
    const spot = this.find(target);
    if (!spot) return null;
    const at = this.point(spot, new Vector3()), behind = at.z < -0.015;
    if (this.reveal < 1 && at.y > this.clip.constant) return null;
    at.project(this.camera);
    return { x: ((at.x + 1) / 2) * this.size.w, y: ((1 - at.y) / 2) * this.size.h, behind };
  };
  dispose() {
    this.gone = true; this.stop();
    this.scene.traverse((node) => { if (node instanceof Mesh) { node.geometry.dispose(); for (const m of [node.material].flat()) m.dispose(); } });
    this.textures.forEach((t) => t.dispose()); this.scene.environment?.dispose();
    this.renderer.dispose(); this.renderer.forceContextLoss();
  }
}
