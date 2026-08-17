import { describe, it, expect } from "vitest";
import { screen, within } from "@testing-library/react";
import App from "../App";
import { renderWithProviders } from "./render";

/**
 * Review journey through the UI against MSW fixtures: create → load review demo
 * → SOPs → independent assurance (5 findings F-001..F-005, F-003 needs SME) →
 * remediation (auto-fix 4 + SME sign-off F-003, no resurrection) → human
 * approval → Approved. Plus a direct check that approving while open
 * Critical/High remain is blocked (Needs Revision).
 *
 * Card-header strings anchor assertions because the stepper / StatePill / LeftNav
 * duplicate the run state and step titles. Finding detail (SME chip, resolution
 * note, correction checkbox) only renders for the expanded row, so rows are
 * opened explicitly before asserting/clicking those.
 */
describe("WorkspacePage — review journey", () => {
  it("detects all 5 findings, remediates with SME sign-off, and approves", async () => {
    const { user } = renderWithProviders(<App />, { route: "/" });

    await user.click(await screen.findByRole("button", { name: /New Review/i }));
    await user.click(await screen.findByRole("button", { name: /Load Review Demo/i }));

    // select SOPs for the review (candidates surfaced, user must select)
    expect(await screen.findByText("Select applicable SOPs / standards")).toBeInTheDocument();
    for (const id of ["SOP-001", "SOP-002", "SOP-003", "STD-005", "GUIDE-006"]) {
      await user.click(screen.getByRole("button", { name: id }));
    }
    await user.click(screen.getByRole("button", { name: /Confirm selection/i }));

    // run independent assurance → 5 findings detected
    await user.click(await screen.findByRole("button", { name: /Run independent assurance review/i }));
    const findingsCard = (await screen.findByText(/Assurance findings \(5\)/i)).closest(".card") as HTMLElement;
    // finding IDs also appear in the assistant message — scope to the findings card
    const findRow = (fid: string) => within(findingsCard).getByText(fid).closest("button")!;
    for (const fid of ["F-001", "F-002", "F-003", "F-004", "F-005"]) {
      expect(within(findingsCard).getByText(fid)).toBeInTheDocument();
    }

    // F-003 requires SME review (not auto-fixable) — expand its row to reveal the chip
    await user.click(findRow("F-003"));
    expect(await within(findingsCard).findByText(/needs SME review/i)).toBeInTheDocument();

    // accept the safe correction for the open auto-fixable finding (F-001 is open by default)
    await user.click(findRow("F-001"));
    const checkbox = within(findingsCard).getByLabelText(/Accept safe correction/i);
    await user.click(checkbox);
    await user.click(within(findingsCard).getByRole("button", { name: /Apply.*correction.*revalidate/i }));

    // all findings resolved; approval gate card reappears
    expect(await screen.findByText("Human approval gate")).toBeInTheDocument();
    // F-003 carries the SME sign-off provenance — re-find the card (re-rendered) and expand it
    const findingsCard2 = (await screen.findByText(/Assurance findings \(5\)/i)).closest(".card") as HTMLElement;
    await user.click(within(findingsCard2).getByText("F-003").closest("button")!);
    expect(await within(findingsCard2).findByText(/SME review completed/i)).toBeInTheDocument();

    // human approval → Approved / Publication Ready
    await user.click(await screen.findByRole("button", { name: /^Approve$/i }));
    expect(await screen.findByText(/Approved \/ Publication Ready/i)).toBeInTheDocument();
  });

  it("blocks approval while open Critical/High remain (Needs Revision)", async () => {
    // direct handler-level check: approving right after assurance, before
    // remediation, must return Needs Revision (the human gate holds).
    const run = await (await fetch("/api/studies", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ journey: "review" }),
    })).json();
    await fetch(`/api/studies/${run.run_id}/load-review-demo`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    await fetch(`/api/studies/${run.run_id}/sops`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ sop_ids: ["SOP-001"] }) });
    await fetch(`/api/studies/${run.run_id}/run`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    const blocked = await (await fetch(`/api/studies/${run.run_id}/approve`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ decision: "approved", reviewer: "sme@demo" }),
    })).json();
    expect(blocked.state).toBe("Needs Revision");
    expect(blocked.approvals.at(-1).decision).toBe("needs_revision");
  });

  it("exports the corrected report (review only, synthetic)", async () => {
    const run = await (await fetch("/api/studies", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ journey: "review" }),
    })).json();
    await fetch(`/api/studies/${run.run_id}/load-review-demo`, { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    const res = await fetch(`/api/studies/${run.run_id}/export/corrected-report`);
    expect(res.ok).toBe(true);
    const body = await res.json();
    expect(body.is_synthetic).toBe(true);
    expect(body.filename).toContain("corrected");
    expect(body.rows.length).toBeGreaterThan(0);
  });
});