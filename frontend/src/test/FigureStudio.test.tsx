import { describe, it, expect } from "vitest";
import { screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { server } from "./server";
import App from "../App";
import { renderWithProviders } from "./render";
import authorRun from "./fixtures/author/04_run.json";

/** Drive the authoring UI up to the authored figure, then open Figure Studio. */
async function openFigureStudio(user: ReturnType<typeof renderWithProviders>["user"]) {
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
  // open the Figure Studio via the Customize link
  await user.click(await screen.findByRole("link", { name: /Customize/i }));
  expect(await screen.findByText("Figure Studio")).toBeInTheDocument();
}

describe("FigureStudio — figure customization", () => {
  it("warns when SE error bars are selected but undefined in source", async () => {
    const { user } = renderWithProviders(<App />, { route: "/" });
    await openFigureStudio(user);

    // switch error bars to SE → honest "undefined" warning appears
    await user.click(screen.getByRole("button", { name: "SE" }));
    expect(await screen.findByText(/SE is not defined in the source data/i)).toBeInTheDocument();
  });

  it("sends the recompute body and morphs the preview (no recalculation, no LLM)", async () => {
    const captured: Record<string, unknown>[] = [];
    // override recompute-figure to capture the request body and echo the change
    server.use(
      http.post("/api/studies/:runId/recompute-figure", async ({ request }) => {
        const body = (await request.json()) as Record<string, unknown>;
        captured.push(body);
        const next = JSON.parse(JSON.stringify(authorRun)) as typeof authorRun;
        const fig = next.figures[0];
        fig.chart_type = (body.chart_type as string) ?? fig.chart_type;
        fig.error_bar = (body.error_bar as string) ?? fig.error_bar;
        fig.error_bar_defined = fig.error_bar !== "SE";
        return HttpResponse.json(next);
      }),
    );

    const { user } = renderWithProviders(<App />, { route: "/" });
    await openFigureStudio(user);

    // switch to grouped bar + SE and recompute
    await user.click(screen.getByRole("button", { name: "Grouped bar" }));
    await user.click(screen.getByRole("button", { name: "SE" }));
    await user.click(screen.getByRole("button", { name: /^Recompute$/i }));

    // request body asserted
    await screen.findByText(/Figure recomputed/i);
    expect(captured.length).toBe(1);
    expect(captured[0].chart_type).toBe("grouped_bar");
    expect(captured[0].error_bar).toBe("SE");
    expect(captured[0].figure_id).toBeTruthy();
    // recompute does not auto-run assurance (human gate preserved) — the
    // explicit "Re-run assurance" button is still offered
    expect(screen.getByRole("button", { name: /Re-run assurance/i })).toBeInTheDocument();
  });
});