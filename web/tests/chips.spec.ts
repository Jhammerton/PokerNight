import { test, expect } from "@playwright/test";
import { distribute } from "../src/chips";

test("four $20 stacks use the fewest necessary ones and favor small chips", () => {
  for (const [fives, ones, counts] of [
    [0, 10, [52, 53, 55]],
    [1, 5, [48, 49, 51]],
    [2, 3, [38, 41, 46]],
  ] as const) {
    const set = [5, 10, 25, 50, 100, 500]
      .map((value, i) => ({
        value,
        stock: i === 5 ? 4 * fives : 50,
        color: String(i),
      }))
      .reverse();
    for (const [i, style] of (
      ["Compact", "Balanced", "Deep"] as const
    ).entries()) {
      const plan = distribute(set, 4, 2000, 5, 10, style, true);
      expect(plan.count).toBe(counts[i]);
      const rows = plan.rows!;
      expect(rows.reduce((s, r) => s + r.value * r.each, 0)).toBe(2000);
      expect(
        rows.every((r) => r.bank >= 0 && r.bank + 4 * r.each === r.stock),
      ).toBe(true);
      expect(rows.find((r) => r.value === 100)!.each).toBe(
        fives === 2 && style === "Deep" ? 1 : ones,
      );
      expect(rows.find((r) => r.value === 500)?.each ?? 0).toBe(fives);
      expect(rows.filter((r) => r.value <= 10).every((r) => r.each >= 9)).toBe(
        true,
      );
      expect(plan.change).toBe(true);
    }
    if (fives === 1) {
      set.find((c) => c.value === 50)!.stock = 60;
      const plan = distribute(set, 4, 2000, 5, 10, "Balanced", true);
      expect(plan.rows!.find((r) => r.value === 100)!.each).toBe(3);
    }
  }
});

test("equal stacks respect limited inventory, exact values and blinds", () => {
  for (let players = 2; players <= 9; players++) {
    const set = [
      { color: "White", value: 1, stock: 27 },
      { color: "Red", value: 5, stock: 38 },
      { color: "Blue", value: 7, stock: 18 },
    ];
    for (let target = 1; target <= 60; target++) {
      const all: number[] = [];
      const payable: number[] = [];
      for (let a = 0; a * players <= 27; a++)
        for (let b = 0; b * players <= 38; b++) {
          const c = (target - a - 5 * b) / 7;
          if (Number.isInteger(c) && c >= 0 && c * players <= 18) {
            all.push(a + b + c);
            if (a >= 2) {
              payable.push(a + b + c);
            }
          }
        }
      const { rows } = distribute(set, players, target, 1, 2);
      expect(Boolean(rows)).toBe(all.length > 0);
      const choices = payable.length ? payable : all;
      for (const style of ["Compact", "Deep"] as const) {
        const plan = distribute(set, players, target, 1, 2, style);
        if (choices.length && style === "Deep")
          expect(plan.count).toBe(Math.max(...choices));
        expect(!!plan.rows).toBe(!!all.length);
        if (plan.rows) {
          expect(plan.change).toBe(payable.length > 0);
          expect(plan.rows.reduce((s, r) => s + r.value * r.each, 0)).toBe(
            target,
          );
          expect(
            plan.rows.every(
              (r) => r.bank >= 0 && r.bank + r.each * players === r.stock,
            ),
          ).toBe(true);
        }
      }
      if (rows) {
        expect(rows.reduce((sum, r) => sum + r.each * r.value, 0)).toBe(target);
        expect(
          rows.every(
            (r) => r.bank >= 0 && r.bank + r.each * players === r.stock,
          ),
        ).toBe(true);
      }
    }
  }
  expect(
    distribute([{ color: "Red", value: 5, stock: 80 }], 4, 100, 1, 2).change,
  ).toBe(false);
});

