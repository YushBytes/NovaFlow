import { API_URL, expect, expectNoAxeViolations, test } from "./fixtures";

// MOCKED: only the page. The live demo itself, with the real model, is checked
// by scripts/guest_demo_check.py.
const OFFER = {
  enabled: true,
  minutes: 120,
  max_upload_bytes: 31457280,
  max_video_seconds: 15,
  analyses: 3,
  corrections: 3,
  policies: [
    { id: "a", name: "Sample advert rules", summary: "For the sample.", rules: ["No Zestra"] },
    { id: "b", name: "Restricted products", summary: "Alcohol.", rules: ["No alcohol"] },
  ],
};

for (const enabled of [true, false]) {
  test(`the live demo page is usable when the demo is ${enabled ? "on" : "off"}`, async ({
    page,
  }) => {
    await page.route(`${API_URL}/auth/guest`, (route) =>
      route.fulfill({
        json: { ...OFFER, enabled },
        headers: {
          "Access-Control-Allow-Origin": route.request().headers().origin ?? "",
          "Access-Control-Allow-Credentials": "true",
        },
      }),
    );
    await page.goto("/");
    await page.getByRole("link", { name: "Use your own clip" }).click();
    await expect(page).toHaveURL(/\/demo$/);
    const start = page.getByRole("button", { name: "Start the live demo" });
    if (enabled) {
      await page.getByRole("radio", { name: /Restricted products/ }).check();
      await expect(start).toBeEnabled();
    } else {
      await expect(page.getByText("The live demo is not running here.")).toBeVisible();
      await expect(start).toHaveCount(0);
    }
    await expectNoAxeViolations(page);
  });
}
