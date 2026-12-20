import { expect, test } from "./browser-test";

// No catalog routes are intercepted. The isolated stack seeds and indexes this title.
test("finds an indexed movie and opens its persisted details", async ({ page }) => {
  await page.goto("/movie-search");
  const search = page.getByRole("textbox", { name: "search" });
  await search.fill("Nightcrawler");
  const results = page.waitForResponse(
    (response) =>
      response.request().method() === "POST" &&
      new URL(response.url()).pathname === "/api/v1/search/movies",
  );
  await search.press("Enter");
  expect((await results).status()).toBe(200);

  const movie = page
    .getByRole("grid", { name: "Search results" })
    .getByRole("link", { name: /Nightcrawler/ });
  const details = page.waitForResponse("**/api/v1/movies/2872718");
  await movie.click();
  const response = await details;
  expect(response.status()).toBe(200);
  expect(await response.json()).toMatchObject({
    id: 2872718,
    imdbId: "tt2872718",
    primaryTitle: "Nightcrawler",
  });
  await expect(page).toHaveURL(/\/movie\?id=2872718$/);
  await expect(page.getByRole("heading", { name: "Nightcrawler" })).toBeVisible();
  await expect(
    page.getByText("A driven freelancer enters the world of crime journalism."),
  ).toBeVisible();
});
