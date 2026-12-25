import { expect, type Page, test } from "@playwright/test";
import { PASSWORD, signIn, watch } from "./helpers";

const ready = (page: Page) => expect(page.locator("[data-person][data-state=ready]").first()).toBeVisible({ timeout: 30_000 });
async function guide(page: Page, text: string) {
  const open = page.getByRole("button", { name: "Open the guide" });
  await expect(open.or(page.getByLabel("Ask the guide"))).toBeVisible();
  if (await open.isVisible()) await open.click();
  await page.getByLabel("Ask the guide").fill(text);
  await page.getByLabel("Ask the guide").press("Enter");
}
/** Answers in place of OpenStreetMap, so the test needs no internet and does not load its servers. */
async function fakeMap(page: Page) {
  await page.route("https://tile.openstreetmap.org/**", (r) => r.fulfill({ status: 200, contentType: "image/png", body: Buffer.from("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==", "base64") }));
  await page.route("**/api/v1/nearby/locate", (r) => r.fulfill({ json: [{ name: "Sampleton, Testland", lat: 12.97, lon: 77.59 }] }));
  await page.route("**/api/v1/nearby/search", (r) => r.fulfill({ json: [
    { id: "node/1", name: "Sample Heart Centre", lat: 12.971, lon: 77.591, kind: "clinic", address: "Main Road", phone: "+91 80 0000 0000", website: null, opening_hours: null, matches: true, distance_km: 0.2 },
    { id: "node/2", name: "Sample Hospital", lat: 12.98, lon: 77.6, kind: "hospital", address: null, phone: null, website: null, opening_hours: null, matches: false, distance_km: 1.4 }] }));
}

test("where it hurts: tap the person, choose from the list, book with the reason filled in", async ({ page }) => {
  const problems = watch(page);
  await signIn(page, "patient");
  await page.goto("/app/symptoms");
  await ready(page);
  const box = (await page.locator("[data-person] canvas").boundingBox())!;
  await page.mouse.click(box.x + box.width / 2, box.y + box.height * 0.42);
  const marks = page.getByRole("list", { name: "Marked places" });
  await expect(marks.getByRole("listitem")).toHaveCount(1);
  await expect(marks).toContainText(/Belly|Chest|Lower belly/);
  await marks.getByRole("button", { name: /^Remove/ }).click();
  await expect(marks.getByRole("listitem")).toHaveCount(0);

  await page.getByLabel("Or choose a place from the list").selectOption("knee:RIGHT");
  await expect(page.getByRole("button", { name: "Right knee: Moderate" })).toBeVisible();
  await page.getByRole("button", { name: "Severe" }).click();
  await page.getByRole("button", { name: "Suggest a specialty" }).click();
  await expect(page.getByText("You marked: right knee", { exact: false })).toBeVisible();
  await page.getByRole("link", { name: "Book an appointment" }).first().click();
  await expect(page.getByLabel("What is it about?")).toHaveValue("Right knee (severe)");
  expect(page.url()).not.toContain("knee");
  expect(problems).toEqual([]);
});

test("the briefing shows what the patient marked and what changed", async ({ page }) => {
  await signIn(page, "doctor");
  await page.goto("/app/patients");
  await page.getByRole("link", { name: /Kavya Rao/ }).click();
  await page.getByRole("button", { name: "Briefing" }).click();
  await expect(page.getByRole("heading", { name: "What changed" })).toBeVisible();
  await expect(page.getByText("Left knee, moderate").first()).toBeVisible();
  await expect(page.getByText("It clicks when I climb stairs").first()).toBeVisible();
  await ready(page);
  await expect(page.getByRole("button", { name: "Left knee: Moderate" })).toBeVisible();
});

