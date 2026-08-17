import "@testing-library/jest-dom/vitest";
import { afterEach, beforeAll, afterAll } from "vitest";
import { server, resetMockState } from "./server";

// MSW: intercept all network in tests; error on unhandled so wiring bugs surface.
beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
afterEach(() => {
  resetMockState();
  server.resetHandlers();
});
afterAll(() => server.close());

// jsdom lacks matchMedia / scrollTo; stub them.
if (!window.matchMedia) {
  window.matchMedia = (query: string) => ({
    matches: false,
    media: query,
    onchange: null,
    addListener: () => {},
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
    dispatchEvent: () => false,
  });
}
if (!window.scrollTo) {
  window.scrollTo = () => {};
}

// IntersectionObserver stub (framer-motion / lazy views may use it).
class IO {
  readonly root: Element | null = null;
  readonly rootMargin = "";
  readonly thresholds: ReadonlyArray<number> = [];
  observe() {}
  unobserve() {}
  disconnect() {}
  takeRecords() {
    return [];
  }
}
// attach global stub (jsdom lacks IntersectionObserver)
(window as unknown as { IntersectionObserver: unknown }).IntersectionObserver =
  (window as unknown as { IntersectionObserver?: unknown }).IntersectionObserver || IO;