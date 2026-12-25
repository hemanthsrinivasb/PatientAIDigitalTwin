import { expect, test } from "@playwright/test";
import { PASSWORD, signIn, watch } from "./helpers";

/** A one-page PDF, built by hand so the test needs no library. */
function pdf(lines: string[]) {
  const text = `BT /F1 12 Tf 60 780 Td 20 TL ${lines.map((l) => `(${l.replace(/[()\\]/g, "\\$&")}) Tj T*`).join(" ")} ET`;
  const parts = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>", "<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>", `<</Length ${text.length}>>stream\n${text}\nendstream`, "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"];
  let out = "%PDF-1.4\n"; const at: number[] = [];
  parts.forEach((p, i) => { at.push(out.length); out += `${i + 1} 0 obj${p}endobj\n`; });
  const start = out.length;
  out += `xref\n0 6\n0000000000 65535 f \n${at.map((n) => `${String(n).padStart(10, "0")} 00000 n \n`).join("")}trailer<</Size 6/Root 1 0 R>>\nstartxref\n${start}\n%%EOF`;
  return Buffer.from(out, "latin1");
}

test("new patient: register, upload, book; doctor: accept, review, treat, prescribe", async ({ browser }) => {
  test.setTimeout(180_000);
  const id = Date.now(), email = `e2e${id}@demo.local`;
  const patient = await (await browser.newContext()).newPage(), doctor = await (await browser.newContext()).newPage();
  const problems = [watch(patient), watch(doctor)];

  await patient.goto("/register");
  await patient.getByLabel("First name").fill("Test");
  await patient.getByLabel("Last name").fill(`Person${id}`);
  await patient.getByLabel("Email").fill(email);
  await patient.getByLabel("Password").fill("short");
  await patient.getByRole("button", { name: "Create account" }).click();
  await expect(patient.getByText("Use at least 10 characters.")).toBeVisible();
  await patient.getByLabel("Password").fill(PASSWORD);
  await patient.getByLabel("Date of birth").fill("1985-02-03");
  await patient.getByLabel("Gender").selectOption("OTHER");
  await patient.getByRole("button", { name: "Create account" }).click();
  await expect(patient).toHaveURL(/\/app$/);

  await patient.goto("/app/records");
  await patient.getByRole("button", { name: "Upload document" }).click();
  await patient.locator('input[type="file"]').setInputFiles({ name: "report.pdf", mimeType: "application/pdf", buffer: pdf(["SYNTHETIC SAMPLE", "Laboratory Report", "Report Date: 02/03/2026", "HbA1c 8.1 % 4.0 - 5.6", "Allergies: Latex"]) });
  await patient.getByRole("dialog").getByRole("button", { name: "Upload", exact: true }).click();
  await expect(patient.getByText("Read", { exact: true })).toBeVisible({ timeout: 60_000 });

  await patient.goto("/app/appointments");
  await patient.getByRole("button", { name: "Book an appointment" }).click();
  const dialog = patient.getByRole("dialog");
  await dialog.getByLabel("Specialty").selectOption({ label: "Physician" });
  await dialog.getByLabel("Doctor", { exact: true }).selectOption({ label: "Dr. Elena Marsh, 14 years of experience" });
  const day = new Date(Date.now() + (8 + (id % 70)) * 86_400_000).toISOString().slice(0, 10);
  await dialog.getByLabel("Day").fill(day);
  await dialog.getByRole("button", { name: /^\d\d:\d\d$/ }).first().click();
  await dialog.getByLabel("What is it about?").fill("Raised blood sugar");
  await dialog.getByRole("checkbox").check();
  await dialog.getByRole("button", { name: "Request appointment" }).click();
  await expect(patient.getByText("Raised blood sugar", { exact: false })).toBeVisible();

  await signIn(doctor, "doctor");
  await doctor.goto("/app/appointments");
  await doctor.getByRole("button", { name: "All", exact: true }).click();
  const visit = doctor.getByRole("listitem").filter({ hasText: `Person${id}` });
  await visit.getByRole("button", { name: "Accept" }).click();
  await expect(visit.getByRole("button", { name: "Start visit" })).toBeVisible();

  await doctor.goto("/app/review");
  const group = doctor.locator("section").filter({ hasText: `Person${id}` });
  const value = group.getByRole("listitem").filter({ hasText: "HbA1c 8.1 %" }).first();
  await value.getByRole("button", { name: "Approve" }).click();
  await expect(group.getByText("HbA1c 8.1 %")).toHaveCount(0);

  await doctor.goto("/app/appointments");
  await doctor.getByRole("button", { name: "All", exact: true }).click();
  await visit.getByRole("button", { name: "Start visit" }).click();
  await doctor.getByLabel("Diagnosis").fill("Type 2 diabetes mellitus");
  await doctor.getByRole("button", { name: "Add medicine" }).click();
  await doctor.getByLabel("Medicine", { exact: true }).fill("Metformin");
  await doctor.getByLabel("Dose, with unit").fill("500 mg");
  await doctor.getByLabel("How often").fill("Twice daily");
  await doctor.getByRole("button", { name: "Complete visit" }).click();
  await expect(doctor).toHaveURL(/prescriptions/);
  await patient.goto("/app/prescriptions");
  await expect(patient.getByText("No prescriptions yet", { exact: false })).toBeVisible();
  const draft = doctor.getByRole("listitem").filter({ hasText: `Person${id}` });
  await draft.getByRole("button", { name: "Approve and issue" }).click();
  await doctor.getByRole("dialog").getByRole("button", { name: "Approve and issue" }).click();
  await expect(draft).toHaveCount(0);
  await patient.reload();
  await expect(patient.getByText("Metformin 500 mg")).toBeVisible();

  await patient.goto("/app/twin");
  await expect(patient.getByRole("button", { name: "HbA1c, above range: 8.1 %", exact: true })).toBeVisible();
  await patient.goto("/app/consent");
  await patient.getByRole("button", { name: "Withdraw access" }).click();
  await expect(patient.getByText("Withdrawn", { exact: true })).toBeVisible();
  await doctor.goto("/app/patients");
  await doctor.getByLabel("Find by name or record number").fill(`Person${id}`);
  await doctor.getByRole("button", { name: "Search" }).click();
  await expect(doctor.getByText("No patient matches.", { exact: false })).toBeVisible();
  expect(problems.flat()).toEqual([]);
});

