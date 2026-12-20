import { test as base } from "@playwright/test";
import { writeFile } from "node:fs/promises";

export { expect, type Page } from "@playwright/test";

export const test = base.extend({
  page: async ({ page }, runTest, info) => {
    const errors: string[] = [];
    const requests: string[] = [];
    const consoleErrors: string[] = [];
    const location = (url: string) => new URL(url).pathname;

    // CI has no live voice provider. Voice journeys register their own model list.
    await page.route("**/concierge-api/v1/voice/models", (route) =>
      route.fulfill({ json: { models: [] } }),
    );

    page.on("pageerror", (error) =>
      errors.push(error.name + ": " + error.message),
    );
    page.on("console", (message) => {
      if (message.type() !== "error") return;
      // HTTP failures are handled by response, including deliberate anonymous 401s.
      if (
        message
          .text()
          .startsWith(
            "Failed to load resource: the server responded with a status of ",
          )
      )
        return;
      consoleErrors.push(message.text().slice(0, 500));
    });
    page.on("response", (response) => {
      if (response.status() >= 500) {
        requests.push(response.status() + " " + location(response.url()));
      }
    });
    page.on("requestfailed", (request) => {
      const reason = request.failure()?.errorText;
      if (reason !== "net::ERR_ABORTED") {
        requests.push((reason ?? "failed") + " " + location(request.url()));
      }
    });

    await runTest(page);
    const issues = [...errors, ...consoleErrors, ...requests];
    if (process.env.ADE_BROWSER_PORT || issues.length) {
      const path = info.outputPath("diagnostics.json");
      await writeFile(
        path,
        JSON.stringify(
          {
            project: info.project.name,
            status: info.status,
            title: info.title,
            errors,
            consoleErrors,
            requests,
          },
          null,
          2,
        ),
      );
      if (issues.length)
        await info.attach("Browser diagnostics", {
          path,
          contentType: "application/json",
        });
    }
    // Some journeys intentionally inject server errors. Strict mode is opt-in.
    if (process.env.ADE_STRICT_BROWSER === "1" && issues.length) {
      throw new Error(issues.slice(0, 5).join("\n"));
    }
  },
});
