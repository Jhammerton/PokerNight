import { test, expect } from "@playwright/test";
test("research compares published results without opening a live table", async ({
  page,
}, info) => {
  const requests: string[] = [];
  page.on("request", (r) => {
    if (r.url().includes("tables/research")) requests.push(r.url());
  });
  await page.goto("/");
  await page.getByRole("link", { name: "Research" }).click();
  await expect(page.getByRole("figure")).toContainText("188.2");
  await expect(page.getByRole("article")).toContainText("spans zero");
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({
    path: info.outputPath("research.png"),
    fullPage: true,
  });
  await page.setViewportSize({ width: 320, height: 680 });
  for (const [topic, value, source] of [
    ["Equity", "0.839", "experiments/reference/README.md"],
    ["Vision", "59.8", "docs/vision.md"],
    ["Strategy", "111.7", "docs/adaptive.md"],
  ]) {
    const button = page.getByRole("button", { name: topic });
    await button.click();
    await expect(button).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByRole("figure")).toContainText(value);
    await expect(
      page.getByRole("link", { name: "Read the full study" }),
    ).toHaveAttribute(
      "href",
      "https://github.com/Jhammerton/PokerNight/blob/main/" + source,
    );
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(320);
  }
  await page.getByRole("link", { name: "All sessions" }).click();
  await expect(
    page.getByRole("button", { name: "Start a table" }),
  ).toBeVisible();
  expect(requests).toEqual([]);
});
