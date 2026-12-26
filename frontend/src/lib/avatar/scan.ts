import { Color, LinearSRGBColorSpace, type Material, Vector2 } from "three";

// These go to the screen as they are, so three must not convert them.
const flat = (hex: number) => new Color().setHex(hex, LinearSRGBColorSpace);

/** What the shader needs, shared by every material of one person. */
export function scanUniforms() {
  return {
    uEdge: { value: 100 },           // height of the scan line: natural below it, surveyed above it
    uGlow: { value: 0 },             // how brightly the scan line shows
    uTurn: { value: new Vector2(0, 1) }, // sine and cosine of the turntable, so the lines turn with the body
    uTall: { value: 1.7 },
    uTop: { value: flat(0xff6ea6) }, uLow: { value: flat(0x8f82ff) }, uFill: { value: flat(0x17113f) }, uLine: { value: flat(0x8ff3dc) },
  };
}
export type ScanUniforms = ReturnType<typeof scanUniforms>;
/** body: rings and meridians. strands: rings only, because hair has no smooth surface. none: hidden while surveyed. */
export type ScanKind = "body" | "strands" | "none";

const PARS = /* glsl */ `
varying vec3 vScanAt; varying vec3 vScanUp;
uniform float uEdge, uGlow, uTall; uniform vec2 uTurn; uniform vec3 uTop, uLow, uFill, uLine;
// A line of constant width on the screen wherever v passes a whole number.
float scanLine(float v, float wide) { float w = max(fwidth(v), 1e-5), d = abs(fract(v - 0.5) - 0.5) / w; return (1.0 - smoothstep(wide - 0.5, wide + 0.5, d)) * (1.0 - smoothstep(0.35, 0.7, w)); }
`;

/** Draws the body the way a map draws the earth: level rings, meridians, and a stronger line every fifth ring. */
export function survey(material: Material, kind: ScanKind, uniforms: ScanUniforms) {
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nvarying vec3 vScanAt; varying vec3 vScanUp;")
      .replace("#include <skinning_vertex>", "#include <skinning_vertex>\nvScanAt = (modelMatrix * vec4(transformed, 1.0)).xyz; vScanUp = mat3(modelMatrix) * objectNormal;");
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", `#include <common>\n${PARS}`)
      // Last, so the lines keep their own colour and are not tone mapped.
      .replace("#include <dithering_fragment>", `#include <dithering_fragment>
        float scanned = step(uEdge, vScanAt.y);
        if (scanned > 0.5) {
          ${kind === "none" ? "discard;" : `
          vec3 n = normalize(vScanUp), eye = normalize(cameraPosition - vScanAt); n *= sign(dot(n, eye) + 1e-4);
          float rim = pow(1.0 - clamp(dot(n, eye), 0.0, 1.0), 2.4), level = vScanAt.y / 0.024;
          float ink = scanLine(level, 0.55) * 0.5 + scanLine(level / 5.0, 0.9) * 0.55;
          ${kind === "body" ? `vec3 a = vec3(uTurn.y * n.x - uTurn.x * n.z, n.y, uTurn.x * n.x + uTurn.y * n.z);
          float side = atan(a.x, a.z) * 2.8648; // on flat cloth the direction barely changes and a line would wander, so it fades
          ink += scanLine(side, 0.55) * 0.5 * smoothstep(0.12, 0.5, length(a.xz)) * smoothstep(0.012, 0.04, fwidth(side));` : ""}
          vec3 tint = mix(uLow, uTop, smoothstep(0.1, 0.95, vScanAt.y / uTall));
          gl_FragColor = vec4(uFill + tint * (ink + rim * 0.75), 1.0);`}
        }
        float near = exp(-abs(vScanAt.y - uEdge) * 26.0) * uGlow, edge = (1.0 - smoothstep(0.0, 0.007, abs(vScanAt.y - uEdge))) * uGlow;
        gl_FragColor.rgb += uLine * (near * 0.28 + edge);`);
  };
  material.customProgramCacheKey = () => `survey-${kind}`;
}
