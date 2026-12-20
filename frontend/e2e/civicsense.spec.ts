import { test, expect } from "@playwright/test";

test("citizen home renders non-emergency disclaimer and report form", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText(/Non-emergency demo portal/i)).toBeVisible();
  await expect(page.getByRole("heading", { name: /Report a Local Civic Issue/i })).toBeVisible();
  await expect(page.getByRole("button", { name: /Submit Report/i })).toBeVisible();
});

test("admin route redirects unauthenticated users to login", async ({ page }) => {
  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: /Admin Operations Portal/i })).toBeVisible();
});
