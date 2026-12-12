import { expect, test, type Page } from "@playwright/test";

/** Optional evidence screenshots for the visual review (set CQDP_E2E_SHOTS to a folder). */
async function shot(page: Page, name: string) {
  const dir = process.env.CQDP_E2E_SHOTS;
  if (dir) await page.screenshot({ path: `${dir}/${name}.png`, fullPage: true });
}

async function noHorizontalOverflow(page: Page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(0);
}

test.describe("Journey A: recorded research results", () => {
  test("overview shows artifact-backed counts and unevaluated factuality", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Research overview" })).toBeVisible();
    await expect(page.getByText("Backend connected")).toBeVisible();
    await expect(page.getByText("12 smoke + 5 further pilot")).toBeVisible();
    await expect(page.getByText("789/1,380").first()).toBeVisible();
    await expect(page.getByText("Not evaluated").first()).toBeVisible();
    await expect(page.getByRole("figure", { name: "Answer coverage by action" })).toBeVisible();
    await noHorizontalOverflow(page);
  });

  test("experiments show rates with denominators and the paired table", async ({ page }) => {
    await page.goto("/experiments");
    await expect(page.getByRole("heading", { name: "Experiments" })).toBeVisible();
    await expect(page.getByText("Paired comparison with A01")).toBeVisible();
    await expect(page.getByText("7/51").first()).toBeVisible();
    // Table view of a chart exposes every value with its denominator.
    const coverage = page.getByRole("figure", { name: "Answer coverage" });
    await coverage.getByRole("radio", { name: "Table" }).click();
    await expect(coverage.getByRole("cell", { name: /\(16\/17\)/ })).toBeVisible();
    // Family filter narrows the action set without recomputing anything client-side.
    await page.getByRole("radio", { name: "Experimental" }).click();
    await expect(coverage.getByRole("cell", { name: "A01" })).toHaveCount(0);
    await expect(coverage.getByRole("cell", { name: "A09-SA1" })).toBeVisible();
  });

  test("recorded comparison reads outputs without generating", async ({ page }) => {
    await page.goto("/compare");
    await expect(page.getByRole("article", { name: "A01 result" })).toBeVisible();
    await expect(page.getByRole("article", { name: "A09 result" })).toBeVisible();
    await expect(page.getByRole("article", { name: "A01 result" }).getByText("Recorded")).toBeVisible();
    await page.getByRole("article", { name: "A09 result" }).getByRole("button", { name: /constituent samples/ }).click();
    await expect(page.getByText("s2").first()).toBeVisible();
    await shot(page, "journey-a-recorded-comparison");
  });
});

test.describe("Journey E: transparency", () => {
  test("run explorer opens a record with configuration and provenance", async ({ page }) => {
    await page.goto("/runs");
    await expect(page.getByText(/782\s+records/).first()).toBeVisible();
    await page.getByRole("button", { name: /^Open gen_/ }).first().click();
    const drawer = page.getByRole("dialog");
    await expect(drawer.getByRole("heading", { name: "Effective configuration" })).toBeVisible();
    await expect(drawer.getByRole("heading", { name: "Model and tokenizer" })).toBeVisible();
    await expect(drawer.getByText("Not evaluated").first()).toBeVisible();
    await shot(page, "journey-e-record-drawer");
    await page.keyboard.press("Escape");
    await expect(drawer).toBeHidden();
    // Sorting is server-side and keyboard reachable.
    await page.getByRole("button", { name: "Latency" }).click();
    await expect(page.getByRole("columnheader", { name: "Latency" })).toHaveAttribute("aria-sort", "ascending");
  });

  test("methodology marks the selector as planned and lists the roadmap", async ({ page }) => {
    await page.goto("/methodology");
    await expect(page.getByRole("img", { name: "CQDP system architecture" })).toBeVisible();
    await expect(page.getByText("planned · Phase 7")).toBeVisible();
    await expect(page.getByText("Learned CQDP decoding policy (controller)")).toBeVisible();
    await expect(page.getByText("Proposed contributions (unproven)")).toBeVisible();
  });
});

