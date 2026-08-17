import { describe, it, expect } from "vitest";
import { screen } from "@testing-library/react";
import App from "../App";
import { renderWithProviders } from "./render";

describe("AuditPage — full provenance trail", () => {
  it("renders the audit timeline with agent filters and expandable detail", async () => {
    const { user } = renderWithProviders(<App />, { route: "/studies/run-audit-test/audit" });

    // 10 audit events from the authoring fixture
    expect(await screen.findByText("Audit trail")).toBeInTheDocument();
    expect(await screen.findByText(/10 events/i)).toBeInTheDocument();

    // agent filter buttons present
    expect(await screen.findByRole("button", { name: "All" })).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "assurance" })).toBeInTheDocument();

    // expand the first event → detail JSON appears.
    // The action text lives inside a button as "<agent> · <action>", so match
    // the action as a substring within that button.
    const firstEvent = await screen.findByText(/journey_started/);
    await user.click(firstEvent.closest("button")!);
    // expanded detail is a <pre> with JSON (the journey_started detail)
    expect(await screen.findByText(/journey/i, { selector: "pre" })).toBeInTheDocument();
  });
});