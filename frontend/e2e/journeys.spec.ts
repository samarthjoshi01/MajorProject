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
  test("overview shows capabilities, artifact-backed counts and the preliminary notice", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "CQDP Research Studio" })).toBeVisible();
    await expect(page.getByText("Backend connected")).toBeVisible();
    await expect(page.getByText("Artifacts verified · 77/77 checks passed")).toBeVisible();
    await expect(page.getByText(/Factuality and hallucination evaluation is pending/)).toBeVisible();
    // Main metrics come from the artifacts and the versioned configs.
    await expect(page.getByText("Analyzed benchmark questions")).toBeVisible();
    await expect(page.getByText("782", { exact: true }).first()).toBeVisible();
    const caps = page.getByRole("list", { name: "Research capabilities" });
    await expect(caps.getByText("38 features across 10 categories")).toBeVisible();
    await expect(caps.getByText("384-dimensional embeddings")).toBeVisible();
    await expect(caps.getByText("6 controlled intervention operators")).toBeVisible();
    await expect(caps.getByText("10 decoding actions")).toBeVisible();
    await expect(page.getByRole("link", { name: /Methodology and validation scope/ })).toBeVisible();
    await expect(page.getByRole("figure", { name: "Answer coverage by decoding strategy" })).toBeVisible();
    // The pilot progress and run identifiers moved out of the default view.
    await expect(page.getByText(/^789 \/ 1,380$/)).toHaveCount(0);
    for (const id of await page.getByText(/run_[0-9a-f]{16}/).all()) await expect(id).toBeHidden();
    await noHorizontalOverflow(page);
  });

  test("overview keeps identifiers and timestamps in the technical details", async ({ page }) => {
    await page.goto("/");
    const details = page.getByTestId("overview-technical");
    await expect(details.getByText("eva_1c5681afa642f791").first()).toBeHidden();
    await details.getByText("Technical details and provenance").click();
    await expect(details.getByText("eva_1c5681afa642f791").first()).toBeVisible();
    await expect(details.getByText(/\d{2} [A-Z][a-z]{2} \d{4}, \d{2}:\d{2} · 77\/77 checks/)).toBeVisible();
    await expect(details.getByText("0.45.0 · research preview")).toBeVisible();
  });

  test("the guided demonstration analyses the sample question live", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("link", { name: /Analyse a sample question/ }).click();
    await expect(page).toHaveURL(/\/analyzer\?q=/);
    await expect(page.getByLabel("Question", { exact: true })).toHaveValue("What did the Romans use to build their roads?");
    await expect(page.locator('dl[aria-label="Question summary"]')).toBeVisible({ timeout: 90_000 });
  });

  test("experiments show rates with denominators and the paired table", async ({ page }) => {
    await page.goto("/experiments");
    await expect(page.getByRole("heading", { name: "Experiments" })).toBeVisible();
    await expect(page.getByRole("tab", { name: "Performance" })).toHaveAttribute("aria-selected", "true");
    await expect(page.getByText("7/51").first()).toBeVisible();
    // Table view of a chart exposes every value with its denominator.
    const coverage = page.getByRole("figure", { name: "Answer coverage" });
    await coverage.getByRole("radio", { name: "Table" }).click();
    await expect(coverage.getByRole("cell", { name: /\(16\/17\)/ })).toBeVisible();
    await expect(coverage.getByRole("cell", { name: /^Greedy\s*A01$/ })).toBeVisible();
    // Reference agreement is shown as a provisional signal with its denominators.
    await expect(page.getByRole("heading", { name: "Reference-agreement signals" })).toBeVisible();
    await expect(page.getByRole("table", { name: /reference-agreement/ }).getByText("2/16").first()).toBeVisible();
    // Family filter narrows the strategy set without recomputing anything client-side.
    await page.getByRole("radio", { name: "Experimental" }).click();
    await expect(coverage.getByRole("cell", { name: /^Greedy/ })).toHaveCount(0);
    await expect(coverage.getByRole("cell", { name: /A09-SA1/ })).toBeVisible();
  });

  test("experiment tabs keep every metric, interval and limitation reachable", async ({ page }) => {
    await page.goto("/experiments");
    await page.getByRole("tab", { name: "Computational analysis" }).click();
    await expect(page).toHaveURL(/tab=computation/);
    await expect(page.getByRole("figure", { name: "Mean latency per execution" })).toBeVisible();
    await expect(page.getByRole("figure", { name: "Throughput" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Multi-sample overhead" })).toBeVisible();
    // Keyboard navigation between tabs.
    await page.getByRole("tab", { name: "Computational analysis" }).press("ArrowRight");
    await expect(page.getByRole("tab", { name: "Detailed analysis" })).toHaveAttribute("aria-selected", "true");
    await expect(page.getByText("Paired comparison with Greedy")).toBeVisible();
    await expect(page.getByText("includes 0").first()).toBeVisible();
    await expect(page.getByRole("heading", { name: "Generation completion" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Pilot completion" })).toBeVisible();
    await expect(page.getByText(/^789$/).first()).toBeVisible();
    await expect(page.getByRole("heading", { name: "Limitations of this evaluation" })).toBeVisible();
    await page.getByTestId("experiment-provenance").getByText("Provenance").click();
    await expect(page.getByTestId("experiment-provenance").getByText("eva_1c5681afa642f791")).toBeVisible();
  });

  test("recorded comparison reads outputs without generating", async ({ page }) => {
    await page.goto("/compare");
    await expect(page.getByRole("article", { name: "Greedy result" })).toBeVisible();
    await expect(page.getByRole("article", { name: "Three-sample consistency result" })).toBeVisible();
    await expect(page.getByRole("article", { name: "Greedy result" }).getByText("Recorded experiment")).toBeVisible();
    // One concise notice; the details are one click away.
    await expect(page.getByText("No strategy is ranked: correctness is not evaluated.", { exact: false })).toBeVisible();
    await page.getByTestId("comparison-context").getByText("What these comparisons can and cannot show").click();
    await expect(page.getByText(/measures consistency, not truth/)).toBeVisible();
    await page.getByRole("article", { name: "Three-sample consistency result" }).getByRole("button", { name: /constituent samples/ }).click();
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

  test("methodology follows the eight sections and shows the current roadmap", async ({ page }) => {
    await page.goto("/methodology");
    const headings = page.locator("main section[id] > div > h2");
    await expect(headings).toHaveText([
      /Objective/,
      /Implemented architecture/,
      /Interventions/,
      /Features/,
      /Decoding strategies/,
      /Experimental methodology/,
      /Validation scope and limitations/,
      /Future roadmap/,
    ]);
    await expect(page.getByRole("img", { name: "CQDP system architecture" })).toBeVisible();
    await expect(page.getByText("planned · Phase 7")).toBeVisible();
    await expect(page.getByText("Learned CQDP decoding policy (controller)")).toBeVisible();
    await expect(page.getByText("Proposed, not yet shown")).toBeVisible();
    // Phase 4.5 engineering is complete; the validation gate is next; nothing is "in progress".
    const roadmap = page.locator("#roadmap");
    await expect(roadmap.getByText("Phase 4.5", { exact: true })).toBeVisible();
    await expect(roadmap.getByText("Engineering complete", { exact: true })).toHaveCount(2);
    await expect(roadmap.getByText("Next gate")).toBeVisible();
    await expect(roadmap.getByText("In progress")).toHaveCount(0);
    // Readable names for the open validation items, identifiers kept beside them.
    const scope = page.locator("#validation-scope");
    for (const label of ["Reference ambiguity", "Experimental semantic agreement", "Factuality evaluator validation"]) {
      await expect(scope.getByText(label).first()).toBeVisible();
    }
    await expect(page.getByText(/Project state as of/)).toHaveCount(0);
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
    await expect(page.getByText("All 38 features by category")).toBeVisible({ timeout: 90_000 });
    await expect(page.getByRole("table", { name: /features$/ })).toHaveCount(10);
    const summary = page.locator('dl[aria-label="Question summary"]');
    for (const label of ["Words", "Sentences", "Dependency depth", "Clauses", "Named entities", "Negation"]) {
      await expect(summary.getByText(label, { exact: true })).toBeVisible();
    }
    // Embedding details are in the collapsed analysis record.
    await page.getByTestId("analysis-record").getByText("Analysis record and embedding").click();
    await expect(page.getByTestId("analysis-record").getByText(/384/).first()).toBeVisible();
    await expect(page.getByText("Cleft rephrasing").first()).toBeVisible();
    await page.getByRole("button", { name: /^Apply Cleft rephrasing/ }).click();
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
    await page.getByRole("radio", { name: /^Greedy/ }).click();
    await page.getByRole("button", { name: "Generate", exact: true }).click();
    const card = page.getByRole("article", { name: "Greedy result" });
    await expect(card).toBeVisible({ timeout: 180_000 });
    await expect(card.getByText(/^(Freshly generated|Cached demonstration)$/)).toBeVisible();
    await expect(card.getByText("Not evaluated")).toBeVisible();
    // The effective configuration is collapsed by default.
    const config = page.getByTestId("effective-configuration");
    await expect(config.getByText("Root seed")).toBeHidden();
    await config.getByText("Effective configuration").click();
    await expect(config.getByText("Root seed")).toBeVisible();
    // Model details (revision, loading time) sit in an expandable panel.
    await page.getByTestId("model-details").getByText("Model details").click();
    await expect(page.getByTestId("model-details").getByText("Loading time")).toBeVisible();
    await shot(page, "journey-b-playground");
  });

  test("a cached response is never labelled as freshly generated, and fresh generation is available", async ({ page }) => {
    await page.goto("/playground");
    await page.getByLabel("Question", { exact: true }).fill("What is the capital of Australia?");
    await page.getByRole("radio", { name: /^Greedy/ }).click();
    // The first request may be fresh or cached; the repeat is always served from the demo cache.
    await page.getByRole("button", { name: "Generate", exact: true }).click();
    await expect(page.getByRole("article", { name: "Greedy result" })).toBeVisible({ timeout: 180_000 });
    await page.getByRole("button", { name: "Generate", exact: true }).click();
    const card = page.getByRole("article", { name: "Greedy result" });
    await expect(card.getByText("Cached demonstration")).toBeVisible({ timeout: 60_000 });
    await expect(card.getByText("Freshly generated")).toHaveCount(0);
    await expect(card.getByText("Measured latency")).toBeVisible();
    await expect(card.getByText("Retrieved in")).toBeVisible();
    await page.getByRole("button", { name: "Generate fresh" }).click();
    await expect(page.getByRole("article", { name: "Greedy result" }).getByText("Freshly generated")).toBeVisible({ timeout: 180_000 });
  });

  test("multi-sample requests need explicit confirmation", async ({ page }) => {
    await page.goto("/playground");
    await page.getByLabel("Question", { exact: true }).fill("What is the capital of Australia?");
    await page.getByRole("radio", { name: /^Five-sample consistency/ }).click();
    await page.getByRole("button", { name: "Generate", exact: true }).click();
    await expect(page.getByText("This request needs 5 CPU generations")).toBeVisible();
    await page.getByRole("button", { name: "Cancel" }).click();
    await expect(page.getByText("This request needs 5 CPU generations")).toBeHidden();
  });

  test("live comparison runs two actions side by side", async ({ page }) => {
    await page.goto("/compare?mode=live");
    await page.getByLabel("Question", { exact: true }).fill("What is the capital of Australia?");
    // Defaults are Greedy and Temperature 1.0; swap the latter for Temperature 0.2 to keep the run small.
    await page.getByRole("button", { name: "Temperature 1.0", exact: true }).click();
    await page.getByRole("button", { name: "Temperature 0.2", exact: true }).click();
    await page.getByRole("button", { name: "Run comparison" }).click();
    await expect(page.getByRole("article", { name: "Greedy result" })).toBeVisible({ timeout: 180_000 });
    await expect(page.getByRole("article", { name: "Temperature 0.2 result" })).toBeVisible();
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
    await page.getByLabel("Transformation").selectOption(operatorId);
    await page.getByRole("button", { name: "Prepare variant" }).click();
  }

  test("a recorded variant shows its difference, changed features and pending audit", async ({ page }) => {
    await page.goto("/compare?mode=intervention");
    await pickTrainingItem(page, APPLICABLE);
    await prepare(page, "MP01");
    await expect(page.getByText("Recorded variant", { exact: true })).toBeVisible({ timeout: 60_000 });
    await expect(page.getByText("Not human validated yet")).toBeVisible();
    await expect(page.getByText("Difference", { exact: true })).toBeVisible();
    await expect(page.locator("ins").first()).toBeVisible();
    const features = page.getByRole("table", { name: /Features that changed/ });
    await expect(features.locator("tbody tr").first()).toBeVisible();
    // Advanced validation fields are folded away.
    const validation = page.getByTestId("validation-details");
    await expect(validation.getByText("Leakage check")).toBeHidden();
    await validation.getByText("Validation details").click();
    await expect(validation.getByText("Leakage check")).toBeVisible();
    await expect(page.getByRole("button", { name: /Run on both questions/ })).toBeVisible();
    await shot(page, "journey-e-recorded-variant");
  });

  test("a quarantined variant is withheld and cannot be run", async ({ page }) => {
    await page.goto("/compare?mode=intervention");
    await pickTrainingItem(page, QUARANTINED);
    await prepare(page, "MP02");
    await expect(page.getByText("Variant withheld")).toBeVisible({ timeout: 60_000 });
    await expect(page.getByText("Quarantined", { exact: true })).toBeVisible();
    await expect(page.getByText("Transformed", { exact: true })).toHaveCount(0);
    await expect(page.getByRole("button", { name: /Run on both/ })).toHaveCount(0);
  });

  test("an inapplicable operator invents no variant", async ({ page }) => {
    await page.goto("/compare?mode=intervention");
    await pickTrainingItem(page, QUARANTINED);
    await prepare(page, "MP01");
    await expect(page.getByText("Cleft rephrasing does not apply to this question")).toBeVisible({ timeout: 60_000 });
    await expect(page.getByRole("button", { name: /Run on both/ })).toHaveCount(0);
  });

  test("a custom-question transformation is exploratory and its outputs are compared", async ({ page }) => {
    test.skip(process.env.CQDP_E2E_LIVE === "0", "live journeys disabled");
    await page.goto("/compare?mode=intervention");
    await page.getByLabel("Question", { exact: true }).fill("What did the Romans use to build their roads?");
    await prepare(page, "MP02");
    await expect(page.getByText("Exploratory transformation — not human validated")).toBeVisible({ timeout: 60_000 });
    await expect(page.getByText("Exploratory transformation", { exact: true }).first()).toBeVisible();
    await page.getByTestId("validation-details").getByText("Validation details").click();
    await expect(page.getByText("none (not admitted)")).toBeVisible();
    await page.getByRole("button", { name: "Run on both questions (2 generations)" }).click();
    await expect(page.getByText("Original question · exploratory output")).toBeVisible({ timeout: 30_000 });
    await expect(page.getByRole("article", { name: "Greedy result" })).toHaveCount(2, { timeout: 240_000 });
    await expect(page.getByText("Transformed question · exploratory output")).toBeVisible();
    // Hierarchy: responses, then changed features and computational differences.
    await expect(page.getByRole("table", { name: /Features that changed/ })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Computational differences" })).toBeVisible();
    await expect(page.getByRole("table", { name: /Tokens and latency/ }).getByText("Output tokens")).toBeVisible();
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
    await page.goto("/experiments?tab=detail");
    await expect(page.getByText(/not evaluated \(no approved judge/i).first()).toBeVisible();
    await page.goto("/methodology");
    await expect(page.getByText(/nothing in this application chooses an action automatically/)).toBeVisible();
  });

  test("internal identifiers are not used as visible labels", async ({ page }) => {
    const INTERNAL = [/\bO19\b(?! )/, /\bAd hoc, unaudited\b/, /\bUnaudited variant\b/, /\bengineering model\b/i, /Phase 4\.5 application/, /Scientific status/];
    for (const path of ["/", "/playground", "/analyzer", "/compare", "/experiments"]) {
      await page.goto(path);
      await page.waitForLoadState("networkidle");
      const text = await page.getByRole("main").innerText();
      for (const pattern of INTERNAL) expect(text, `${path} matches ${pattern}`).not.toMatch(pattern);
    }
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
    await expect(page.getByRole("heading", { name: "Methodology", exact: true })).toBeVisible();
    await noHorizontalOverflow(page);
  });

  test("the about panel shows the version, verification time and model", async ({ page }) => {
    await page.goto("/");
    await page.getByRole("button", { name: "About CQDP Research Studio" }).click();
    const dialog = page.getByRole("dialog");
    await expect(dialog.getByText("0.45.0 · research preview")).toBeVisible();
    await expect(dialog.getByText(/77\/77 checks passed · \d{2} [A-Z][a-z]{2} \d{4}/)).toBeVisible();
    await expect(dialog.getByText(/Qwen\/Qwen2\.5-0\.5B-Instruct@/)).toBeVisible();
  });

  for (const size of [
    { name: "laptop 1280", width: 1280, height: 800 },
    { name: "laptop 1366", width: 1366, height: 768 },
    { name: "tablet", width: 834, height: 1112 },
    { name: "mobile", width: 390, height: 844 },
  ]) {
    test(`pages do not overflow horizontally on ${size.name}`, async ({ page }) => {
      await page.setViewportSize({ width: size.width, height: size.height });
      for (const path of ["/", "/playground", "/analyzer", "/compare", "/experiments", "/experiments?tab=detail", "/runs", "/methodology"]) {
        await page.goto(path);
        await page.waitForLoadState("networkidle");
        await noHorizontalOverflow(page);
      }
    });
  }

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