test.describe("Journey C: query analysis", () => {
  test("analyses a training question and explores an intervention", async ({ page }) => {
    await page.goto("/analyzer");
    await page.getByRole("radio", { name: "Training question" }).click();
    await page.getByLabel("Search training questions").fill("Baker Street");
    const pick = page.getByRole("list", { name: "Training questions" }).getByRole("button", { name: /Baker Street/ });
    await expect(page.getByRole("list", { name: "Training questions" }).getByRole("button")).toHaveCount(1);
    await pick.click();
    await expect(page.getByLabel("Question", { exact: true })).toHaveValue(/Baker Street/);
    await page.getByRole("button", { name: "Analyze" }).click();
    await expect(page.getByText("Features by category")).toBeVisible({ timeout: 90_000 });
    await expect(page.getByRole("table", { name: /features$/ })).toHaveCount(10);
    await expect(page.getByText(/384/).first()).toBeVisible();
    await page.getByRole("button", { name: /^Apply MP01/ }).click();
    await expect(page.getByText(/Recorded variant|does not apply|Variant withheld/).first()).toBeVisible({ timeout: 60_000 });
    await shot(page, "journey-c-analyzer");
  });

  test("rejects an over-long question before sending it", async ({ page }) => {
    await page.goto("/analyzer");
    await page.getByLabel("Question", { exact: true }).fill("x".repeat(501));
    await expect(page.getByText(/longer than the 500-character limit/)).toBeVisible();
    await expect(page.getByRole("button", { name: "Analyze" })).toBeDisabled();
  });
});

test.describe("Journeys B and D: live inference (real engineering model)", () => {
  test.skip(process.env.CQDP_E2E_LIVE === "0", "live journeys disabled");

  test("playground generates one answer with real measurements", async ({ page }) => {
    await page.goto("/playground");
    await page.getByLabel("Question", { exact: true }).fill("What is the capital of Australia?");
    await page.getByRole("radio", { name: /^A01/ }).click();
    await page.getByRole("button", { name: "Generate" }).click();
    const card = page.getByRole("article", { name: /A01.* result/ });
    await expect(card).toBeVisible({ timeout: 180_000 });
    await expect(card.getByText("Live")).toBeVisible();
    await expect(page.getByText("Effective configuration")).toBeVisible();
    await expect(card.getByText("Not evaluated")).toBeVisible();
    await shot(page, "journey-b-playground");
  });

  test("multi-sample requests need explicit confirmation", async ({ page }) => {
    await page.goto("/playground");
    await page.getByLabel("Question", { exact: true }).fill("What is the capital of Australia?");
    await page.getByRole("radio", { name: /^A10/ }).click();
    await page.getByRole("button", { name: "Generate" }).click();
    await expect(page.getByText("This request needs 5 CPU generations")).toBeVisible();
    await page.getByRole("button", { name: "Cancel" }).click();
    await expect(page.getByText("This request needs 5 CPU generations")).toBeHidden();
  });

  test("live comparison runs two actions side by side", async ({ page }) => {
    await page.goto("/compare?mode=live");
    await page.getByLabel("Question", { exact: true }).fill("What is the capital of Australia?");
    // Defaults are A01 and A04; swap A04 for A02 to keep the run small.
    await page.getByRole("button", { name: "A04", exact: true }).click();
    await page.getByRole("button", { name: "A02", exact: true }).click();
    await page.getByRole("button", { name: "Run comparison" }).click();
    await expect(page.getByRole("article", { name: "A01 result" })).toBeVisible({ timeout: 180_000 });
    await expect(page.getByRole("article", { name: "A02 result" })).toBeVisible();
    await shot(page, "journey-d-live-comparison");
  });
});

test.describe("Journey F: shell, theme and navigation", () => {
  test("theme persists and navigation works on mobile", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "Switch to dark theme" }).click();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await page.reload();
    await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
    await page.getByRole("button", { name: "Switch to light theme" }).click();

    await page.setViewportSize({ width: 390, height: 844 });
    await page.getByRole("button", { name: "Open navigation" }).click();
    await page.getByRole("dialog").getByRole("link", { name: "Methodology" }).click();
    await expect(page.getByRole("heading", { name: "Methodology" })).toBeVisible();
    await noHorizontalOverflow(page);
  });

  test("unknown routes and unknown API paths fail clearly", async ({ page, request }) => {
    await page.goto("/does-not-exist");
    await expect(page.getByText(/not found/i).first()).toBeVisible();
    const api = await request.get("/api/does-not-exist");
    expect(api.status()).toBe(404);
    // Only the training partition is ever served, whatever the client asks for.
    const questions = await request.get("/api/questions", { params: { partition: "test", page_size: 100 } });
    expect(questions.ok()).toBeTruthy();
    const body = (await questions.json()) as { items: { partition: string }[] };
    expect(body.items.every((q) => q.partition === "train")).toBeTruthy();
  });
});
