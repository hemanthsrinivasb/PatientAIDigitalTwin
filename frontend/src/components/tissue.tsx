"use client";
import { usePathname } from "next/navigation";
import { useEffect, useRef } from "react";

/* Stained tissue under a microscope, drawn by one shader behind the workspace.
   Brightfield (light theme): pink cytoplasm, violet nuclei on white light.
   Darkfield (dark theme): the same cells glowing on deep indigo.
   It is sharp under the pointer, slides with the page as it scrolls, and refocuses when the page changes. */

const FRAGMENT = /* glsl */ `
precision highp float;
uniform vec2 uRes; uniform vec2 uPointer; uniform float uTime, uFocus, uScroll, uStrength, uGlow;
uniform vec3 uBase, uCyto1, uCyto2, uMem, uNuc1, uNuc2;
varying vec2 vUv;

vec2 hash2(vec2 p) { p = vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3))); return fract(sin(p) * 43758.5453); }
float hash1(vec2 p) { return fract(sin(dot(p, vec2(41.3, 289.1))) * 45758.5453); }
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p), u = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash1(i), hash1(i + vec2(1, 0)), u.x), mix(hash1(i + vec2(0, 1)), hash1(i + vec2(1, 1)), u.x), u.y);
}

void main() {
  vec2 p = vUv * uRes;                        // CSS pixels, y up
  vec2 stage = p - vec2(0.0, uScroll * 0.35); // the slide moves with the page, a little slower
  vec2 g = stage / 58.0 + vec2(uTime * 0.006, uTime * 0.002);

  vec2 n = floor(g), f = fract(g), id = n, rel = vec2(0.0);
  float d1 = 8.0, d2 = 8.0;
  for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
    vec2 o = vec2(float(i), float(j)), h = hash2(n + o);
    vec2 r = o + 0.5 + 0.36 * sin(uTime * 0.05 + 6.2831 * h) - f;
    float d = dot(r, r);
    if (d < d1) { d2 = d1; d1 = d; id = n + o; rel = r; } else if (d < d2) { d2 = d; }
  }
  d1 = sqrt(d1); d2 = sqrt(d2);
  float edge = d2 - d1;

  // Depth of field: sharp inside the lens around the pointer, soft further out, all soft while refocusing.
  float lens = smoothstep(120.0, 520.0, length(p - uPointer));
  float blur = clamp(max(uFocus, 0.25 + 0.6 * lens), 0.0, 1.0);
  float w = mix(0.025, 0.26, blur);

  float kind = hash1(id + 3.1), empty = step(0.87, kind);      // some cells are fat: pale, no nucleus
  float shade = hash1(id + 7.7);
  vec3 cyto = mix(uCyto1, uCyto2, shade * (1.0 - empty * 0.8));
  float membrane = 1.0 - smoothstep(0.0, w + 0.03, edge);

  // The nucleus is a little off centre and oval, with grainy chromatin.
  vec2 q = rel + 0.06 * (hash2(id + 1.3) - 0.5);
  float squash = 0.75 + 0.5 * hash1(id + 5.0), turn = 6.2831 * hash1(id + 9.0);
  q = mat2(cos(turn), -sin(turn), sin(turn), cos(turn)) * q; q.y *= squash;
  float rn = 0.13 + 0.11 * hash1(id + 2.0), dn = length(q);
  float nucleus = (1.0 - smoothstep(rn - w * 0.6, rn + w * 0.6, dn)) * (1.0 - empty);
  float chromatin = noise(g * 11.0 + id * 3.0) * (1.0 - blur * 0.8);
  vec3 nuc = mix(uNuc1, uNuc2, chromatin);

  vec3 cell = mix(cyto, uMem, membrane * mix(0.8, 0.35, blur));
  cell = mix(cell, nuc, nucleus);
  cell += uGlow * (nucleus * 0.35 + membrane * 0.25) * (1.0 - blur * 0.6) * uNuc2; // darkfield glow
  cell = mix(cell, mix(uCyto1, uCyto2, 0.5), blur * 0.35);                         // out of focus loses contrast

  // Stronger at the edges of the screen, quieter where the content is.
  vec2 c = vUv - 0.5; c.x *= uRes.x / uRes.y;
  float strength = uStrength * (0.45 + 0.55 * smoothstep(0.2, 0.9, length(c)));
  vec3 colour = mix(uBase, cell, strength);
  colour += (hash1(p + fract(uTime)) - 0.5) / 255.0; // dither, so the soft parts do not band
  gl_FragColor = vec4(colour, 1.0);
}`;
const VERTEX = /* glsl */ "varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }";

const THEMES = {
  light: { base: "#f1f2fb", cyto1: "#f7dbe8", cyto2: "#eebcd3", mem: "#c98bb3", nuc1: "#8a7fd8", nuc2: "#4b45a8", strength: 0.24, glow: 0 },
  dark: { base: "#110f28", cyto1: "#141230", cyto2: "#1b1640", mem: "#7a6cff", nuc1: "#5a3c9e", nuc2: "#d65aa8", strength: 0.42, glow: 0.7 },
};

