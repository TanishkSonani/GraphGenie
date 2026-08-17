import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";

// Harness smoke test — confirms vitest + jsdom + RTL + MSW server boot.
describe("test harness", () => {
  it("renders into jsdom and resolves MSW health", async () => {
    render(<div>harness ok</div>);
    expect(screen.getByText("harness ok")).toBeInTheDocument();
    const res = await fetch("/api/health");
    const body = await res.json();
    expect(body.status).toBe("ok");
  });
});