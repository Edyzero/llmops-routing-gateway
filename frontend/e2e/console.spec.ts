import { test, expect } from "@playwright/test";
test.beforeAll(async ({ request }) => {
  for (let i = 0; i < 76; i++) {
    const model = [
      "static_fast",
      "heuristic_router",
      "static_strong",
      "learned_cascade_router",
    ][i % 4];
    const content =
      i % 4 === 1
        ? "Write a Python function to square " + (i % 24)
        : "What is " + ((i % 52) + 1) + "% of 200?";
    const res = await request.post("/v1/chat/completions", {
      headers: { "X-API-Key": "strata-local" },
      data: { model, messages: [{ role: "user", content }] },
    });
    expect(res.ok()).toBeTruthy();
  }
});
for (const width of [1440, 390])
  test("operator journey at " + width, async ({ page }) => {
    await page.setViewportSize({ width, height: width === 390 ? 844 : 960 });
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.message));
    page.on("console", (m) => {
      if (m.type() === "error") errors.push(m.text());
    });
    page.on("response", (r) => {
      if (r.status() >= 400) errors.push(r.url());
    });
    for (const route of [
      "",
      "playground",
      "traces",
      "routing",
      "evaluation",
      "chaos",
    ]) {
      if (route === "traces") await page.getByText("Inspect waterfall").click();
      else await page.goto("/" + route);
      await expect(page.locator("article").first()).toBeVisible();
      if (route === "playground" || route === "chaos") {
        if (route === "playground")
          await page.getByRole("button", { name: "PII", exact: true }).click();
        if (route === "chaos")
          await Promise.all([
            page.waitForResponse((r) => r.url().endsWith("/config")),
            page.getByLabel("fast", { exact: true }).selectOption("503"),
          ]);
        await page.getByRole("button", { name: "Send request" }).click();
        await expect(page.getByText("Inspect waterfall")).toBeVisible();
      }
      if (route === "evaluation" && process.env.REQUIRE_REPORT)
        await expect(page.getByText("Policy comparison")).toBeVisible();
      if (route === "traces")
        await expect(page.getByText("gateway.request")).toBeVisible();
      if (route === "routing") {
        await page.getByText("Apply changes").click();
        await expect(page.getByText("Saved", { exact: true })).toBeVisible();
      }
      await page.waitForLoadState("networkidle");
      expect(
        await page.evaluate(() => document.documentElement.scrollWidth),
      ).toBe(width);
      if (process.env.CAPTURE)
        await page.screenshot({
          path:
            "../docs/screenshots/" +
            (route || "overview") +
            (width === 390 ? "-mobile" : "") +
            ".png",
          animations: "disabled",
          fullPage: !["routing", "traces"].includes(route),
        });
      if (route === "chaos")
        await Promise.all([
          page.waitForResponse((r) => r.url().endsWith("/config")),
          page.getByLabel("fast", { exact: true }).selectOption("none"),
        ]);
    }
    expect(errors).toEqual([]);
  });
