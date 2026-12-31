import { test, expect } from "@playwright/test";
import { units } from "../src/amounts";

test("decimal inputs preserve exact cents", () => {
  expect(units("0.29", true)).toBe(29);
  expect(units(".1", true)).toBe(10);
  expect(units("1.001", true)).toBeNaN();
  expect(units("1e-2", true)).toBeNaN();
});

test("ten-cent buy-ins and decimal chip values survive settlement", async ({
  page,
}, info) => {
  await page.goto("/");
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  const confirm = async (name: string) => {
    await page
      .getByRole("dialog")
      .getByRole("button", { name, exact: true })
      .click();
    await expect(page.getByRole("dialog")).toHaveCount(0);
  };
  await click("Start a table");
  await page.getByLabel("Your name").fill("Chris");
  await click("Dollars ($)");
  const buy = page.getByLabel("Buy-in per player ($)");
  await expect(buy).toHaveValue("0.10");
  await buy.fill("0.001");
  expect(await buy.evaluate((e: HTMLInputElement) => e.validity.valid)).toBe(
    false,
  );
  await buy.fill("0.10");
  await confirm("Start a table");
  await click("Plan starting chips");
  await page.getByLabel("Total players, including you").selectOption("6");
  await expect(page.getByText(/Stack value \$0.10/)).toBeVisible();
  await page.getByText("Edit chip set", { exact: false }).click();
  const red = page.getByLabel("Red value");
  await red.fill("0.005");
  await expect(
    page.getByRole("button", { name: "Save chip set" }),
  ).toBeDisabled();
  await red.fill("0.10");
  await click("Save chip set");
  await page.reload();
  await click("Plan starting chips");
  await expect(page.locator(".chipBody tbody")).toContainText("Red · $0.10");
  await page.setViewportSize({ width: 360, height: 800 });
  await page.screenshot({
    path: info.outputPath("dollars.png"),
    fullPage: true,
  });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(360);
  await click("Buy-in or rebuy");
  await page.getByLabel("Amount ($)").fill("0.29");
  await confirm("Buy-in or rebuy");
  await click("Add to pot");
  await page.getByLabel("Amount ($)").fill("0.07");
  await confirm("Add to pot");
  await expect(page.locator(".pot")).toHaveText("$0.07");
  await click("Pay out pot");
  await click("Split pot");
  await page.getByLabel("Chris ($)").fill("0.07");
  await expect(page.getByText("$0.00 remaining")).toBeVisible();
  await confirm("Pay out pot");
  await expect(page.getByText(/Chris rebo/)).toContainText("$0.29");
  await click("End session");
  await confirm("End and cash out");
  await page.getByRole("link", { name: "All sessions" }).click();
  await click("Start a table");
  await page.getByLabel("Your name").fill("Chris");
  await confirm("Start a table");
  await click("Plan starting chips");
  await expect(page.getByText(/Stack value 200/)).toBeVisible();
  await click("End session");
  await confirm("End and cash out");
  await page.goto("/#analytics");
  await click("Poker nights");
  await expect(page.locator(".nightRow")).toHaveCount(2);
  await expect(page.locator(".nightRow").last()).toContainText("In 200");
  await expect(page.locator(".trend strong")).toHaveText(["$0.00", "0"]);
  await expect(page.locator(".nightRow").first()).toContainText("In $0.39");
  await expect(page.locator(".nightRow").first()).toContainText("Out $0.39");
});
