import { test, expect, type Page } from "@playwright/test";

/**
 * End-to-end smoke suite — drives the real GraphGenie UI through both demo
 * journeys against a live backend, mirroring backend/tests/demo_e2e.py:
 *   - Authoring: create → load demo → clarifications → SOPs → figure → approve
 *   - Review:    create → load demo → SOPs → assurance (5 findings, F-003 SME)
 *                → remediate (4 auto + SME) → approve + corrected-report CSV export
 *   - Approval gate: approving while open Critical/High remain → Needs Revision
 *
 * All content is synthetic/illustrative. UI selectors anchor on unique card
 * headers / button labels because the stepper, TopBar and LeftNav duplicate the
 * run-state text ("Needs Your Input", "Awaiting Approval", "Approved").
 */

const AUTHORING_SOPS = ["SOP-001", "STD-005", "GUIDE-006"];
const REVIEW_SOPS = ["SOP-001", "SOP-002", "STD-005"];
const CLARIFICATION_OPTIONS = [
  "Month-18 analysis set (N=117)",
  "Synthetic Functional Change Endpoint",
  "Descriptive (mean ± SD, no inferential claim)",
];
// F-003 requires SME review (not auto-fixable); the rest are auto-fixable.
// Findings are severity-sorted, so F-001 (Critical) is the default-expanded row.
const AUTO_FIXABLE = ["F-002", "F-004", "F-005"];

async function startStudy(page: Page, buttonName: string) {
  await page.goto("/");
  await page.getByRole("button", { name: buttonName }).click();
  await page.getByText("Workflow Progress").waitFor();
}

