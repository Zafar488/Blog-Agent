import { expect, test } from "@playwright/test";

const ROUTES = [
  "/",
  "/login",
  "/register",
  "/dashboard",
  "/generator",
  "/monitor",
  "/research",
  "/articles",
  "/images",
  "/quality",
  "/cloud",
  "/benchmarks",
  "/history",
  "/settings",
];

const VIEWPORTS = [
  { width: 375, height: 812 },
  { width: 768, height: 1024 },
  { width: 1024, height: 768 },
  { width: 1440, height: 900 },
  { width: 1920, height: 1080 },
];

test.describe("ContentPulse E2E verification", () => {
  for (const route of ROUTES) {
    test(`loads ${route} without console errors`, async ({ page }) => {
      const errors: string[] = [];
      page.on("pageerror", (err) => errors.push(err.message));
      await page.goto(`http://127.0.0.1:3010${route}`);
      await expect(page.locator("body")).toBeVisible();
      expect(errors).toEqual([]);
    });
  }

  for (const vp of VIEWPORTS) {
    test(`responsive layout at ${vp.width}px`, async ({ page }) => {
      await page.setViewportSize(vp);
      await page.goto("http://127.0.0.1:3010/dashboard");
      await expect(page.locator("body")).toBeVisible();
    });
  }
});
