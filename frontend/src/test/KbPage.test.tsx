import { describe, it, expect } from "vitest";
import { screen } from "@testing-library/react";
import App from "../App";
import { renderWithProviders } from "./render";

describe("KbPage — knowledge base browsing & RAG search", () => {
  it("lists KB documents and searches them", async () => {
    const { user } = renderWithProviders(<App />, { route: "/kb" });

    // documents grid loaded from /api/kb/documents
    expect(await screen.findByText("SOP-001")).toBeInTheDocument();
    expect(await screen.findByText(/Clinical Figure Authoring SOP/i)).toBeInTheDocument();

    // RAG search — type a query; results appear after debounce
    const input = await screen.findByPlaceholderText(/error bars SE vs SD/i);
    await user.type(input, "endpoint");

    // result cards render — multiple results each carry a "why:" line
    const whyLines = await screen.findAllByText(/why:/i, {}, { timeout: 3000 });
    expect(whyLines.length).toBeGreaterThan(0);
    // the top SOP-001 citation carries its TF-IDF score
    expect(await screen.findByText(/score 0\.309/i, {}, { timeout: 3000 })).toBeInTheDocument();
  });

  it("opens a full KB document with sections and a synthetic banner", async () => {
    const { user } = renderWithProviders(<App />, { route: "/kb" });
    // click the SOP-001 document card (button) to navigate to detail
    const docCard = await screen.findByText("SOP-001");
    await user.click(docCard.closest("button")!);
    // detail page shows the synthetic banner (+ body mentions) — at least one
    const synth = await screen.findAllByText(/synthetic/i, {}, { timeout: 3000 });
    expect(synth.length).toBeGreaterThan(0);
  });
});