import { describe, it, expect } from "vitest";
import { screen, within } from "@testing-library/react";
import App from "../App";
import { renderWithProviders } from "./render";

describe("SettingsPage — customize every backend service", () => {
  it("renders all four sections and the publication invariant", async () => {
    renderWithProviders(<App />, { route: "/settings" });
    expect(await screen.findByText("Settings & Policy")).toBeInTheDocument();
    expect(await screen.findByText("LLM Provider")).toBeInTheDocument();
    expect(await screen.findByText("RAG / Knowledge Base")).toBeInTheDocument();
    expect(await screen.findByText("Analytics & Visualization")).toBeInTheDocument();
    expect(await screen.findByText("Assurance & Approval Policy")).toBeInTheDocument();
    // publication gate invariant is always on
    expect(await screen.findByText(/Publication requires human approval/i)).toBeInTheDocument();
  });

  it("saves LLM provider settings and reflects the change", async () => {
    const { user } = renderWithProviders(<App />, { route: "/settings" });
    const llm = (await screen.findByText("LLM Provider")).closest(".card") as HTMLElement;
    // provider defaults to offline
    const select = within(llm).getByRole("combobox") as HTMLSelectElement;
    expect(select.value).toBe("offline");
    // change to OpenAI and save
    await user.selectOptions(select, "openai");
    await user.click(within(llm).getByRole("button", { name: /Save/i }));
    expect(await screen.findByText(/LLM settings saved/i)).toBeInTheDocument();
  });

  it("saves assurance & approval policy", async () => {
    const { user } = renderWithProviders(<App />, { route: "/settings" });
    const policy = (await screen.findByText("Assurance & Approval Policy")).closest(".card") as HTMLElement;
    // defaults: Critical + High block approval. The MultiCheck chips live inside
    // the Field <label>, so the first chip's accessible name absorbs the label
    // text — match by chip text content and ignore the identically-named
    // <option>s in the min-severity <select>.
    expect(within(policy).getByText("Critical", { ignore: "option" })).toBeInTheDocument();
    expect(within(policy).getByText("High", { ignore: "option" })).toBeInTheDocument();
    // toggle Medium on, then save
    await user.click(within(policy).getByRole("button", { name: "Medium" }));
    await user.click(within(policy).getByRole("button", { name: /Save/i }));
    expect(await screen.findByText(/Policy saved/i)).toBeInTheDocument();
  });

  it("exposes a reseed action for the knowledge base", async () => {
    const { user } = renderWithProviders(<App />, { route: "/settings" });
    const rag = (await screen.findByText("RAG / Knowledge Base")).closest(".card") as HTMLElement;
    await user.click(within(rag).getByRole("button", { name: /Reseed knowledge base/i }));
    expect(await screen.findByText(/Knowledge base reseeded/i)).toBeInTheDocument();
  });
});