test.describe("GraphGenie smoke — both demo journeys", () => {
  test("authoring → Approved / Publication Ready (synthetic)", async ({ page }) => {
    await startStudy(page, "New Authoring Study");
    await page.getByRole("button", { name: "Load Authoring Demo data" }).click();

    // No-Assumption Principle: clarifications emitted; state is "Needs Your Input"
    await page.getByText("Clarification needed").waitFor();
    await expect(page.getByText("Needs Your Input").first()).toBeVisible();
    for (const opt of CLARIFICATION_OPTIONS) {
      await page.getByRole("button", { name: opt }).click();
    }
    await page.getByRole("button", { name: "Submit answers" }).click();

    // SOPs: GraphGenie will not choose for the user
    await page.getByText("Select applicable SOPs / standards").waitFor();
    for (const id of AUTHORING_SOPS) {
      await page.getByRole("button", { name: id }).click();
    }
    await page.getByRole("button", { name: "Confirm selection" }).click();

    // author the figure deterministically
    await page.getByRole("button", { name: "Create longitudinal response figure" }).click();
    await page.getByText("Authored figure").waitFor();
    // synthetic labelling is present
    await expect(page.getByText(/synthetic/i).first()).toBeVisible();

    // human approval gate — never auto-granted
    await page.getByText("Human approval gate").waitFor();
    await page.getByRole("button", { name: "Approve" }).click();
    await expect(page.getByText("Approved / Publication Ready", { exact: true })).toBeVisible();
  });

  test("review → 5 findings, SME sign-off, remediate → Approved + CSV export", async ({ page }) => {
    await startStudy(page, "New Review / Assurance");
    await page.getByRole("button", { name: "Load Review Demo (seeded report)" }).click();

    await page.getByText("Select applicable SOPs / standards").waitFor();
    for (const id of REVIEW_SOPS) {
      await page.getByRole("button", { name: id }).click();
    }
    await page.getByRole("button", { name: "Confirm selection" }).click();

    // run independent assurance → 5 findings detected
    await page.getByRole("button", { name: "Run independent assurance review" }).click();
    const findings = page.locator(".card", { hasText: "Assurance findings" });
    await findings.waitFor();
    await expect(page.getByText(/Assurance findings \(5\)/i)).toBeVisible();
    for (const fid of ["F-001", "F-002", "F-003", "F-004", "F-005"]) {
      await expect(findings.getByText(fid, { exact: true })).toBeVisible();
    }

    // corrected-report CSV export (review only, synthetic)
    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: "Export corrected" }).click();
    const download = await downloadPromise;
    expect(download.suggestedFilename()).toMatch(/corrected/i);
    expect(download.suggestedFilename()).toMatch(/\.csv$/i);

    // remediate: F-001 is the default-expanded (severity-first) row — accept its
    // safe correction, then expand + accept each remaining auto-fixable finding,
    // and confirm SME review on F-003. Each checkbox is scoped to its finding's
    // row (the row button's parent) so AnimatePresence exit transitions (which
    // briefly keep the previous row's checkbox in the DOM) can't cause a strict
    // -mode collision.
    const rowOf = (fid: string) => findings.locator("button", { hasText: fid }).locator("xpath=..");
    await rowOf("F-001").getByLabel("Accept safe correction").check();
    for (const fid of AUTO_FIXABLE) {
      await findings.locator("button", { hasText: fid }).click();
      await rowOf(fid).getByLabel("Accept safe correction").check();
    }
    await findings.locator("button", { hasText: "F-003" }).click();
    await expect(rowOf("F-003").getByText("needs SME review", { exact: true })).toBeVisible();
    await rowOf("F-003").getByLabel("Confirm SME review complete").check();
    await findings.getByRole("button", { name: /Apply.*correction.*revalidate/i }).click();

    // all findings resolved; F-003 carries the SME sign-off provenance. Wait for
    // the approval gate to render — it only appears once remediation completes
    // and the run advances, which also guarantees the FindingsCard re-render
    // (with resolution notes) has settled. The card's `open` state persists
    // across that re-render, so if F-003 was the last-expanded row its detail is
    // already visible — only toggle it open when it isn't, to avoid collapsing
    // an already-open row.
    await expect(page.getByText("Human approval gate")).toBeVisible();
    const smeNote = rowOf("F-003").getByText(/SME review completed/i);
    if (!(await smeNote.isVisible())) {
      await findings.locator("button", { hasText: "F-003" }).click();
    }
    await expect(smeNote).toBeVisible();

    // human approval → Approved / Publication Ready
    await page.getByRole("button", { name: "Approve" }).click();
    await expect(page.getByText("Approved / Publication Ready", { exact: true })).toBeVisible();
  });

  test("approval gate: blocked while open Critical/High remain (Needs Revision)", async ({ request }) => {
    // Mirrors demo_e2e.py: approving right after assurance, before remediation,
    // must return Needs Revision (the human gate holds — never auto-granted).
    const created = await request.post("/api/studies", { data: { journey: "review" } });
    const rid = (await created.json()).run_id;
    await request.post(`/api/studies/${rid}/load-review-demo`, { data: {} });
    await request.post(`/api/studies/${rid}/sops`, { data: { sop_ids: REVIEW_SOPS } });
    await request.post(`/api/studies/${rid}/run`, { data: {} });
    const blocked = await request.post(`/api/studies/${rid}/approve`, {
      data: { decision: "approved", reviewer: "sme@demo" },
    });
    const body = await blocked.json();
    expect(body.state).toBe("Needs Revision");
    expect(body.approvals.at(-1).decision).toBe("needs_revision");
  });

  test("knowledge base: browse documents + RAG search", async ({ page }) => {
    await page.goto("/kb");
    await page.getByText("SOP-001").waitFor();
    await expect(page.getByText(/Clinical Figure Authoring SOP/i)).toBeVisible();
    await expect(page.getByText(/synthetic/i).first()).toBeVisible();
    // RAG search returns citations with why_retrieved + score
    await page.getByPlaceholder(/error bars SE vs SD/i).fill("endpoint");
    await page.getByText(/why:/i).first().waitFor();
    await expect(page.getByText(/score/i).first()).toBeVisible();
  });
});