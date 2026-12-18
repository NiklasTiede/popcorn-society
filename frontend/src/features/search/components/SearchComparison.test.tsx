import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import SearchComparison from "./SearchComparison";

const movies = [
  {
    id: 1,
    primaryTitle: "Nightcrawler",
    startYear: 2014,
    runtimeMinutes: 117,
    imdbRating: 7.8,
  },
  { id: 2, primaryTitle: "It Follows" },
  { id: 3, primaryTitle: "Arrival", startYear: 2016 },
];

test("hides comparison for a single result", () => {
  render(<SearchComparison movies={movies.slice(0, 1)} />);
  expect(screen.queryByText("Compare two movies")).toBeNull();
});

test("compares distinct results and handles missing data", () => {
  render(<SearchComparison movies={movies} />);
  fireEvent.click(screen.getByText("Compare two movies"));
  const table = within(screen.getByRole("table", { name: "Movie comparison" }));
  expect(table.getByText("2014")).toBeTruthy();
  expect(table.getByText("117 min")).toBeTruthy();
  expect(table.getByText("7.8")).toBeTruthy();
  expect(table.getAllByText("—")).toHaveLength(3);

  const second = screen.getByRole("combobox", { name: "Second movie" });
  expect(
    within(second)
      .getByRole("option", { name: /Nightcrawler/ })
      .hasAttribute("disabled"),
  ).toBe(true);
  fireEvent.change(second, { target: { value: "2" } });
  expect(table.getByText("Arrival")).toBeTruthy();
  expect(table.getByText("2016")).toBeTruthy();
  expect(table.queryByText("It Follows")).toBeNull();

  const first = screen.getByRole("combobox", { name: "First movie" });
  expect(
    within(first)
      .getByRole("option", { name: /Arrival/ })
      .hasAttribute("disabled"),
  ).toBe(true);
  fireEvent.change(first, { target: { value: "1" } });
  expect(table.getByText("It Follows")).toBeTruthy();
  expect(table.queryByText("Nightcrawler")).toBeNull();
});

test("does not compare two copies of the same movie", () => {
  render(
    <SearchComparison
      movies={[...movies.slice(0, 1), ...movies.slice(0, 1)]}
    />,
  );
  expect(screen.queryByText("Compare two movies")).toBeNull();
});

test("resets the pair when the result page changes", () => {
  const { rerender } = render(<SearchComparison movies={movies} />);
  fireEvent.click(screen.getByText("Compare two movies"));
  fireEvent.change(screen.getByRole("combobox", { name: "Second movie" }), {
    target: { value: "2" },
  });
  rerender(<SearchComparison movies={movies.slice(0, 2)} />);
  fireEvent.click(screen.getByText("Compare two movies"));
  const table = within(screen.getByRole("table"));
  expect(table.getByText("Nightcrawler")).toBeTruthy();
  expect(table.getByText("It Follows")).toBeTruthy();
  expect(table.queryByText("Arrival")).toBeNull();
});
