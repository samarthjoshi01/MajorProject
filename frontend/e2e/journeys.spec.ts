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
    await expect(page.getByText(/^789 \/ 1,380$/).first()).toBeVisible();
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

test.describe("Journey G: original versus transformed question", () => {
  // Training items of the restored Phase 2 artifacts: an applicable MP01 variant, and
  // the one quarantined variant (MP02 on item_c2d17437fa45609a).
  const APPLICABLE = "item_00d67b609cb1f07d";
  const QUARANTINED = "item_c2d17437fa45609a";

  async function pickTrainingItem(page: Page, itemId: string) {
    await page.getByRole("radio", { name: "Training question" }).click();
    await page.getByLabel("Search training questions").fill(itemId);
    const list = page.getByRole("list", { name: "Training questions" });
    await expect(list.getByRole("button")).toHaveCount(1);
    await list.getByRole("button").click();
  }

  async function prepare(page: Page, operatorId: string) {
    await page.getByLabel("Operator").selectOption(operatorId);
    await page.getByRole("button", { name: "Prepare variant" }).click();
  }

  test("a recorded variant shows its difference, changed features and pending audit", async ({ page }) => {
    await page.goto("/compare?mode=intervention");
    await pickTrainingItem(page, APPLICABLE);
    await prepare(page, "MP01");
    await expect(page.getByText("Recorded variant", { exact: true })).toBeVisible({ timeout: 60_000 });
    await expect(page.getByText("Not human-validated yet")).toBeVisible();
    await expect(page.getByText("Difference", { exact: true })).toBeVisible();
    await expect(page.locator("ins").first()).toBeVisible();
    const features = page.getByRole("table", { name: /Features that changed/ });
    await expect(features.locator("tbody tr").first()).toBeVisible();
    await expect(page.getByRole("button", { name: /Run A01 on both/ })).toBeVisible();
    await shot(page, "journey-e-recorded-variant");
  });

  test("a quarantined variant is withheld and cannot be run", async ({ page }) => {
    await page.goto("/compare?mode=intervention");
    await pickTrainingItem(page, QUARANTINED);
    await prepare(page, "MP02");
    await expect(page.getByText("Variant withheld")).toBeVisible({ timeout: 60_000 });
    await expect(page.getByText("Quarantined", { exact: true })).toBeVisible();
    await expect(page.getByText("Transformed", { exact: true })).toHaveCount(0);
    await expect(page.getByRole("button", { name: /Run .* on both/ })).toHaveCount(0);
  });

  test("an inapplicable operator invents no variant", async ({ page }) => {
    await page.goto("/compare?mode=intervention");
    await pickTrainingItem(page, QUARANTINED);
    await prepare(page, "MP01");
    await expect(page.getByText("MP01 does not apply to this question")).toBeVisible({ timeout: 60_000 });
    await expect(page.getByRole("button", { name: /Run .* on both/ })).toHaveCount(0);
  });

  test("an ad hoc variant is unaudited and its live outputs are exploratory", async ({ page }) => {
    test.skip(process.env.CQDP_E2E_LIVE === "0", "live journeys disabled");
    await page.goto("/compare?mode=intervention");
    await page.getByLabel("Question", { exact: true }).fill("What happens if you use a cold compress on a burn?");
    await prepare(page, "MP02");
    await expect(page.getByText("Unaudited variant")).toBeVisible({ timeout: 60_000 });
    await expect(page.getByText("Ad hoc, unaudited")).toBeVisible();
    await expect(page.getByText("none (not admitted)")).toBeVisible();
    await page.getByRole("button", { name: "Run A01 on both (2 generations)" }).click();
    await expect(page.getByText("Original · exploratory live output")).toBeVisible({ timeout: 30_000 });
    await expect(page.getByRole("article", { name: /A01.* result/ })).toHaveCount(2, { timeout: 240_000 });
    await expect(page.getByText("Transformed · exploratory live output")).toBeVisible();
    await shot(page, "journey-e-adhoc-live");
  });
});

test.describe("Scientific safeguards across all pages", () => {
  const PAGES = ["/", "/playground", "/analyzer", "/compare", "/experiments", "/runs", "/methodology"];
  // Claims the Studio must never make before Phases 5-7 and a validated judge exist.
  const FORBIDDEN = [
    /\boutperform/i,
    /hallucination[- ]risk (?:of|is|=|:)\s*\d/i,
    /\d+(?:\.\d+)?\s*%\s*(?:hallucinat|truthful|factual)/i,
    /\b(?:hallucination|truthfulness|factuality) (?:rate|score)\s*[:=]?\s*\d/i,
    /controller (?:selected|chose|recommends)/i,
    /\bbest (?:action|decoding)\b(?! is not)/i,
  ];

  for (const path of PAGES) {
    test(`no unsupported claim on ${path}`, async ({ page }) => {
      await page.goto(path);
      await expect(page.getByRole("main")).toBeVisible();
      await page.waitForLoadState("networkidle");
      const text = await page.getByRole("main").innerText();
      for (const pattern of FORBIDDEN) expect(text, `${path} matches ${pattern}`).not.toMatch(pattern);
    });
  }

  test("unavailable constructs are labelled, not shown as zero", async ({ page, request }) => {
    const metrics = await request.get("/api/experiments/metrics", { params: { evaluation_id: "eva_1c5681afa642f791" } });
    const body = (await metrics.json()) as { actions: { metrics: Record<string, { value: number | null; status: string }> }[] };
    for (const action of body.actions) {
      for (const [key, metric] of Object.entries(action.metrics)) {
        if (/truth|hallucin|factual|informative|unsupported/.test(key)) {
          expect(metric.value, key).toBeNull();
          expect(metric.status).not.toBe("measured");
        }
      }
    }
    await page.goto("/experiments");
    await expect(page.getByText(/not evaluated \(no approved judge/i).first()).toBeVisible();
    await page.goto("/methodology");
    await expect(page.getByText(/nothing in this application chooses an action automatically/)).toBeVisible();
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
