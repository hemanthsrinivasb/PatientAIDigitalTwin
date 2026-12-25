import { expect, type Page } from "@playwright/test";

export const PASSWORD = "Meridian-Demo-1";
export async function signIn(page: Page, name: string) {
  await page.goto("/login");
  await page.getByLabel("Email").fill(name.includes("@") ? name : `${name}@demo.local`);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/app$/);
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
}
/** Fails a test on script errors and failed API calls it did not expect. */
export function watch(page: Page) {
  const problems: string[] = [];
  page.on("pageerror", (e) => problems.push(`script: ${e.message}`));
  page.on("console", (m) => { if (m.type() === "error" && !/status of 401/.test(m.text())) problems.push(`console: ${m.text()}`); });
  page.on("response", (r) => { if (r.url().includes("/api/v1/") && r.status() >= 400 && !r.url().endsWith("/auth/refresh")) problems.push(`${r.status()} ${r.url()}`); });
  return problems;
}
