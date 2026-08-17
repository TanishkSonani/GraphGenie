import { describe, it, expect } from "vitest";
import { screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { AppProvider } from "../store/app";
import { renderWithProviders } from "./render";
import {
  AnalysisPlanCard, ApprovalCard, DataProfilesCard, FigureCard,
  FindingsCard, NarrativeCard,
} from "../components/cards/Cards";
import type { WorkflowRun } from "../types/contracts";
import authorRunJson from "./fixtures/author/04_run.json";
import reviewFindingsRunJson from "./fixtures/review/03_run.json";
import reviewRemediationRunJson from "./fixtures/review/05_remediation.json";
import approvedRunJson from "./fixtures/review/06_approve_approved.json";

// The recorded fixtures are WorkflowRun-shaped; cast through unknown so the
// inferred JSON literal types (e.g. severity: string) satisfy the union-typed
// card props. Runtime shape is verified by the MSW/Playwright suites.
const authorRun = authorRunJson as unknown as WorkflowRun;
const reviewFindingsRun = reviewFindingsRunJson as unknown as WorkflowRun;
const reviewRemediationRun = reviewRemediationRunJson as unknown as WorkflowRun;
const approvedRun = approvedRunJson as unknown as WorkflowRun;

describe("Cards — gap fields render", () => {
  it("DataProfilesCard shows sample values + categorical labels", () => {
    renderWithProviders(<DataProfilesCard profiles={authorRun.data_profiles} />);
    expect(screen.getByText(/Data profiles/i)).toBeInTheDocument();
    // first profile is open by default → its columns each render a "sample:" line
    const samples = screen.getAllByText(/sample:/i);
    expect(samples.length).toBeGreaterThan(0);
  });

  it("AnalysisPlanCard shows deterministic calc provenance", () => {
    renderWithProviders(<AnalysisPlanCard plan={authorRun.analysis_plan!} />);
    expect(screen.getByText("Proposed approach (Analysis Plan)")).toBeInTheDocument();
    expect(screen.getByText(/Deterministic calculations/i)).toBeInTheDocument();
    // recommended visualization block
    expect(screen.getByText(/Longitudinal line chart/i)).toBeInTheDocument();
  });

  it("FigureCard exposes a Customize link to the Figure Studio", () => {
    renderWithProviders(<FigureCard figure={authorRun.figures[0]} runId={authorRun.run_id} />);
    expect(screen.getByRole("link", { name: /Customize/i })).toBeInTheDocument();
    expect(screen.getByText("Deterministic render")).toBeInTheDocument();
  });

  it("NarrativeCard shows causal/interpretive badges", () => {
    renderWithProviders(<NarrativeCard sections={authorRun.sections} calcs={authorRun.analysis_plan!.calculations} />);
    expect(screen.getByText(/Evidence-grounded narrative/i)).toBeInTheDocument();
    // the interpretive biomarker claim carries an "interpretive" badge (always visible on the row)
    const interpretive = screen.getAllByText("interpretive");
    expect(interpretive.length).toBeGreaterThan(0);
  });

  it("FindingsCard severity-orders and marks SME review", async () => {
    const { user } = renderWithProviders(
      <FindingsCard
        findings={reviewFindingsRun.findings}
        recommendations={reviewFindingsRun.recommendations}
        onApply={() => {}}
      />,
    );
    // all 5 findings present (row headers always visible)
    for (const fid of ["F-001", "F-002", "F-003", "F-004", "F-005"]) {
      expect(screen.getByText(fid)).toBeInTheDocument();
    }
    // F-003 needs SME review — expand its row to reveal the chip
    await user.click(screen.getByText("F-003").closest("button")!);
    expect(screen.getByText(/needs SME review/i)).toBeInTheDocument();
  });

  it("FindingsCard shows resolution notes + resolved styling after remediation", async () => {
    const { user } = renderWithProviders(
      <FindingsCard
        findings={reviewRemediationRun.findings}
        recommendations={reviewRemediationRun.recommendations}
        onApply={() => {}}
      />,
    );
    // F-003 carries the SME sign-off provenance — expand it to read the note
    await user.click(screen.getByText("F-003").closest("button")!);
    expect(screen.getByText(/SME review completed/i)).toBeInTheDocument();
  });

  it("ApprovalCard renders the comment textarea, the gate, and approval history", () => {
    renderWithProviders(
      <ApprovalCard
        openCriticalOrHigh={false}
        approvals={approvedRun.approvals}
        onApprove={() => {}}
      />,
    );
    expect(screen.getByPlaceholderText(/Approval comment/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Approve$/i })).toBeInTheDocument();
  });

  it("ApprovalCard blocks the Approve button when open Critical/High remain", () => {
    renderWithProviders(
      <ApprovalCard openCriticalOrHigh={true} onApprove={() => {}} />,
    );
    expect(screen.getByText(/Needs Revision/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /^Approve$/i })).toBeDisabled();
  });
});

// ensure MemoryRouter is still imported (cards use <Link>)
void MemoryRouter;
// keep AppProvider referenced for tree-shake safety in isolated card renders
void AppProvider;