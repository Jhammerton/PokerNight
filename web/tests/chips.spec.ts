import { test, expect } from "@playwright/test";
import { distribute } from "../src/chips";

test("every mode rejects the $20 case and permits its strictly descending maximum", () => {
  const set = [5, 10, 25, 50, 100]
    .map((value, i) => ({ value, stock: 50, color: String(i) }))
    .reverse();
  for (const style of ["Compact", "Balanced", "Deep"] as const) {
    const blocked = distribute(set, 4, 2000, 5, 10, style, true);
    expect(blocked.rows).toBeUndefined();
    expect(blocked.maximum).toBe(1670);
    const plan = distribute(set, 4, 1670, 5, 10, style, true);
    expect(plan.rows?.map((r) => r.each)).toEqual([8, 9, 10, 11, 12]);
    expect(plan.change).toBe(true);
    const expanded = set.map((c, i) => ({
      ...c,
      stock: [50, 50, 52, 56, 68][i],
    }));
    expect(
      distribute(expanded, 4, 2000, 5, 10, style, true).rows?.map(
        (r) => r.each,
      ),
    ).toEqual([9, 11, 13, 14, 17]);
  }
});

test("a scarce lower chip cannot be skipped, even if making change is impossible", () => {
  const low = { value: 2, stock: 1, color: "Blue" },
    high = { value: 5, stock: 20, color: "Red" };
  expect(distribute([low, high], 4, 10, 1, 2).rows).toBeUndefined();
  expect(
    distribute([{ ...low, stock: 8 }, high], 4, 7, 1, 2).rows,
  ).toBeUndefined();
  expect(
    distribute([{ ...low, stock: 8 }, high], 4, 9, 1, 2).rows?.map(
      (r) => r.each,
    ),
  ).toEqual([2, 1]);
  expect(
    distribute([{ ...low, stock: 0 }, high], 4, 10, 1, 2).rows?.[0].each,
  ).toBe(2);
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
          if (
            Number.isInteger(c) &&
            c >= 0 &&
            c * players <= 18 &&
            (!b || a > b) &&
            (!c || b > c)
          ) {
            all.push(a + b + c);
            if (a >= 2) {
              payable.push(a + b + c);
            }
          }
        }
      const { rows } = distribute(set, players, target, 1, 2);
      expect(Boolean(rows)).toBe(all.length > 0);
      const choices = payable.length ? payable : all;
      for (const style of ["Compact", "Balanced", "Deep"] as const) {
        const plan = distribute(set, players, target, 1, 2, style);
        if (choices.length && style === "Compact")
          expect(plan.count).toBe(Math.min(...choices));
        if (choices.length && style === "Deep")
          expect(plan.count).toBe(Math.max(...choices));
        expect(!!plan.rows).toBe(!!all.length);
        if (plan.rows) {
          for (const r of plan.rows)
            for (const cheaper of plan.rows) {
              if (r.each && cheaper.value < r.value)
                expect(cheaper.each).toBeGreaterThan(r.each);
            }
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
  await expect(page.getByText(/Orange .*chips in your case/)).toHaveCount(0);
  await expect(page.locator(".chipBody table")).toHaveCount(0);
  await expect(page.getByRole("alert")).toContainText("$16.70");
  await page.getByLabel("White count").fill("68");
  await page.getByLabel("Red count").fill("56");
  await page.getByLabel("Blue count").fill("52");
  await expect(page.locator(".chipBody thead th")).toHaveText([
    "Chip",
    "Each",
    "Total needed",
    "Remaining",
  ]);
  await expect(page.locator(".chipBody tbody td:nth-child(2)")).toHaveText([
    "17",
    "14",
    "13",
    "11",
    "9",
  ]);
  await expect(page.locator(".chipBody tfoot td")).toHaveText([
    "64",
    "256",
    "20",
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
  await expect(page.getByText("31 chips per player")).toBeVisible();
  await expect(page.locator(".chipBody tfoot td")).toHaveText([
    "31",
    "186",
    "114",
  ]);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({
    path: info.outputPath("chip-plan.png"),
    fullPage: true,
  });
  await page.setViewportSize({ width: 320, height: 750 });
  for (const [name, count] of [
    ["Compact", "27"],
    ["Deep", "33"],
    ["Balanced", "31"],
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
