// Run against make product-serve, with frontend dependencies installed.
const { chromium } = require("../frontend/node_modules/playwright");
const assert = require("node:assert/strict");
async function check() {
  const browser = await chromium.launch({ channel: "chrome" });
  try {
    const ports = JSON.parse(
      require("node:child_process").execFileSync("python3", [
        "-c",
        'import tomllib,json; print(json.dumps(tomllib.load(open("popcorn-workspace.toml","rb"))["product"]["preview_ports"]))',
      ]),
    );
    for (const width of [390, 1366]) {
      for (const [index, port] of ports.entries()) {
        const page = await browser.newPage({
          viewport: { width, height: 890 },
        });
        page.setDefaultTimeout(3000);
        const errors = [];
        page.on("pageerror", (err) => errors.push(err.message));
        page.on("request", (r) => {
          if (new URL(r.url()).origin !== "http://127.0.0.1:" + port)
            errors.push(r.url());
        });
        await page.goto("http://127.0.0.1:" + port + "/");
        const buttons = page.locator("[data-pick]:visible");
        const click = (key) =>
          page.locator("[data-" + key + "]:visible").click();
        const titles = () =>
          buttons.evaluateAll((nodes) => nodes.map((e) => e.dataset.pick));
        const visible = async () => page.locator("body").innerText();
        assert.equal(await buttons.count(), [4, 3, 1][index]);
        assert.equal(
          await page.evaluate(() => document.documentElement.scrollWidth),
          width,
        );
        for (const [minutes, expected] of [
          [90, ["Komet", "Nordlicht", "After Sun", "Fernweh"]],
          [
            105,
            ["Komet", "Nordlicht", "After Sun", "Fernweh", "Solaris", "Echo"],
          ],
        ]) {
          await page.locator('[data-limit="' + minutes + '"]').click();
          const seen = new Set(await titles());
          if (index > 0)
            for (let i = 1; i < (index === 1 ? 2 : expected.length); i++) {
              await click("more");
              for (const t of await titles()) seen.add(t);
            }
          assert.deepEqual([...seen].sort(), expected.sort());
          const name = (await titles())[0];
          await buttons.first().press("Enter");
          assert.ok((await visible()).includes(name));
          await click("reset");
        }
        await page.locator('[data-limit="60"]').click();
        assert.equal(await buttons.count(), 0);
        await click("discover");
        assert.ok((await visible()).includes("Meteor"));
        await click("reset");
        assert.equal(await buttons.count(), 0);
        assert.deepEqual(errors, []);
        console.log("OK", port, width);
        await page.close();
      }
    }
  } finally {
    await browser.close();
  }
}
check().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
