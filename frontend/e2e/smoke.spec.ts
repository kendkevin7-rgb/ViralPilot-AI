import { expect, type Page, test } from "@playwright/test";

const DEMO_EMAIL = "demo@viralpilot.ai";
const DEMO_PASSWORD = "ViralPilot2026!";

async function login(page: Page) {
  await page.goto("/login");
  await page.getByLabel("Email address").fill(DEMO_EMAIL);
  await page.getByPlaceholder("Your password").fill(DEMO_PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/dashboard/);
}

test("landing page presents the product and sign-in entry", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    /one intelligent workspace/i,
  );
  await expect(page.getByRole("link", { name: "Sign in" }).first()).toBeVisible();
});

test("protected workspace redirects anonymous visitors to login", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login/);
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();
});

test("demo account can sign in and see the dashboard", async ({ page }) => {
  await login(page);
  await expect(page.getByRole("heading", { name: /Welcome back/ })).toBeVisible();
  await expect(page.getByRole("link", { name: "Dashboard" }).first()).toBeVisible();
});

test("sidebar navigation reaches the AI Ad Studio", async ({ page }) => {
  await login(page);
  await page.getByRole("link", { name: "AI Ad Studio" }).click();
  await expect(page).toHaveURL(/\/studio/);
  await expect(page.getByRole("heading", { name: "AI Ad Studio", exact: true })).toBeVisible();
});

test("campaigns and notifications pages render inside the workspace", async ({ page }) => {
  await login(page);
  await page.getByRole("link", { name: "Campaigns", exact: true }).click();
  await expect(page).toHaveURL(/\/campaigns/);
  await expect(
    page.getByRole("heading", { name: "Campaign Management", exact: true }),
  ).toBeVisible();

  await page.goto("/notifications");
  await expect(page.getByRole("heading", { name: "Notifications" })).toBeVisible();
});
