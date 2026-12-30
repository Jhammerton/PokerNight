import { expect, test } from "@playwright/test";

test("practice resumes a hand, settles once and opens the completed review", async ({
  page,
}, info) => {
  await page.goto("/");
  await page.getByRole("link", { name: /Play against AI/ }).click();
  await expect(page.getByLabel("Opponent")).toHaveValue("adaptive");
  await page.getByRole("button", { name: "Fold", exact: true }).click();
  await expect(
    page.getByText(/First actions tracked: 1 · Folds: 1/),
  ).toBeVisible();
  await page.getByLabel("Opponent").selectOption("check_call");
  await expect(page.getByText(/First actions tracked/)).toHaveCount(0);
  const button = (name: string) =>
    page.getByRole("button", { name, exact: true });
  await expect(page.locator(".opponentCards .backCard")).toHaveCount(2);
  await button("Call 1").click();
  await expect(button("Check")).toBeVisible();
  await page.reload();
  await expect(page.getByLabel("Opponent")).toHaveValue("check_call");
  await expect(page.locator(".potLine")).toContainText("Flop");
  await page.evaluate(() => document.fonts.ready);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: info.outputPath("practice.png"),
    fullPage: true,
  });
  await button("Max").click();
  await button("Bet 38").click();
  await expect(page.locator(".opponentCards .playing")).toHaveCount(2);
  await expect(page.locator(".practiceStats b").first()).toHaveText("1");
  await button("Save & review decisions").click();
  await expect(
    page.getByRole("navigation", { name: "Replay street" }),
  ).toBeVisible({ timeout: 45000 });
  await page.goBack();
  await button("Next hand").click();
  await expect(button("Check")).toBeVisible();
  await expect(page.locator(".practiceStats b").first()).toHaveText("1");
  await page.getByRole("link", { name: "View analytics" }).click();
  const lifetime = page.getByRole("table", { name: "Lifetime results" });
  await expect(lifetime).toContainText("Check / call");
  await expect(page.getByLabel("Explore results")).toHaveValue("2");
  await page.getByLabel("Filter opponent").selectOption("adaptive");
  await expect(page.getByLabel("Explore results")).toHaveValue("1");
  await expect(page.locator(".trend strong")).toHaveText("-1");
  await expect(page.locator(".tendencies")).toContainText("0.0%");
  await page.getByLabel("Explore results").press("Home");
  await expect(page.locator(".trend strong")).toHaveText("0");
  await page.getByLabel("Filter opponent").selectOption("check_call");
  await expect(page.locator(".tendencies .metrics b")).toHaveText([
    "100.0%",
    "0.0%",
    "100.0%",
    "—",
  ]);
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: info.outputPath("analytics.png"),
    fullPage: true,
  });
});
