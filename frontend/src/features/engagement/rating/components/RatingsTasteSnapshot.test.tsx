import { render, screen, within } from "@testing-library/react";
import { expect, test } from "vitest";
import RatingsTasteSnapshot from "./RatingsTasteSnapshot";

test.each([
  [0, 1, 0, "100%"],
  [2, 0, 1, "33%"],
  [1, 1, 1, "67%"],
  [3, 0, 0, "0%"],
  [0, 0, 0, "—"],
] as const)("shows the 8+ share for bucket counts %i, %i, %i", (low, eight, nine, expected) => {
  const distribution = [
    { label: "7–7.9", count: low },
    { label: "8–8.9", count: eight },
    { label: "9–10", count: nine },
  ];

  render(<RatingsTasteSnapshot insights={{ distribution, totalRatings: low + eight + nine }} />);

  const metric = screen.getByRole("group", { name: "Rated 8+" });
  expect(within(metric).getByText(expected)).toBeTruthy();
});
