import { ACESFilmicToneMapping, AdditiveBlending, BufferGeometry, CanvasTexture, DirectionalLight, Float32BufferAttribute, Group, HemisphereLight, MathUtils, Mesh, MeshBasicMaterial, type MeshStandardMaterial, PerspectiveCamera, PlaneGeometry, PMREMGenerator, Points, PointsMaterial, Scene as World, SRGBColorSpace, Vector3, WebGLRenderer } from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import type { Tone } from "../person";
import { Rig } from "../rig";
import type { Act, Character, Scene } from "./parts";

const { damp, clamp } = MathUtils;

/** A small theatre: people, a set and a camera. Each role brings its own scene. */
export class SceneStage {
  private renderer: WebGLRenderer; private world = new World(); private camera = new PerspectiveCamera(24, 1, 0.1, 40);
  private set = new Group(); private rigs: Rig[] = []; private act: Act | null = null; private dust: Points;
  private frame = 0; private last = 0; private time = 0; private running = false; private gone = false;
  private look = { x: 0, y: 0, tx: 0, ty: 0 }; private pokedAt = -100; private zoom = { now: 0, goal: 0 }; private size = { w: 1, h: 1 };
  count = 0;

  constructor(private canvas: HTMLCanvasElement, private still: boolean) {
    this.renderer = new WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "high-performance" });
    this.renderer.outputColorSpace = SRGBColorSpace; this.renderer.toneMapping = ACESFilmicToneMapping; this.renderer.toneMappingExposure = 1.02;
    const maker = new PMREMGenerator(this.renderer), room = new RoomEnvironment();
    this.world.environment = maker.fromScene(room, 0.05).texture; this.world.environmentIntensity = 0.5;
    maker.dispose(); room.dispose();
    // White cloth must stay white, so the light from the front has no colour. Only the edges are pink and violet.
    const key = new DirectionalLight("#ffffff", 2); key.position.set(1.4, 2.6, 3.4);
    const fill = new DirectionalLight("#eef0ff", 0.7); fill.position.set(-3, 1.6, 2);
    const rim = new DirectionalLight("#ff7fae", 1.8); rim.position.set(-2, 2.2, -3);
    const rim2 = new DirectionalLight("#8f86ff", 1.8); rim2.position.set(2.4, 1.8, -2.6);
    this.world.add(key, fill, rim, rim2, new HemisphereLight("#ffffff", "#6b5aa8", 0.4), this.set);

    const spots: number[] = [];
    for (let i = 0; i < 90; i++) spots.push((Math.random() - 0.5) * 5, Math.random() * 2.6, -0.4 - Math.random() * 2.4);
    this.dust = new Points(new BufferGeometry().setAttribute("position", new Float32BufferAttribute(spots, 3)), new PointsMaterial({ color: "#a79fff", size: 0.014, transparent: true, opacity: 0.65, blending: AdditiveBlending, depthWrite: false }));
    this.world.add(this.dust);
  }

  async load(scene: Scene, character: Character, tone: Tone) {
    this.rigs = character.players.map(() => new Rig());
    const ready = await Promise.all(character.players.map((p, i) => this.rigs[i].load(p.key, tone, { dress: p.dress })));
    if (this.gone || ready.includes(false)) return;
    for (const rig of this.rigs) { this.set.add(rig.group); this.shadow(rig.group); }
    this.act = scene(this.rigs, this.set);
    this.set.rotation.y = this.act.view.yaw;
    this.time = this.still ? this.act.still : 0;
    this.resize();
    // Prepare everything on the graphics card first, so the person never appears half way through a stutter.
    this.act.update(this.time, 0, { x: 0, y: 0, poked: 100, count: this.count });
    await this.renderer.compileAsync(this.world, this.camera);
    this.once();
  }
  private shadow(under: Group) {
    const canvas = document.createElement("canvas"); canvas.width = canvas.height = 128;
    const g = canvas.getContext("2d")!, fade = g.createRadialGradient(64, 64, 4, 64, 64, 63);
    fade.addColorStop(0, "rgba(6,4,24,.75)"); fade.addColorStop(1, "rgba(6,4,24,0)"); g.fillStyle = fade; g.fillRect(0, 0, 128, 128);
    const mesh = new Mesh(new PlaneGeometry(1.1, 1.1), new MeshBasicMaterial({ map: new CanvasTexture(canvas), transparent: true, depthWrite: false }));
    mesh.rotation.x = -Math.PI / 2; mesh.position.set(under.position.x, 0.002, under.position.z); this.set.add(mesh);
  }
  async setTone(tone: Tone) { await this.rigs[0]?.setTone(tone); this.once(); }
  setCount(n: number) { this.count = n; this.once(); }

  resize() {
    const area = this.canvas.parentElement!.getBoundingClientRect();
    if (!area.width || !area.height) return;
    this.size = { w: area.width, h: area.height };
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2)); this.renderer.setSize(area.width, area.height, false);
    this.camera.aspect = area.width / area.height; this.camera.updateProjectionMatrix(); this.once();
  }
  pointer(x: number, y: number) { this.look.tx = clamp(x, -1, 1); this.look.ty = clamp(y, -1, 1); }
  /** 0 shows the whole set, 1 is close to the person. */
  setZoom(k: number) { this.zoom.goal = clamp(k, 0, 1); }
  poke() { this.pokedAt = this.time; }

  start() { if (this.running || this.still || this.gone) return; this.running = true; this.last = performance.now(); this.frame = requestAnimationFrame(this.tick); }
  stop() { this.running = false; cancelAnimationFrame(this.frame); }
  once() { if (this.still && this.act && !this.gone) this.draw(0); }
  private tick = (now: number) => {
    if (!this.running) return;
    // The first frame can be stamped a moment before start() was called.
    const step = Math.min(Math.max(now - this.last, 0) / 1000, 0.05);
    this.last = now; this.time += step; this.draw(step); this.frame = requestAnimationFrame(this.tick);
  };
  private draw(step: number) {
    const { act, look, zoom, camera } = this;
    if (!act || this.gone) return;
    look.x = damp(look.x, look.tx, 4, step); look.y = damp(look.y, look.ty, 4, step); zoom.now = damp(zoom.now, zoom.goal, 3, step);
    this.set.rotation.y = act.view.yaw + look.x * 0.09; this.set.updateMatrixWorld(true);
    act.update(this.time, step, { x: look.x, y: look.y, poked: this.time - this.pokedAt, count: this.count });
    this.dust.rotation.y = this.time * 0.012; this.dust.position.y = Math.sin(this.time * 0.2) * 0.05;
    const slope = Math.tan((camera.fov * Math.PI) / 360), far = Math.max(act.view.tall / 2 / slope, act.view.wide / 2 / slope / camera.aspect) * (1 - zoom.now * 0.3);
    const at = new Vector3().copy(act.view.at); at.y += zoom.now * act.view.tall * 0.12;
    camera.position.set(at.x + look.x * 0.22, at.y + 0.12 - look.y * 0.1, at.z + far); camera.lookAt(at);
    this.renderer.render(this.world, camera);
  }
  dispose() {
    this.gone = true; this.stop(); this.rigs.forEach((r) => r.dispose());
    this.world.traverse((node) => { if (node instanceof Mesh || node instanceof Points) { node.geometry.dispose(); for (const m of [node.material].flat() as MeshStandardMaterial[]) { m.map?.dispose(); m.dispose(); } } });
    this.world.environment?.dispose(); this.renderer.dispose(); this.renderer.forceContextLoss();
  }
}
