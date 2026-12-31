import { test, expect, type Page } from "@playwright/test";

test("two phones join, reconnect and see a corrected payout in history", async ({
  browser,
  page,
}, testInfo) => {
  const tap = async (p: Page, label: string) =>
    p.getByRole("button", { name: label, exact: true }).click();
  const confirm = async (label: string) => {
    await page.getByRole("dialog").getByRole("button", { name: label }).click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
  };
  const fits = async (p: Page) =>
    expect(
      await p.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
  const capture = async (p: Page, file: string) => {
    await p.evaluate(() => document.fonts.ready);
    await fits(p);
    await p.screenshot({
      path: testInfo.outputPath(file + ".png"),
      fullPage: true,
    });
  };
  await page.goto("/");
  await expect(page.getByText("Connected", { exact: true })).toBeVisible();
  await capture(page, "mobile-lobby");
  await page.setViewportSize({ width: 1280, height: 800 });
  await capture(page, "lobby");
  await tap(page, "Start a table");
  await page.getByLabel("Your name").fill("Jack");
  await confirm("Start a table");
  const code = await page.locator(".invite b").innerText();
  expect(code).toHaveLength(6);
  async function join(name: string, width: number) {
    const phone = await browser.newPage({
      viewport: { width, height: 820 },
      isMobile: true,
      hasTouch: true,
    });
    await phone.goto("/");
    await tap(phone, "Join with code");
    await phone.getByLabel("Table code").fill(code);
    await phone.getByLabel("Your name").fill(name);
    await tap(phone, "Request seat");
    await expect(phone.getByText("Waiting for host approval")).toBeVisible();
    await tap(page, "Approve");
    await expect(phone.getByRole("heading", { name: "Players" })).toBeVisible();
    await expect(phone.getByRole("button", { name: "Add to pot" })).toHaveCount(
      0,
    );
    await expect(
      phone.getByRole("button", { name: "Plan starting chips" }),
    ).toHaveCount(0);
    await fits(phone);
    return phone;
  }
  const a = await join("Nora", 360);
  const b = await join("Theo", 390);
  await a.context().setOffline(true);
  await expect(a.getByText("Reconnecting")).toBeVisible();
  await tap(page, "Buy-in or rebuy");
  await page.getByLabel("Chips", { exact: true }).fill("50");
  await confirm("Buy-in or rebuy");
  await tap(page, "Edit blinds");
  await page.getByLabel("Small blind").fill("2");
  await page.getByLabel("Big blind").fill("4");
  await confirm("Save blinds");
  for (const i of [0, 1, 2]) {
    await tap(page, "Add to pot");
    await page
      .getByRole("combobox", { name: "Player" })
      .selectOption({ index: i });
    await page.getByLabel("Chips", { exact: true }).fill("20");
    await confirm("Add to pot");
  }
  await expect(page.locator(".pot")).toHaveText("60 chips");
  await capture(page, "table");
  await page.setViewportSize({ width: 375, height: 810 });
  await capture(page, "host");
  await a.context().setOffline(false);
  await expect(a.locator(".pot")).toHaveText("60 chips");
  await tap(page, "Pay out pot");
  await confirm("Pay out pot");
  await tap(page, "Reverse last edit");
  await confirm("Reverse last edit");
  await expect(page.locator(".pot")).toHaveText("60 chips");
  await tap(page, "Pay out pot");
  await tap(page, "Split pot");
  await page.getByLabel("Nora", { exact: true }).fill("25");
  await page.getByLabel("Theo", { exact: true }).fill("35");
  await confirm("Pay out pot");
  await tap(page, "Cash out");
  await page.getByLabel("Chips", { exact: true }).fill("10");
  await confirm("Cash out");
  await tap(page, "End session");
  await confirm("End and cash out");
  await expect(page.getByRole("heading", { name: "Standings" })).toBeVisible();
  for (const phone of [a, b]) {
    await expect(
      phone.getByRole("heading", { name: "Standings" }),
    ).toBeVisible();
    await phone.reload();
    await expect(phone.getByText("+15", { exact: true })).toBeVisible();
    await phone.getByRole("link", { name: "All sessions" }).click();
    await phone.getByText("Finished", { exact: true }).click();
    await expect(phone.getByText("+5", { exact: true })).toBeVisible();
    await expect(phone.getByText("Reversed", { exact: false })).toBeVisible();
    await fits(phone);
  }
  await capture(b, "history");
  await b.goto("/#analytics");
  await tap(b, "Poker nights");
  await expect(b.locator(".nightRow")).toHaveCount(1);
  await expect(b.locator(".nightRow strong")).toHaveText("+15");
  await expect(b.locator(".trend strong")).toHaveText("+15");
  await fits(b);
  await b.locator(".nightRow").click();
  await expect(b.getByRole("heading", { name: "Standings" })).toBeVisible();
  await a.close();
  await b.close();
});
