import Box from "@mui/material/Box";
import { useState } from "react";
import type { Movie } from "../../catalog";

const SearchComparison = ({ movies }: { movies: Movie[] }) => {
  const results = Array.from(
    new Map(
      movies.map((movie) => [movie.id ?? movie.primaryTitle, movie]),
    ).values(),
  );
  if (results.length < 2) return null;

  return (
    <Comparison
      key={JSON.stringify(
        results.map((movie) => movie.id ?? movie.primaryTitle),
      )}
      movies={results}
    />
  );
};

const Comparison = ({ movies }: { movies: Movie[] }) => {
  const [indices, setIndices] = useState([0, 1]);

  const pair = indices.map((index) => movies[index]!);
  return (
    <Box component="details" sx={{ maxWidth: 600, typography: "body2" }}>
      <Box
        component="summary"
        sx={{ cursor: "pointer", color: "accent.main", py: 1.5 }}
      >
        Compare two movies
      </Box>
      {movies.length > 2 && (
        <Box sx={{ display: "flex", gap: 1, mb: 1 }}>
          {indices.map((index, slot) => (
            <Box
              key={slot}
              component="select"
              aria-label={slot === 0 ? "First movie" : "Second movie"}
              value={index}
              onChange={(event) => {
                const next = [...indices];
                next[slot] = Number(event.target.value);
                setIndices(next);
              }}
              sx={{
                flex: 1,
                minWidth: 0,
                p: 1,
                font: "inherit",
                color: "text.primary",
                bgcolor: "surface.card",
                border: "1px solid",
                borderColor: "line.control",
                borderRadius: 1,
              }}
            >
              {movies.map((movie, i) => (
                <option
                  key={movie.id ?? movie.primaryTitle}
                  value={i}
                  disabled={i === indices[1 - slot]}
                >
                  {movie.primaryTitle} ({movie.startYear ?? "—"})
                </option>
              ))}
            </Box>
          ))}
        </Box>
      )}
      <Box
        component="table"
        aria-label="Movie comparison"
        aria-live="polite"
        sx={{
          width: "100%",
          tableLayout: "fixed",
          bgcolor: "surface.card",
          borderRadius: 1,
          fontVariantNumeric: "tabular-nums",
          textAlign: "center",
          "& th, & td": { p: 0.5, overflowWrap: "anywhere" },
          "& th:first-of-type": {
            width: 76,
            textAlign: "left",
            color: "text.secondary",
          },
        }}
      >
        <thead>
          <tr>
            <th scope="col">Movie</th>
            {pair.map((movie) => (
              <th key={movie.id ?? movie.primaryTitle} scope="col">
                {movie.primaryTitle}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Year</th>
            {pair.map((movie) => (
              <td key={movie.id ?? movie.primaryTitle}>
                {movie.startYear ?? "—"}
              </td>
            ))}
          </tr>
          <tr>
            <th scope="row">Runtime</th>
            {pair.map((movie) => (
              <td key={movie.id ?? movie.primaryTitle}>
                {movie.runtimeMinutes != null
                  ? `${movie.runtimeMinutes} min`
                  : "—"}
              </td>
            ))}
          </tr>
          <tr>
            <th scope="row">IMDb</th>
            {pair.map((movie) => (
              <td key={movie.id ?? movie.primaryTitle}>
                {movie.imdbRating?.toFixed(1) ?? "—"}
              </td>
            ))}
          </tr>
        </tbody>
      </Box>
    </Box>
  );
};

export default SearchComparison;
