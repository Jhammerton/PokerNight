import { expect, test } from "@playwright/test";

test("local photo entry requires confirmation and catches cards in another seat", async ({
  page,
}) => {
  await page.goto("/#review");
  await page.getByRole("button", { name: "Enter a hand" }).click();
  const first = page.getByLabel("Seat 1 cards");
  await first.fill("As Td");
  await page.getByLabel("Seat 2 cards").fill("Jh 9c");
  const requests: string[] = [];
  page.on("request", (request) => requests.push(request.url()));
  const open = page.getByRole("button", { name: "Read cards from photo" });
  await open.click();
  await page
    .getByLabel("Choose card photo")
    .setInputFiles("public/sample-cards.jpg");
  const card = (i: number) => page.getByLabel("Card " + i, { exact: true });
  await expect(card(2)).toBeVisible();
  await card(1).selectOption("Jh");
  await card(2).selectOption("7c");
  const confirm = page.getByRole("button", { name: /Confirm seat 1/ });
  await expect(confirm).toBeDisabled();
  await expect(page.getByRole("alert")).toContainText("Duplicate card");
  await card(1).selectOption("Ah");
  await expect(first).toHaveValue("As Td");
  await confirm.click();
  await expect(first).toHaveValue("Ah 7c");
  await open.click();
  await page.getByLabel("Close photo import").click();
  await expect(first).toHaveValue("Ah 7c");
  expect(requests).toEqual([]);
});
