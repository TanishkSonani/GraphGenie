import { render, type RenderOptions } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import React from "react";
import { AppProvider } from "../store/app";

/** Render a node with AppProvider + MemoryRouter (router-aware pages work). */
export function renderWithProviders(
  ui: React.ReactElement,
  { route = "/", ...opts }: { route?: string } & RenderOptions = {},
) {
  return {
    user: userEvent.setup(),
    ...render(
      <MemoryRouter initialEntries={[route]}>
        <AppProvider>{ui}</AppProvider>
      </MemoryRouter>,
      opts,
    ),
  };
}