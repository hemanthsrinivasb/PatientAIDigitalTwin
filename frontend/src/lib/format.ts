/** "2026-03-12" is a calendar day, not midnight UTC, so it is read as local time. */
function parse(value: string) {
  return new Date(/^\d{4}-\d{2}-\d{2}$/.test(value) ? `${value}T00:00:00` : value);
}
export function day(value?: string | null, fallback = "No date") {
  return value ? parse(value).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : fallback;
}
export function moment(value?: string | null, fallback = "Never") {
  return value ? parse(value).toLocaleString(undefined, { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" }) : fallback;
}
const WORDS: Record<string, string> = { AI: "AI", ENT: "ENT", MFA: "MFA", COPILOT: "Copilot question", PROCESS_DOCUMENT: "Read a document", CARE_COORDINATOR: "Care coordinator" };
/** "LAB_REPORT" to "Lab report" */
export function words(value?: string | null) {
  if (!value) return "";
  if (WORDS[value]) return WORDS[value];
  const text = value.replaceAll("_", " ").toLowerCase().replace(/\b(ent|ai|mfa)\b/g, (w) => w.toUpperCase());
  return text[0].toUpperCase() + text.slice(1);
}
export function size(bytes: number) {
  return bytes > 1048576 ? `${(bytes / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}
export function isoDay(offset = 0) {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
export const plural = (n: number, one: string, many = one + "s") => `${n} ${n === 1 ? one : many}`;
