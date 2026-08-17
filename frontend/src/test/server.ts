import { setupServer } from "msw/node";
import { handlers } from "./handlers";

/**
 * MSW server replaying the recorded GraphGenie fixtures. The full stateful
 * handler set lives in ./handlers.ts; per-run mock state is reset between
 * tests in setup.ts via resetMockState().
 */
export const server = setupServer(...handlers);

export { resetMockState } from "./handlers";