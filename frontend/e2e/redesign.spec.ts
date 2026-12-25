import { expect, test } from "@playwright/test";
import { signIn, watch } from "./helpers";

test("theme: the top bar switch and Settings change it, and it is remembered without a flash", async ({ page }) => {
  const problems = watch(page);
  await page.emulateMedia({ colorScheme: "light" });
  await signIn(page, "patient");
  const html = page.locator("html");
  await expect(html).toHaveAttribute("data-theme", "light");
  await page.getByTestId("theme-switch").click();
  await expect(html).toHaveAttribute("data-theme", "dark");
  await expect(page.getByRole("button", { name: "Switch to light mode" })).toBeVisible();

  // The saved theme is applied before the page is drawn.
  await page.goto("/app/settings", { waitUntil: "domcontentloaded" });
  expect(await html.getAttribute("data-theme")).toBe("dark");

  const choices = page.getByRole("radiogroup", { name: "Colour theme" });
  await expect(choices.getByRole("radio", { name: "Dark" })).toHaveAttribute("aria-checked", "true");
  await choices.getByRole("radio", { name: "Same as this device" }).click();
  await expect(html).toHaveAttribute("data-theme", "light");
  await page.emulateMedia({ colorScheme: "dark" });
  await expect(html).toHaveAttribute("data-theme", "dark");
  await choices.getByRole("radio", { name: "Light" }).click();
  await expect(html).toHaveAttribute("data-theme", "light");
  expect(problems).toEqual([]);
});

test("theme: the landing page and sign-in follow the device setting", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.goto("/");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.goto("/login");
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
});

const expected = (age: number | null, gender: string) => {
  const stage = age === null ? "adult" : age < 5 ? "toddler" : age < 12 ? "child" : age < 18 ? "teen" : age < 40 ? "adult" : age < 60 ? "middle" : "senior";
  return `${stage}-${/female/i.test(gender) ? "female" : /^male|, male/i.test(gender) ? "male" : "neutral"}`;
};

test("avatars: each patient's portrait matches their age and gender, staff show initials", async ({ page }) => {
  const problems = watch(page);
  await signIn(page, "doctor");
  await expect(page.locator('header [data-avatar="initials"]')).toBeVisible();
  await page.goto("/app/patients");
  const rows = page.locator("#content li a[href^='/app/patients/']");
  await expect(rows.first()).toBeVisible();
  const count = await rows.count();
  expect(count).toBeGreaterThan(0);
  for (let i = 0; i < count; i++) {
    const row = rows.nth(i), text = (await row.innerText()).replace(/\s+/g, " ");
    const age = /(\d+) years/.exec(text)?.[1], gender = /years, (\w+)/.exec(text)?.[1] ?? "";
    const img = row.locator("img[data-avatar]");
    await expect(img).toHaveAttribute("data-avatar", expected(age ? +age : null, gender));
    await expect.poll(() => img.evaluate((el: HTMLImageElement) => el.complete && el.naturalWidth)).toBeGreaterThan(0);
  }
  expect(problems).toEqual([]);
});

test("digital twin: the person matches the patient and findings can be chosen", async ({ page }) => {
  const problems = watch(page);
  await signIn(page, "patient");
  await expect(page.locator("header img[data-avatar]")).toBeVisible();
  await page.goto("/app/twin");
  const person = page.locator("[data-person]");
  await expect(person).toBeVisible();
  const key = await person.getAttribute("data-person");
  expect(key).toMatch(/^(toddler|child|teen|adult|middle|senior)-(female|male|neutral)$/);
  await expect(page.locator("#content img[data-avatar]").first()).toHaveAttribute("data-avatar", key!);
  // Either the 3D person or, without WebGL, the line figure: findings are shown on both.
  await expect.poll(() => person.getAttribute("data-state"), { timeout: 30_000 }).toMatch(/ready|failed/);
  const pins = page.getByRole("button", { name: /range|Diagnosis|Blood pressure/ });
  await expect(pins.first()).toBeVisible();
  await pins.first().click();
  if (await person.getAttribute("data-state") === "ready") {
    await expect(page.getByRole("button", { name: "Show the whole body" })).toBeVisible();
    await page.getByRole("button", { name: "Show the whole body" }).click();
    await expect(page.getByRole("group", { name: "Skin tone of your figure" })).toBeVisible();
    await page.getByRole("button", { name: "Deep skin tone" }).click();
    await expect(page.getByRole("button", { name: "Deep skin tone" })).toHaveAttribute("aria-pressed", "true");
    expect(await page.evaluate(() => localStorage.getItem("avatar-tone"))).toBe("deep");
  }
  expect(problems).toEqual([]);
});

test("navigation: the sidebar shrinks to icons, and a phone has a bottom bar", async ({ page }) => {
  await signIn(page, "patient");
  const side = page.getByRole("navigation", { name: "Main" });
  await page.getByRole("button", { name: "Shrink menu to icons" }).click();
  await expect(side.getByText("Timeline", { exact: true })).toHaveClass(/sr-only/);
  await page.reload();
  await expect(page.getByRole("button", { name: "Show menu labels" })).toBeVisible();
  await page.getByRole("button", { name: "Show menu labels" }).click();

  await page.setViewportSize({ width: 390, height: 844 });
  const bar = page.getByRole("navigation", { name: "Main pages" });
  await expect(bar).toBeVisible();
  await bar.getByRole("link", { name: "Twin" }).click();
  await expect(page).toHaveURL(/\/app\/twin/);
  await bar.getByRole("link", { name: "Timeline" }).click();
  await expect(page).toHaveURL(/\/app\/timeline/);
  await bar.getByRole("button", { name: "More" }).click();
  await page.getByRole("dialog", { name: "Menu" }).getByRole("link", { name: "Consent" }).click();
  await expect(page).toHaveURL(/\/app\/consent/);
  // Touch targets are at least 44 pixels.
  for (const link of await bar.getByRole("link").all()) expect((await link.boundingBox())!.height).toBeGreaterThanOrEqual(44);
});

test("admin tables turn into cards on a phone", async ({ page }) => {
  await signIn(page, "admin");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/app/admin/users");
  const cell = page.locator("td[data-label='Role']").first();
  await expect(cell).toBeVisible();
  expect(await cell.evaluate((el) => getComputedStyle(el).display)).toBe("grid");
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
});
