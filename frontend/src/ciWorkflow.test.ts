import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { describe, expect, test } from "vitest";

const srcRoot = path.dirname(fileURLToPath(import.meta.url));
const repositoryRoot = path.resolve(srcRoot, "..", "..");

describe("CI workflow configuration", () => {
  const e2eWorkflow = (): string =>
    readFileSync(
      path.join(repositoryRoot, ".github", "workflows", "e2e.yaml"),
      "utf8",
    );
  const continuousIntegrationWorkflow = (): string =>
    readFileSync(
      path.join(
        repositoryRoot,
        ".github",
        "workflows",
        "continuous-integration.yaml",
      ),
      "utf8",
    );

  test("frontend CI generates its client before linting, testing, and building", () => {
    const workflow = continuousIntegrationWorkflow();
    const generateClient = workflow.indexOf("run: yarn run build:moviesGen");
    const lint = workflow.indexOf("run: yarn lint");
    const testFrontend = workflow.indexOf("run: yarn test");
    const build = workflow.indexOf("run: yarn build");

    expect(generateClient).toBeGreaterThan(-1);
    expect(lint).toBeGreaterThan(generateClient);
    expect(testFrontend).toBeGreaterThan(lint);
    expect(build).toBeGreaterThan(testFrontend);
  });

  test("E2E starts the isolated stack and seeds it before the browser suite", () => {
    const workflow = e2eWorkflow();
    const start = workflow.indexOf("make isolated-up");
    const backend = workflow.indexOf("make isolated-e2e-backend");
    const ready = workflow.indexOf("/actuator/health/readiness");
    const seed = workflow.indexOf("make isolated-seed");
    const suite = workflow.search(/^ +run: make isolated-e2e$/m);
    expect(start).toBeGreaterThan(-1);
    expect(backend).toBeGreaterThan(start);
    expect(ready).toBeGreaterThan(backend);
    expect(seed).toBeGreaterThan(ready);
    expect(suite).toBeGreaterThan(seed);
    expect(workflow.indexOf("make isolated-stop")).toBeGreaterThan(suite);
  });

  test("manual and scheduled runs share the suite and retain only its summary", () => {
    const workflow = e2eWorkflow();
    expect(workflow).toContain("workflow_dispatch:");
    expect(workflow).toMatch(/schedule:\s+- cron:/);
    expect(workflow).toContain("inputs.project || 'all'");
    const uploads = workflow.split(/uses: actions\/upload-artifact@/).slice(1);
    expect(uploads).toHaveLength(1);
    expect(uploads[0]).toContain("path: ${{ runner.temp }}/e2e-summary.md");
    expect(uploads[0]).toContain("retention-days: 7");
    expect(continuousIntegrationWorkflow()).toContain(
      "yarn playwright test e2e/movie-search.spec.ts",
    );
  });

  test("bundled Chromium has a supported runner, browser cache and enough time", () => {
    const workflow = e2eWorkflow();

    const timeout = workflow.match(/timeout-minutes: (?<minutes>\d+)/)?.groups
      ?.minutes;
    const browserInstallStep = workflow.match(
      /- name: Install Playwright browser[\s\S]*?(?=\n {6}- name: )/,
    )?.[0];

    expect(workflow).toMatch(/frontend-e2e:\s+runs-on: ubuntu-24\.04\s/);
    expect(Number(timeout)).toBeGreaterThanOrEqual(45);
    expect(workflow).toContain("path: ~/.cache/ms-playwright");
    expect(workflow).toContain("${{ runner.os }}-playwright-");
    expect(browserInstallStep).toBeDefined();
    expect(browserInstallStep).toContain("yarn playwright install chromium");
    expect(browserInstallStep).not.toContain("--with-deps");
  });
});
