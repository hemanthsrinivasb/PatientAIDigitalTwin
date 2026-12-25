import type { Site } from "@/components/figure";

/** A place on the 3D figure: a bone and a point in that bone's own space, so it moves with the body. */
export interface Spot { bone: string; at: [number, number, number] }
export type Side = "LEFT" | "RIGHT";
export type Severity = "MILD" | "MODERATE" | "SEVERE";
export interface Place { region: string; side: Side | null; severity: Severity; bone?: string | null; at?: [number, number, number] | null; name?: string }

// The same names as PLACES in backend/app/agents/symptoms.py. "site" is the nearest point of the line figure.
export const REGIONS: Record<string, { label: string; paired?: boolean; site: Site }> = {
  head: { label: "head", site: "head" }, face: { label: "face", site: "head" }, eye: { label: "eye", paired: true, site: "head" }, ear: { label: "ear", paired: true, site: "head" },
  nose: { label: "nose", site: "head" }, mouth: { label: "mouth", site: "head" }, throat: { label: "throat", site: "throat" }, neck: { label: "back of the neck", site: "throat" },
  chest: { label: "chest", site: "heart" }, upper_back: { label: "upper back", site: "lungs" }, abdomen: { label: "belly", site: "abdomen" }, lower_back: { label: "lower back", site: "kidney" }, pelvis: { label: "lower belly", site: "abdomen" },
  shoulder: { label: "shoulder", paired: true, site: "lungs" }, upper_arm: { label: "upper arm", paired: true, site: "skin" }, elbow: { label: "elbow", paired: true, site: "skin" }, forearm: { label: "forearm", paired: true, site: "skin" }, hand: { label: "hand", paired: true, site: "blood" },
  hip: { label: "hip", paired: true, site: "abdomen" }, thigh: { label: "thigh", paired: true, site: "joints" }, knee: { label: "knee", paired: true, site: "joints" }, lower_leg: { label: "lower leg", paired: true, site: "joints" }, foot: { label: "foot", paired: true, site: "joints" },
};
export const placeName = (p: Pick<Place, "region" | "side">) => `${p.side ? `${p.side.toLowerCase()} ` : ""}${REGIONS[p.region]?.label ?? p.region}`;
export const placeKey = (p: Pick<Place, "region" | "side">) => `${p.region}:${p.side ?? ""}`;
export const spotOf = (p: Place): Spot | undefined => (p.bone && p.at ? { bone: p.bone, at: p.at } : undefined);
