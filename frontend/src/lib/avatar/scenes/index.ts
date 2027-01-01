import type { Character, Role, Scene } from "./parts";

const hair = { dark: "#2b1d18", brown: "#4a3126" };
/** Who can play each role. The jacket comes with two of the models, which get younger skin and hair here. */
export const CAST: Record<Role, Character[]> = {
  doctor: [
    { id: "woman", label: "Woman", players: [{ key: "senior-neutral", dress: { outfit: "staff-coat", skin: "skin-middleage-female", hairColour: hair.dark } }] },
    { id: "man", label: "Man", players: [{ key: "senior-male", dress: { outfit: "staff-coat", skin: "skin-middleage-male", hairColour: hair.dark } }] }],
  admin: [
    { id: "woman", label: "Woman", players: [{ key: "senior-female", dress: { outfit: "staff-office", skin: "skin-middleage-female", hairColour: hair.brown } }] },
    { id: "man", label: "Man", players: [{ key: "middle-male", dress: { outfit: "staff-office" } }] },
    { id: "neutral", label: "Neutral", players: [{ key: "middle-neutral", dress: { outfit: "staff-office" } }] }],
  pharmacist: [
    { id: "man", label: "Man", players: [{ key: "senior-male", dress: { outfit: "staff-pharmacy", skin: "skin-middleage-male", hairColour: hair.brown } }] },
    { id: "woman", label: "Woman", players: [{ key: "senior-neutral", dress: { outfit: "staff-pharmacy", skin: "skin-middleage-female", hairColour: hair.brown } }] }],
  nurse: [
    { id: "woman", label: "Woman", players: [{ key: "adult-female", dress: { outfit: "staff-scrubs-f" } }] },
    { id: "man", label: "Man", players: [{ key: "adult-male", dress: { outfit: "staff-scrubs-m" } }] },
    { id: "neutral", label: "Neutral", players: [{ key: "adult-neutral", dress: { outfit: "staff-scrubs-m" } }] }],
  caregiver: [
    { id: "woman", label: "Woman", players: [{ key: "adult-female" }, { key: "senior-male" }] },
    { id: "man", label: "Man", players: [{ key: "adult-male" }, { key: "senior-female" }] },
    { id: "neutral", label: "Neutral", players: [{ key: "adult-neutral" }, { key: "senior-female" }] }],
};
/** Only the scene on this page is downloaded. */
export const SCENES: Record<Role, () => Promise<Scene>> = {
  doctor: () => import("./doctor").then((m) => m.doctor),
  admin: () => import("./admin").then((m) => m.admin),
  pharmacist: () => import("./pharmacist").then((m) => m.pharmacist),
  nurse: () => import("./nurse").then((m) => m.nurse),
  caregiver: () => import("./caregiver").then((m) => m.caregiver),
};
