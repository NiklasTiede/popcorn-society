import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";
import { loadEnv, type Plugin } from "vite";
import { createSeoAssets } from "./src/shared/seo/metadata.js";

import { nightcrawler, itFollows } from "./movie-fixtures.js";

const backend = "http://localhost:" + (process.env.ADE_BACKEND_PORT ?? "8080");
const concierge =
  "http://localhost:" + (process.env.ADE_CONCIERGE_PORT ?? "8090");

const preview: Plugin = {
  name: "local-movie-fixtures",
  apply: "serve",
  configureServer(server) {
    server.middlewares.use("/concierge-api/v1/voice/models", (_req, res) => {
      res.setHeader("Content-Type", "application/json");
      res.end(JSON.stringify({ models: [] }));
    });
    server.middlewares.use("/api/v1", (req, res) => {
      const url = new URL(req.url ?? "/", "http://localhost");
      const movies = [nightcrawler, itFollows];
      res.setHeader("Content-Type", "application/json");
      if (url.pathname === "/auth/me") {
        res.statusCode = 401;
        res.end("{}");
        return;
      }
      if (url.pathname === "/search/movies") {
        const query = url.searchParams.get("query")?.toLowerCase() ?? "";
        const content = movies.filter((movie) =>
          movie.primaryTitle.toLowerCase().includes(query),
        );
        res.end(
          JSON.stringify({
            content,
            page: 0,
            size: 20,
            totalElements: content.length,
            totalPages: 1,
            last: true,
          }),
        );
        return;
      }
      if (url.pathname === "/recommendations/home-feed") {
        res.end(
          JSON.stringify({
            seed: "fixture",
            strategyVersion: "preview",
            featuredMovie: nightcrawler,
            featuredMovies: movies,
            sections: [],
            nextCursor: null,
            exhausted: true,
          }),
        );
        return;
      }
      if (url.pathname.endsWith("/comments")) {
        res.end(
          JSON.stringify({
            content: [],
            page: 0,
            size: 10,
            totalElements: 0,
            totalPages: 0,
            last: true,
          }),
        );
        return;
      }
      if (url.pathname.endsWith("/similar")) {
        res.end(JSON.stringify({ items: [] }));
        return;
      }
      const movie = movies.find(
        (item) => url.pathname === "/movies/" + item.id,
      );
      if (movie) {
        res.end(JSON.stringify(movie));
        return;
      }
      res.statusCode = 404;
      res.end("{}");
    });
  },
};

export default defineConfig(({ mode }) => ({
  plugins: [
    react({}),
    process.env.ADE_PREVIEW === "1" && preview,
    {
      name: "public-crawl-files",
      apply: "build",
      transformIndexHtml() {
        const env = loadEnv(mode, process.cwd(), "VITE_");
        const origin = env.VITE_SITE_URL || "http://localhost:3000";
        return [
          {
            tag: "meta",
            attrs: {
              property: "og:image",
              content: new URL("/brand/after-dark/og-image.png", origin).href,
            },
            injectTo: "head",
          },
        ];
      },
      generateBundle() {
        const env = loadEnv(mode, process.cwd(), "VITE_");
        const assets = createSeoAssets(
          env.VITE_SITE_URL || "http://localhost:3000",
        );
        for (const [fileName, source] of Object.entries(assets)) {
          this.emitFile({ type: "asset", fileName, source });
        }
      },
    },
  ],
  server: {
    port: Number(process.env.ADE_FRONTEND_PORT ?? 3000),
    strictPort: true,
    proxy: {
      "/api": {
        target: backend,
      },
      "/concierge-api": {
        target: concierge,
        ws: true,
        rewrite: (path) => path.replace(/^\/concierge-api/, ""),
      },
      "/oauth2": {
        target: backend,
      },
      "/login/oauth2": {
        target: backend,
      },
      "/webauthn": {
        target: backend,
      },
      "/login/webauthn": {
        target: backend,
      },
    },
  },
  build: {
    outDir: "build",
  },
  test: {
    environment: "jsdom",
    fsModuleCache: true,
    globals: true,
    pool: "vmThreads",
    setupFiles: [
      "./src/test/installWebStreamGlobals.ts",
      "./src/test/failOnUnexpectedConsole.ts",
      "./src/test/renderWithAppTheme.tsx",
    ],
    include: ["src/**/*.{test,spec}.{ts,tsx}"],
    exclude: ["e2e/**"],
  },
}));
