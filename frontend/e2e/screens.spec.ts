import { expect, test } from "@playwright/test";
import { signIn, watch } from "./helpers";

const ROLES: Record<string, string[]> = {
  patient: ["", "/twin", "/timeline", "/records", "/copilot", "/appointments", "/prescriptions", "/symptoms", "/nearby", "/medicines", "/referrals", "/consent", "/notifications", "/settings"],
  doctor: ["", "/patients", "/appointments", "/review", "/prescriptions", "/referrals", "/followups", "/settings"],
  nurse: ["", "/patients", "/appointments", "/prescriptions", "/followups"],
  coordinator: ["", "/referrals", "/followups"],
  pharmacist: ["", "/notifications", "/settings"],
  caregiver: ["", "/appointments", "/referrals"],
  admin: ["", "/admin/users", "/admin/roles", "/admin/audit", "/admin/consents", "/admin/monitoring", "/admin/directory"],
  newdoctor: ["", "/patients", "/appointments", "/review", "/prescriptions", "/referrals", "/followups"],
};
for (const [role, paths] of Object.entries(ROLES)) for (const width of [1280, 768, 390]) {
  test(`${role} at ${width}px: every screen loads, without errors and without sideways scrolling`, async ({ page }) => {
    const problems = watch(page);
    await signIn(page, role);
    await page.setViewportSize({ width, height: 850 });
      for (const path of paths) {
        await page.goto(`/app${path}`);
        await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
        await expect(page.getByRole("status", { name: "Loading" })).toHaveCount(0);
        const wide = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
        expect(wide, `${path} at ${width}px`).toBeLessThanOrEqual(0);
    }
    // An unverified doctor is refused by design.
    expect(problems.filter((p) => !(role === "newdoctor" && /403/.test(p)))).toEqual([]);
  });
}

test("landing page: the figure's years can be changed", async ({ page }) => {
  const problems = watch(page);
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("one picture");
  await page.getByRole("slider").fill("4");
  await expect(page.getByText("A new report waits for review", { exact: false })).toBeVisible();
  await expect(page.getByRole("button", { name: /HbA1c: 6.4 %/ })).toBeVisible();
  expect(problems).toEqual([]);
});

test("signed-out visitors are sent to sign in", async ({ page }) => {
  await page.goto("/app/records");
  await expect(page).toHaveURL(/\/login/);
});
