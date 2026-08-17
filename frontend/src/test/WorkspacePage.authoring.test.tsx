import { describe, it, expect } from "vitest";
import { screen } from "@testing-library/react";
import App from "../App";
import { renderWithProviders } from "./render";

/**
 * Authoring journey through the UI, replaying the demo_e2e.py request sequence
 * against MSW fixtures: create → load demo → clarifications → SOPs → figure →
 * independent assurance (0 findings) → human approval → Approved.
 *
 * Note: card-header strings are used as anchors because the WorkflowStepper,
 * TopBar StatePill and LeftNav all render the run state ("Needs Your Input",
 * "Awaiting Approval", "Approved") and step titles ("Select applicable SOPs")
 * — loose state/title matchers hit multiple elements.
 */
describe("WorkspacePage — authoring journey", () => {
  it("drives authoring to Approved / Publication Ready", async () => {
    const { user } = renderWithProviders(<App />, { route: "/" });

    // start an authoring study from the dashboard
    await user.click(await screen.findByRole("button", { name: /New Authoring Study/i }));

    // step 1: load the synthetic authoring demo
    await user.click(await screen.findByRole("button", { name: /Load Authoring Demo data/i }));
    // clarifications appear (No-Assumption Principle) — anchor on the card header
    expect(await screen.findByText("Clarification needed")).toBeInTheDocument();

    // answer the three clarifications by their option text
    await user.click(await screen.findByRole("button", { name: "Month-18 analysis set (N=117)" }));
    await user.click(await screen.findByRole("button", { name: "Synthetic Functional Change Endpoint" }));
    await user.click(await screen.findByRole("button", { name: "Descriptive (mean ± SD, no inferential claim)" }));
    await user.click(screen.getByRole("button", { name: /Submit answers/i }));

    // SOP selection — GraphGenie will not choose for the user (card header is unique)
    expect(await screen.findByText("Select applicable SOPs / standards")).toBeInTheDocument();
    for (const id of ["SOP-001", "STD-005", "GUIDE-006"]) {
      await user.click(screen.getByRole("button", { name: id }));
    }
    await user.click(screen.getByRole("button", { name: /Confirm selection/i }));

    // author the figure
    await user.click(await screen.findByRole("button", { name: /Create longitudinal response figure/i }));

    // figure authored deterministically; assurance passes (0 findings)
    expect(await screen.findByText("Authored figure")).toBeInTheDocument();
    // approval gate card appears once the run is awaiting human approval
    expect(await screen.findByText("Human approval gate")).toBeInTheDocument();

    // human approval gate — never auto-granted
    await user.click(await screen.findByRole("button", { name: /^Approve$/i }));

    // approved / publication ready — anchor on the unique approval message
    expect(await screen.findByText(/Approved \/ Publication Ready/i)).toBeInTheDocument();
  });

  it("shows calculation provenance and the Customize link on the figure", async () => {
    const { user } = renderWithProviders(<App />, { route: "/" });
    await user.click(await screen.findByRole("button", { name: /New Authoring Study/i }));
    await user.click(await screen.findByRole("button", { name: /Load Authoring Demo data/i }));
    await user.click(await screen.findByRole("button", { name: "Month-18 analysis set (N=117)" }));
    await user.click(await screen.findByRole("button", { name: "Synthetic Functional Change Endpoint" }));
    await user.click(await screen.findByRole("button", { name: "Descriptive (mean ± SD, no inferential claim)" }));
    await user.click(screen.getByRole("button", { name: /Submit answers/i }));
    for (const id of ["SOP-001", "STD-005", "GUIDE-006"]) {
      await user.click(screen.getByRole("button", { name: id }));
    }
    await user.click(screen.getByRole("button", { name: /Confirm selection/i }));
    await user.click(await screen.findByRole("button", { name: /Create longitudinal response figure/i }));
    // analysis plan + deterministic calc provenance (card headers are unique)
    expect(await screen.findByText("Proposed approach (Analysis Plan)")).toBeInTheDocument();
    expect(await screen.findByText(/Deterministic calculations/i)).toBeInTheDocument();
    // figure card has a Customize link to the Figure Studio
    expect(await screen.findByRole("link", { name: /Customize/i })).toBeInTheDocument();
  });
});