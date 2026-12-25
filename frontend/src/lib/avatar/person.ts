/** Which figure stands for a patient. Ages and genders without a match fall back to a neutral adult. */
export const TONES = ["light", "medium", "deep"] as const;
export type Tone = (typeof TONES)[number];

export function stageOf(age: number | null | undefined) {
  if (age === null || age === undefined) return "adult";
  return age < 5 ? "toddler" : age < 12 ? "child" : age < 18 ? "teen" : age < 40 ? "adult" : age < 60 ? "middle" : "senior";
}
export function personKey(age?: number | null, gender?: string | null) {
  return `${stageOf(age)}-${gender === "FEMALE" ? "female" : gender === "MALE" ? "male" : "neutral"}`;
}
export function ageFrom(born: string | null | undefined) {
  if (!born) return null;
  const [y, m, d] = born.split("-").map(Number), now = new Date();
  return now.getFullYear() - y - (now.getMonth() + 1 < m || (now.getMonth() + 1 === m && now.getDate() < d) ? 1 : 0);
}
