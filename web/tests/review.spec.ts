import { test, expect } from "@playwright/test";

test("mobile reviews step through a saved simulation without revealing the river", async ({
  page,
}, info) => {
  await page.goto("/");
  await page.getByRole("link", { name: /Hand analysis/ }).click();
  await page.getByRole("button", { name: "Open example" }).click();
  const nav = page.getByRole("navigation", { name: "Replay street" });
  await expect(nav).toBeVisible();
  await nav.getByRole("button", { name: "Flop", exact: true }).click();
  await expect(page.locator(".potSize b")).toHaveText("18");
  await expect(page.getByText("25.0%", { exact: true })).toBeVisible();
  await expect(page.getByLabel("9h", { exact: true })).toHaveCount(0);
  await expect(page.getByLabel("As", { exact: true })).toHaveCount(0);
  await expect(
    page.getByRole("table", { name: "Action probabilities at this decision" }),
  ).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: info.outputPath("review-mobile.png"),
    fullPage: true,
  });
  await page.setViewportSize({ width: 1280, height: 940 });
  await page.screenshot({
    path: info.outputPath("review-desktop.png"),
    fullPage: true,
  });
  await page.getByRole("button", { name: "Next" }).click();
  await expect(page.getByText("Turn actions")).toBeVisible();
  await nav.getByRole("button", { name: "River", exact: true }).click();
  await expect(page.getByText("Exact deals")).toBeVisible();
  await nav.getByRole("button", { name: "Result", exact: true }).click();
  await expect(page.getByText("+40 chips")).toBeVisible();
  await page.reload();
  await page.getByRole("link", { name: "Saved reviews" }).click();
  await page.getByRole("link", { name: /Hearts on the river/ }).click();
  page.once("dialog", (d) => d.accept());
  await page.getByRole("button", { name: "Delete review" }).click();
  await expect(
    page.getByText("Completed reviews will appear here."),
  ).toBeVisible();
});

test("manual entry rejects an unfinished hand and imports a simulator export", async ({
  page,
}) => {
  await page.goto("/#review");
  await page.getByRole("button", { name: "Enter a hand" }).click();
  await page.getByLabel("Hand title").fill("Blind walk");
  await page.getByLabel("Seat 1 cards").fill("As Td");
  await page.getByRole("button", { name: "Analyze and save" }).click();
  await expect(page.getByRole("alert")).toContainText("Hand unfinished");
  await page.getByRole("button", { name: "Add action" }).click();
  await page.getByLabel("Move 1").selectOption("fold");
  await page.getByRole("button", { name: "Analyze and save" }).click();
  await page.getByRole("button", { name: "Result", exact: true }).click();
  await expect(page.getByText("-1 chips")).toBeVisible();
  await expect(page.getByText("Unknown", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Saved reviews" }).click();
  await page
    .getByLabel("Import completed hand")
    .setInputFiles("public/example-hand.json");
  await expect(
    page.getByRole("navigation", { name: "Replay street" }),
  ).toBeVisible();
});