test("compact favors small chips in a four-player dollar game", async ({
  page,
}, info) => {
  await page.goto("/");
  const click = (name: string) =>
    page.getByRole("button", { name, exact: true }).click();
  await click("Start a table");
  await page.getByLabel("Your name").fill("Alex");
  await click("Dollars ($)");
  await page.getByLabel("Buy-in per player ($)").fill("20");
  await page.getByLabel("Small blind ($)").fill("0.05");
  await page.getByLabel("Big blind ($)").fill("0.10");
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Start a table" })
    .click();
  await click("Plan starting chips");
  await page.getByLabel("Total players, including you").selectOption("4");
  await click("Compact");
  await page.getByText("Edit chip set", { exact: false }).click();
  await page.getByLabel("White count").fill("50");
  for (const [color, value] of Object.entries({
    White: "0.05",
    Red: "0.10",
    Blue: "0.25",
    Green: "0.50",
    Black: "1",
  })) {
    await page.getByLabel(color + " value").fill(value);
  }
  await expect(page.locator(".chipBody thead th")).toHaveText([
    "Chip",
    "Each",
    "Total needed",
    "Remaining",
  ]);
  const each = page.locator(".chipBody tbody td:nth-child(2)");
  await expect(each).toHaveText(["10", "10", "10", "12", "10"]);
  await expect(page.getByText(/at least 10/)).toBeVisible();
  const fives = page.getByRole("combobox", { name: /Orange/ });
  await fives.selectOption("4");
  await expect(each).toHaveText(["10", "10", "10", "12", "5", "1"]);
  await expect(page.getByText(/at least 5/)).toBeVisible();
  await fives.selectOption("8");
  await click("Balanced");
  await expect(each).toHaveText(["12", "9", "8", "7", "3", "2"]);
  await expect(page.locator(".chipBody tfoot td")).toHaveText([
    "41",
    "164",
    "94",
  ]);
  await page.setViewportSize({ width: 320, height: 760 });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(320);
  await page.setViewportSize({ width: 1280, height: 900 });
  await page
    .locator(".chipPlanner")
    .screenshot({ path: info.outputPath("four-stacks.png") });
});

test("host plans six stacks and reuses a custom case without changing the ledger", async ({
  page,
}, info) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Start a table" }).click();
  await page.getByLabel("Your name").fill("Jack");
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Start a table" })
    .click();
  const toggle = page.getByRole("button", { name: "Plan starting chips" });
  await toggle.click();
  const players = page.getByLabel("Total players, including you");
  await players.selectOption("6");
  await expect(page.getByText("27 chips per player")).toBeVisible();
  await expect(page.locator(".chipBody tfoot td")).toHaveText([
    "27",
    "162",
    "138",
  ]);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({
    path: info.outputPath("chip-plan.png"),
    fullPage: true,
  });
  await page.setViewportSize({ width: 320, height: 750 });
  for (const [name, count] of [
    ["Compact", "24"],
    ["Deep", "33"],
    ["Balanced", "27"],
  ]) {
    const button = page.getByRole("button", { name, exact: true });
    await button.click();
    await expect(button).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByText(count + " chips per player")).toBeVisible();
    await expect(page.getByText(/Stack value 200/)).toBeVisible();
  }
  await page.getByText("Edit chip set", { exact: false }).click();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(320);
  for (const color of ["White", "Red", "Blue", "Green"])
    await page.getByLabel(color + " count").fill("0");
  await page.getByLabel("Black count").fill("11");
  await expect(page.getByText(/No identical stacks/)).toBeVisible();
  await page.getByLabel("Black count").fill("12");
  await expect(page.getByText(/need change/)).toBeVisible();
  await page.getByRole("button", { name: "Save chip set" }).click();
  await page.reload();
  await toggle.click();
  await expect(page.locator(".chipBody tbody td")).toHaveText(["2", "4", "8"]);
  await expect(page.locator(".pot")).toHaveText("0 chips");
  await expect(page.locator(".stats")).toContainText("1 / 9");
});