test("the twin over time: older years show older results and a younger person", async ({ page }) => {
  const problems = watch(page);
  await signIn(page, "patient");
  await page.goto("/app/twin");
  await ready(page);
  const slider = page.getByRole("slider");
  await expect(slider).toHaveAttribute("aria-valuetext", "Now");
  await slider.focus(); await page.keyboard.press("Home");
  await expect(slider).toHaveAttribute("aria-valuetext", "2012");
  await expect(page.getByText("Recorded: Migraine.", { exact: false })).toBeVisible();
  await expect(page.locator("[data-person]")).toHaveAttribute("data-person", "adult-female");
  await ready(page);
  await expect(page.getByRole("button", { name: /^Fasting Glucose, / })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Diagnosis: Migraine" })).toBeVisible();
  await page.keyboard.press("End");
  await ready(page);
  await expect(page.locator("[data-person]")).toHaveAttribute("data-person", "middle-female");
  await expect(page.getByRole("button", { name: /^Fasting Glucose, above range/ })).toBeVisible();
  expect(problems).toEqual([]);
});

test("since your last visit: list and points on the body", async ({ page }) => {
  await signIn(page, "patient");
  await page.goto("/app/twin");
  const panel = page.locator("#since-your-last-visit");
  await expect(panel.getByRole("listitem").filter({ hasText: "Fasting Glucose" })).toContainText("Better");
  await expect(panel.getByRole("listitem").filter({ hasText: "Sprained ankle" })).toContainText("Resolved");
  await ready(page);
  await panel.getByRole("switch", { name: "Show changes on the body" }).click();
  await expect(page.getByRole("button", { name: "Fasting Glucose, better: 101 mg/dL" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Resolved: Sprained ankle" })).toBeVisible();
});

test("medicines: order, accept, demo code, deliver", async ({ browser }) => {
  // A patient of their own, so the demo prescription stays available and the test can run again.
  const id = Date.now().toString(36), patient = await (await browser.newContext()).newPage(), doctor = await (await browser.newContext()).newPage(), desk = await (await browser.newContext()).newPage();
  const problems = [patient, doctor, desk].map(watch);
  await patient.goto("/register");
  await expect(patient.getByRole("button", { name: "Doctor" })).toHaveCount(0);
  await patient.getByLabel("First name").fill("Order"); await patient.getByLabel("Last name").fill(`Buyer${id}`);
  await patient.getByLabel("Email").fill(`buyer-${id}@test.local`); await patient.getByLabel("Password").fill(PASSWORD);
  await patient.getByLabel("Date of birth").fill("1990-01-01"); await patient.getByLabel("Gender").selectOption("MALE");
  await patient.getByRole("button", { name: "Create account" }).click();
  await expect(patient).toHaveURL(/\/app$/);

  await patient.goto("/app/appointments"); await patient.getByRole("button", { name: "Book an appointment" }).click();
  await patient.getByLabel("Specialty").selectOption({ label: "Cardiologist" });
  await patient.getByLabel("Doctor", { exact: true }).selectOption({ index: 1 });
  for (let ahead = 2; ahead < 60; ahead++) {
    const d = new Date(); d.setDate(d.getDate() + ahead); if ([0, 6].includes(d.getDay())) continue;
    await patient.getByLabel("Day").fill(d.toLocaleDateString("en-CA"));
    const time = patient.locator("fieldset button"), none = patient.getByText(/This day is full|does not work/);
    await expect(time.first().or(none)).toBeVisible();
    if (await time.count()) { await time.first().click(); break; }
  }
  await patient.getByLabel("What is it about?").fill("Refill"); await patient.getByRole("checkbox").check();
  await patient.getByRole("button", { name: "Request appointment" }).click();
  await expect(patient.getByText("Request sent", { exact: false })).toBeVisible();

  await signIn(doctor, "cardiologist"); await doctor.goto("/app/appointments"); await doctor.getByRole("button", { name: "All", exact: true }).click();
  const visit = doctor.getByRole("listitem").filter({ hasText: `Buyer${id}` });
  await visit.getByRole("button", { name: "Accept" }).click(); await visit.getByRole("button", { name: "Start visit" }).click();
  await doctor.getByLabel("Diagnosis").fill("Hypertension"); await doctor.getByRole("button", { name: "Add medicine" }).click();
  await doctor.getByLabel("Medicine", { exact: true }).fill("Amlodipine"); await doctor.getByLabel("Dose, with unit").fill("5 mg"); await doctor.getByLabel("How often").fill("Once daily");
  await doctor.getByLabel("Days", { exact: true }).last().fill("30");
  await doctor.getByRole("button", { name: "Complete visit" }).click(); await expect(doctor).toHaveURL(/prescriptions/);
  await doctor.getByRole("listitem").filter({ hasText: `Buyer${id}` }).getByRole("button", { name: "Approve and issue" }).click();
  await doctor.getByRole("dialog").getByRole("button", { name: "Approve and issue" }).click();
  await expect(doctor.getByText("Prescription issued")).toBeVisible();

  await patient.goto("/app/prescriptions"); await patient.getByRole("link", { name: "Order medicines" }).click();
  await patient.getByRole("button", { name: "Order medicines" }).click();
  await patient.getByLabel(/Amlodipine 5 mg/).check(); await patient.getByLabel("Days of Amlodipine").fill("20");
  await patient.getByLabel("Delivery address").fill("12 Sample Street, Testville"); await patient.getByLabel("Phone").fill("+91 90000 00009");
  await patient.getByText("UPI QR code").click(); await patient.getByRole("button", { name: "Place order" }).click();
  await expect(patient.getByText("The pharmacy tells you the price", { exact: false })).toBeVisible();

  await signIn(desk, "pharmacist");
  const card = desk.getByRole("listitem").filter({ has: desk.getByRole("heading", { name: new RegExp(`Buyer${id}`) }) });
  await card.getByRole("button", { name: "Accept" }).click(); await desk.getByLabel("Total to pay, in rupees").fill("240.50"); await desk.getByRole("button", { name: "Accept order" }).click();
  await card.getByRole("button", { name: "Mark as packed" }).click(); await card.getByRole("button", { name: "Send out for delivery" }).click();
  await patient.reload();
  await expect(patient.getByText("Demo UPI code, do not pay")).toBeVisible();
  await expect(patient.getByRole("listitem").filter({ hasText: "On its way" }).last()).toHaveAttribute("aria-current", "step");
  await card.getByRole("button", { name: "Payment received" }).click(); await card.getByRole("button", { name: "Mark as delivered" }).click();
  await expect(card).toHaveCount(0);
  await patient.reload(); await expect(patient.getByText(/240\.50 received/)).toBeVisible();
  expect(problems.flat()).toEqual([]);
});

test("nearby doctors: find a place, see the specialty first, get directions", async ({ page }) => {
  const problems = watch(page); await fakeMap(page);
  await signIn(page, "patient"); await page.goto("/app/nearby");
  await page.getByLabel("Specialty").selectOption({ label: "Cardiologist" });
  await expect(page.getByRole("heading", { name: "Cardiologists you can book here" })).toBeVisible();
  await page.getByLabel("Town, area or postcode").fill("Sampleton"); await page.getByRole("button", { name: "Find", exact: true }).click();
  await expect(page.getByRole("button", { name: "Sample Heart Centre" }).first()).toBeVisible();
  await expect(page.locator(".map-pin")).toHaveCount(2);
  await expect(page.getByText("Hospital, specialty not listed")).toBeVisible();
  await expect(page.getByRole("link", { name: "Directions" }).first()).toHaveAttribute("href", /google\.com\/maps\/dir\/.*12\.971,77\.591/);
  await page.getByRole("link", { name: "Book" }).first().click();
  await expect(page.getByLabel("Doctor", { exact: true })).toHaveValue(/\d+/);
  expect(problems).toEqual([]);
});

test("nearby doctors: a refused location is explained", async ({ page }) => {
  await signIn(page, "patient"); await page.goto("/app/nearby");
  await page.getByRole("button", { name: "Use my location" }).click();
  await expect(page.getByText("type a place instead", { exact: false })).toBeVisible();
});

test("guide: opens pages and sections, explains, and knows its limits", async ({ page }) => {
  const problems = watch(page);
  await signIn(page, "patient");
  await guide(page, "take me to my allergies");
  await expect(page).toHaveURL(/\/app\/twin/);
  await expect(page.locator("#allergies")).toBeInViewport();
  await guide(page, "how do I order medicines?");
  await expect(page.getByRole("dialog", { name: "Guide" })).toContainText("choose what you need and for how many days");
  await page.getByRole("button", { name: "Open Medicine orders" }).click();
  await expect(page).toHaveURL(/\/app\/medicines/);
  await guide(page, "open password settings");
  await expect(page).toHaveURL(/\/app\/settings/);
  await expect(page.locator("#password")).toBeInViewport();
  await guide(page, "dark mode"); await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await guide(page, "I have chest pain"); await expect(page.getByText("Call your local emergency number or go", { exact: false })).toBeVisible();
  await guide(page, "What was my last HbA1c?"); await page.getByRole("button", { name: "Ask the copilot" }).click();
  await expect(page).toHaveURL(/\/app\/copilot$/); await expect(page.getByLabel("Your question")).toHaveValue("What was my last HbA1c?");
  await guide(page, "audit log"); await expect(page).toHaveURL(/\/app\/copilot$/);
  expect(problems).toEqual([]);
});

const JUMPS: [string, string, RegExp][] = [
  ["doctor", "open review values", /\/app\/review$/], ["nurse", "take me to follow-ups", /\/app\/followups$/], ["coordinator", "referrals", /\/app\/referrals$/],
  ["admin", "show me the audit log", /\/app\/admin\/audit$/], ["caregiver", "go to appointments", /\/app\/appointments$/], ["pharmacist", "settings", /\/app\/settings$/], ["doctor", "open Kavya Rao", /\/app\/patients\/\d+$/],
];
for (const [who, text, url] of JUMPS) test(`guide on a phone: ${who}, "${text}"`, async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 800 });
  await signIn(page, who); await guide(page, text);
  await expect(page).toHaveURL(url);
  // The chat makes way for the page.
  await expect(page.getByRole("dialog", { name: "Guide" })).toHaveCount(0);
});

test("guide: a doctor inside a record jumps between its parts; a visitor is helped too", async ({ page }) => {
  await page.goto("/"); await guide(page, "I am a doctor");
  await expect(page).toHaveURL(/\/login$/);
  await signIn(page, "doctor"); await guide(page, "open Kavya Rao"); await expect(page).toHaveURL(/\/app\/patients\/\d+$/);
  await guide(page, "show the briefing"); await expect(page).toHaveURL(/tab=brief/);
});

test("administrator adds a doctor, who still needs verification", async ({ page }) => {
  const id = Date.now().toString(36);
  await signIn(page, "admin"); await page.goto("/app/admin/users");
  await page.getByRole("button", { name: "Add staff account" }).click();
  const form = page.getByRole("dialog");
  await form.getByLabel("First name").fill("Added"); await form.getByLabel("Last name").fill(`Doctor${id}`); await form.getByLabel("Email").fill(`added-${id}@test.local`);
  await form.getByLabel("First password").fill(PASSWORD); await form.getByLabel("Specialty").selectOption({ label: "Dermatologist" }); await form.getByLabel("Licence number").fill(`LIC-${id}`);
  await form.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("row", { name: new RegExp(`Doctor${id}`) })).toContainText("Verify licence");
});
