import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { MovieRecordMovieGenreEnum } from "../../../../client/movies/generator-output";
import { ratingApi } from "../../../../shared/api/moviesApi";
import YourRatingsPage from "./YourRatingsPage";

vi.mock("../../../../shared/auth", () => ({
  getUsername: () => "ada",
}));

const makeQueryClient = () =>
  new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  });

const ratingLibraryData = (content: unknown[]) => ({
  pageParams: [0],
  pages: [
    {
      insights: {
        averageImdbDifference: 0.2,
        averageUserRating: 8,
        definingMovies: [],
        distribution: [
          { count: 0, label: "0–3.9" },
          { count: 0, label: "4–5.9" },
          { count: 0, label: "6–6.9" },
          { count: 1, label: "7–7.9" },
          { count: 1, label: "8–8.9" },
          { count: 0, label: "9–10" },
        ],
        favoriteDecades: [{ averageUserRating: 8, label: "2010s", movieCount: 1 }],
        favoriteGenres: [{ averageUserRating: 8, label: "Thriller", movieCount: 1 }],
        totalRatings: content.length,
      },
      items: {
        content,
        last: true,
        page: 0,
        size: 30,
        totalElements: content.length,
        totalPages: 1,
      },
    },
  ],
});

describe("YourRatingsPage", () => {
  let localStorageData: Record<string, string>;

  beforeEach(() => {
    localStorageData = {};
    Object.defineProperty(window, "localStorage", {
      configurable: true,
      value: {
        getItem: vi.fn((key: string) => localStorageData[key] ?? null),
        setItem: vi.fn((key: string, value: string) => {
          localStorageData[key] = value;
        }),
      },
    });
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  test.each([null, undefined])("shows empty ratings with an IMDb difference of %s", (averageImdbDifference) => {
    const queryClient = makeQueryClient();
    queryClient.setQueryData(["rating", "library", "ada", "score_desc", 30], {
      pageParams: [0],
      pages: [{
        insights: { totalRatings: 0, distribution: [], averageImdbDifference },
        items: { content: [], last: true },
      }],
    });

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <YourRatingsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    expect(screen.getByText("No ratings yet")).toBeTruthy();
    expect(screen.getByText("Rate more movies to compare your taste with IMDb.")).toBeTruthy();
    const metric = screen.getByRole("group", { name: "Rated 8+" });
    expect(within(metric).getByText("—")).toBeTruthy();
  });

  test("renders rated movies as a poster grid with stats", () => {
    const queryClient = makeQueryClient();
    queryClient.setQueryData(
      ["rating", "library", "ada", "score_desc", 30],
      ratingLibraryData([
          {
            movie: {
              id: 7,
              primaryTitle: "First Movie",
              startYear: 2014,
              movieGenre: new Set([MovieRecordMovieGenreEnum.Thriller]),
              movieType: "MOVIE",
              runtimeMinutes: 117,
              imdbRating: 7.8,
            },
            rating: 9,
          },
          {
            movie: {
              id: 9,
              primaryTitle: "Second Movie",
              startYear: 2008,
              movieGenre: new Set([MovieRecordMovieGenreEnum.Drama]),
              movieType: "MOVIE",
              runtimeMinutes: 102,
              imdbRating: 8.2,
            },
            rating: 7,
          },
      ]),
    );

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <YourRatingsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    expect(screen.getByRole("heading", { name: "Your ratings" })).toBeTruthy();
    expect(screen.getByRole("grid", { name: "Rated movies" })).toBeTruthy();
    expect(screen.getByText("Your average")).toBeTruthy();
    expect(screen.getByText("8.0")).toBeTruthy();
    expect(
      screen.getByRole("link", { name: "First Movie, 2014 · 117 min" }),
    ).toBeTruthy();
    expect(screen.getByLabelText("Your rating 9 out of 10")).toBeTruthy();
  });

  test("filters high scores and toggles list view", async () => {
    const user = userEvent.setup();
    const queryClient = makeQueryClient();
    queryClient.setQueryData(
      ["rating", "library", "ada", "score_desc", 30],
      ratingLibraryData([
          {
            movie: { id: 7, primaryTitle: "Loved Movie", startYear: 2014 },
            rating: 9,
          },
          {
            movie: { id: 9, primaryTitle: "Okay Movie", startYear: 2012 },
            rating: 6,
          },
      ]),
    );

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <YourRatingsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    await user.click(screen.getByRole("button", { name: "8+ only" }));
    await user.click(screen.getByRole("button", { name: "List view" }));

    expect(screen.getByText("Loved Movie")).toBeTruthy();
    expect(screen.queryByText("Okay Movie")).toBeNull();
    expect(screen.getByRole("list", { name: "Rated movies" })).toBeTruthy();
  });

  test("clears the taste summary while the last rating deletion is pending", async () => {
    const user = userEvent.setup();
    const queryClient = makeQueryClient();
    const movie = { id: 7, primaryTitle: "Last Movie", startYear: 2014 };
    vi.spyOn(ratingApi, "deleteRating").mockReturnValue(new Promise<never>(() => {}));
    queryClient.setQueryData(["rating", "library", "ada", "score_desc", 30], {
      pageParams: [0],
      pages: [{
        insights: {
          totalRatings: 1,
          averageUserRating: 9,
          distribution: [{ label: "9–10", count: 1 }],
          definingMovies: [{ movie, userRating: 9 }],
        },
        items: { content: [{ movie, rating: 9 }], last: true, totalElements: 1 },
      }],
    });

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <YourRatingsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    expect(screen.getByText("Defining films")).toBeTruthy();
    expect(screen.getByText("100%")).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "Delete rating" }));

    expect(await screen.findByText("No ratings yet")).toBeTruthy();
    expect(screen.queryByText("Defining films")).toBeNull();
    expect(screen.queryByRole("link", { name: /Last Movie/ })).toBeNull();
    expect(within(screen.getByRole("group", { name: "Rated" })).getByText("0")).toBeTruthy();
    expect(within(screen.getByRole("group", { name: "Rated 8+" })).getByText("—")).toBeTruthy();
    expect(within(screen.getByRole("group", { name: "Your average" })).getByText("—")).toBeTruthy();
  });

  test("removes a rating from the visible library immediately", async () => {
    const user = userEvent.setup();
    const queryClient = makeQueryClient();
    const deleteRating = vi
      .spyOn(ratingApi, "deleteRating")
      .mockResolvedValue({} as never);
    queryClient.setQueryData(
      ["rating", "library", "ada", "score_desc", 30],
      ratingLibraryData([
        {
          movie: { id: 7, primaryTitle: "Remove Me", startYear: 2014 },
          rating: 9,
        },
        {
          movie: { id: 9, primaryTitle: "Keep Me", startYear: 2012 },
          rating: 7,
        },
      ]),
    );

    render(
      <QueryClientProvider client={queryClient}>
        <MemoryRouter>
          <YourRatingsPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );

    await user.click(screen.getAllByRole("button", { name: "Delete rating" })[0]!);

    await waitFor(() => {
      expect(screen.queryByRole("link", { name: /Remove Me/ })).toBeNull();
    });
    expect(screen.getByRole("link", { name: /Keep Me/ })).toBeTruthy();
    expect(deleteRating).toHaveBeenCalledWith(7);
  });
});