export function Tissue() {
  const holder = useRef<HTMLDivElement>(null), refocus = useRef<() => void>(() => {});
  const path = usePathname();

  useEffect(() => {
    let off = false, clean = () => {};
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    import("three").then((THREE) => {
      if (off || !holder.current) return;
      let renderer: InstanceType<typeof THREE.WebGLRenderer>;
      try { renderer = new THREE.WebGLRenderer({ antialias: false, alpha: false, powerPreference: "low-power" }); } catch { return; }
      const box = holder.current, scale = Math.min(devicePixelRatio, 2) * 0.6;
      renderer.setPixelRatio(scale);
      renderer.domElement.setAttribute("aria-hidden", "true");
      renderer.domElement.className = "size-full opacity-0 transition-opacity duration-700";
      box.append(renderer.domElement);
      const colour = (hex: string) => new THREE.Color(hex);
      const u = {
        uRes: { value: new THREE.Vector2(1, 1) }, uPointer: { value: new THREE.Vector2(innerWidth * 0.6, innerHeight * 0.5) },
        uTime: { value: 40 }, uFocus: { value: still ? 0 : 1 }, uScroll: { value: scrollY }, uStrength: { value: 0.3 }, uGlow: { value: 0 },
        uBase: { value: colour("#fff") }, uCyto1: { value: colour("#fff") }, uCyto2: { value: colour("#fff") }, uMem: { value: colour("#fff") }, uNuc1: { value: colour("#fff") }, uNuc2: { value: colour("#fff") },
      };
      const material = new THREE.ShaderMaterial({ uniforms: u, vertexShader: VERTEX, fragmentShader: FRAGMENT, depthTest: false });
      const scene = new THREE.Scene(), camera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), plane = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), material);
      scene.add(plane);

      const paint = () => {
        const t = THEMES[document.documentElement.dataset.theme === "dark" ? "dark" : "light"];
        u.uBase.value.set(t.base); u.uCyto1.value.set(t.cyto1); u.uCyto2.value.set(t.cyto2); u.uMem.value.set(t.mem); u.uNuc1.value.set(t.nuc1); u.uNuc2.value.set(t.nuc2);
        u.uStrength.value = t.strength; u.uGlow.value = t.glow;
      };
      const size = () => { renderer.setSize(innerWidth, innerHeight, false); u.uRes.value.set(innerWidth, innerHeight); };
      paint(); size();

      // Drawn only when something changed, at most 30 times a second, and never while the tab is hidden.
      const goal = { x: u.uPointer.value.x, y: u.uPointer.value.y, focus: 0 };
      let frame = 0, last = 0, input = performance.now();
      const draw = () => renderer.render(scene, camera);
      const tick = (now: number) => {
        frame = 0;
        if (document.hidden) return;
        if (now - last < 32) { frame = requestAnimationFrame(tick); return; }
        const step = Math.min((now - (last || now)) / 1000, 0.1); last = now;
        const ease = 1 - Math.exp(-6 * step);
        u.uTime.value += step;
        u.uPointer.value.x += (goal.x - u.uPointer.value.x) * ease; u.uPointer.value.y += (goal.y - u.uPointer.value.y) * ease;
        u.uFocus.value += (goal.focus - u.uFocus.value) * (1 - Math.exp(-3.2 * step));
        draw();
        // Rest once the lens and the focus have arrived and nobody has moved for a moment.
        const settled = Math.abs(goal.x - u.uPointer.value.x) + Math.abs(goal.y - u.uPointer.value.y) < 0.5 && Math.abs(goal.focus - u.uFocus.value) < 0.002;
        if (!settled || now - input < 1500) frame = requestAnimationFrame(tick);
      };
      const wake = () => { input = performance.now(); if (still) { draw(); return; } if (!frame) { last = 0; frame = requestAnimationFrame(tick); } };
      const move = (e: PointerEvent) => { if (e.pointerType === "mouse") { goal.x = e.clientX; goal.y = innerHeight - e.clientY; } wake(); };
      const scroll = () => { u.uScroll.value = scrollY; if (still) draw(); else wake(); };
      const resize = () => { size(); draw(); };
      const theme = new MutationObserver(() => { paint(); draw(); });
      theme.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
      addEventListener("pointermove", move, { passive: true }); addEventListener("scroll", scroll, { passive: true }); addEventListener("resize", resize);
      document.addEventListener("visibilitychange", wake);
      refocus.current = () => { if (still) return; u.uFocus.value = 1; goal.focus = 0; wake(); };
      if (still) draw(); else { refocus.current(); }
      requestAnimationFrame(() => renderer.domElement.classList.remove("opacity-0"));
      clean = () => {
        cancelAnimationFrame(frame); theme.disconnect();
        removeEventListener("pointermove", move); removeEventListener("scroll", scroll); removeEventListener("resize", resize); document.removeEventListener("visibilitychange", wake);
        plane.geometry.dispose(); material.dispose(); renderer.dispose(); renderer.forceContextLoss(); renderer.domElement.remove();
      };
    }).catch(() => {});
    return () => { off = true; clean(); };
  }, []);

  useEffect(() => { refocus.current(); }, [path]);
  return <div ref={holder} aria-hidden className="pointer-events-none fixed inset-0 -z-10" />;
}
