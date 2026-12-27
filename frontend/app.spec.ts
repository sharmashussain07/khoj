import { test, expect } from "@playwright/test";
test("production workspace", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => {
    console.log(e.message);
    errors.push(e.message);
  });
  page.on("console", (e) => {
    if (e.type() === "error") errors.push(e.text());
  });
  page.on("response", (r) => {
    if (r.status() >= 400) errors.push(r.url());
  });
  page.on("requestfailed", (r) => {
    if (r.failure()?.errorText !== "net::ERR_ABORTED") errors.push(r.url());
  });
  async function snap(name) {
    await page.waitForTimeout(2400);
    await page.screenshot({
      path: "../docs/screens/" + name + ".png",
      fullPage: true,
    });
    expect(
      await page.evaluate(() => document.body.scrollWidth <= innerWidth),
    ).toBeTruthy();
  }
  const btn = (name) => page.getByRole("button", { name, exact: true });
  const go = async (name) => {
    await btn(name).click();
    await expect(page.locator("h1")).toHaveText(name);
  };
  await page.goto("/");
  await snap("login");
  if (!process.env.REUSE) await btn("Create local account").click();
  await page.locator("[name=name]").fill("researcher");
  await page.locator("[name=password]").fill("test-account-2026");
  await btn(process.env.REUSE ? "Sign in" : "Register").click();
  await page.waitForTimeout(1200);
  await expect(btn("New Investigation")).toBeVisible();
  await snap("workspace");
  await btn("Find Case by ID").click();
  await page.getByPlaceholder("Case ID").fill("1");
  await btn("Open case").click();
  await expect(page.getByText("Case #1", { exact: true })).toBeVisible();
  await btn("New Investigation").click();
  await go("Overview");
  await expect(page.getByText("Total records")).toBeVisible({ timeout: 6000 });
  await snap("overview");
  await btn("Assistant").click();
  await page
    .getByLabel("Ask Khoj")
    .fill("Show theft cases in Bengaluru during 2018");
  await btn("Send").click();
  await expect(
    page.locator(".turn").last().locator("button").first(),
  ).toBeVisible();
  await page.locator(".refs button").first().click();
  await expect(page.locator(".record h2")).toBeVisible();
  await snap("assistant");
  await btn("New Investigation").click();
  await btn("Show Theft Cases").click();
  await expect(page.getByText(/1326 matching records/)).toBeVisible();
  await expect(btn("New Investigation")).toBeEnabled();
  await go("Crime map");
  await expect(page.locator(".leaflet-container")).toBeVisible();
  await snap("map");
  await btn("Heat").click();
  await page.waitForTimeout(300);
  await btn("Markers").click();
  await go("Analytics");
  await btn("Monthly ↕").click();
  await go("Case explorer");
  await btn("Next").click();
  await btn("Details").first().click();
  await btn("Close").click();
  await go("Reports");
  const download = page.waitForEvent("download");
  await btn("PDF").click();
  expect((await download).suggestedFilename()).toContain("pdf");
  await go("Datasets");
  await expect(btn("Import")).toBeVisible();
  await go("Audit logs");
  await expect(page.getByText("Export pdf").first()).toBeVisible();
  await go("Settings");
  await page.locator("article select").last().selectOption("Dark");
  await go("Overview");
  await page.setViewportSize({ width: 390, height: 844 });
  await snap("mobile");
  await expect(page.locator(".recharts-bar-rectangle").first()).toBeVisible();
  expect(errors).toEqual([]);
  await page.route("**/api/dashboard/stats*", async (route) => {
    await new Promise((r) => setTimeout(r, 800));
    await route.fulfill({ status: 500, json: { detail: "Test outage" } });
  });
  await page.reload();
  await expect(page.getByText("Loading…")).toBeVisible();
  await expect(page.getByText("Test outage")).toBeVisible();
});