test("copilot answers with sources and keeps the conversation", async ({ page }) => {
  test.setTimeout(90_000);
  const problems = watch(page);
  await signIn(page, "patient");
  await page.goto("/app/copilot");
  await page.getByLabel("Your question").fill("Which allergies are recorded?");
  await page.keyboard.press("Enter");
  await expect(page.getByText(/\d+ records? match/)).toBeVisible({ timeout: 70_000 });
  await expect(page.locator(".prose-records")).toContainText("Penicillin");
  await page.reload();
  await page.getByRole("button", { name: "Which allergies are recorded?", exact: true }).first().click();
  await expect(page.locator(".prose-records")).toContainText("Penicillin");
  expect(problems).toEqual([]);
});

test("symptoms: emergency advice comes before any suggestion", async ({ page }) => {
  await signIn(page, "patient");
  await page.goto("/app/symptoms");
  await page.getByLabel("Describe the symptoms").fill("Crushing chest pain since this morning");
  await page.getByRole("button", { name: "Suggest a specialty" }).click();
  await expect(page.getByText("Get emergency help now")).toBeVisible();
});

test("dictated note: typed transcript becomes a draft the doctor signs", async ({ page }) => {
  await signIn(page, "doctor");
  await page.goto("/app/patients");
  await page.getByRole("link", { name: /Kavya Rao/ }).click();
  await page.getByRole("button", { name: "Notes" }).click();
  await page.getByRole("button", { name: "Dictate a note" }).click();
  const word = `cough${Date.now()}`;
  await page.getByLabel("Or type what you would say").fill(`She reports ${word}. Temperature 37.2. Impression is a cold. Follow up in one week.`);
  await page.getByRole("button", { name: "Prepare draft" }).click();
  const note = page.getByRole("listitem").filter({ hasText: word });
  await expect(note.getByLabel("What was observed")).toHaveValue(/37.2/);
  await note.getByRole("button", { name: "Sign note" }).click();
  await note.getByRole("button", { name: "Yes, sign this note" }).click();
  await expect(note.getByText("Signed", { exact: true })).toBeVisible();
});

test("session survives a reload and ends on sign out", async ({ page }) => {
  await signIn(page, "caregiver");
  await page.reload();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("People I care for");
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/login/);
  await page.goto("/app");
  await expect(page).toHaveURL(/login/);
});

test("a document uploaded while the list is still loading appears by itself", async ({ page }) => {
  const id = Date.now().toString(36);
  await page.goto("/register");
  await page.getByLabel("First name").fill("Early"); await page.getByLabel("Last name").fill(`Upload${id}`); await page.getByLabel("Email").fill(`early-${id}@test.local`); await page.getByLabel("Password").fill(PASSWORD);
  await page.getByLabel("Date of birth").fill("1985-02-03"); await page.getByLabel("Gender").selectOption("OTHER");
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/app$/);
  // The first answer, without the document, is held back until the upload is done.
  let first = true, letGo = () => {}; const held = new Promise<void>((done) => { letGo = done; });
  await page.route(/\/documents\?/, async (route) => { if (!first) return route.continue(); first = false; const answer = await route.fetch(); await held; await route.fulfill({ response: answer }).catch(() => {}); });
  await page.goto("/app/records");
  await page.getByRole("button", { name: "Upload document" }).click();
  await page.locator('input[type="file"]').setInputFiles({ name: "early.pdf", mimeType: "application/pdf", buffer: pdf(["SYNTHETIC SAMPLE", "Laboratory Report", "HbA1c 5.1 % 4.0 - 5.6"]) });
  await page.getByRole("dialog").getByRole("button", { name: "Upload", exact: true }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  letGo();
  await expect(page.getByRole("button", { name: /early\.pdf/ })).toBeVisible();
});
