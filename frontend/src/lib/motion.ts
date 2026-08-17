import type { Variants, Transition } from "framer-motion";

/**
 * Shared motion vocabulary for GraphGenie.
 *
 * Framer Motion animates in JS, so easings are cubic-bezier arrays and
 * durations are seconds (not CSS custom properties). The prefers-reduced-motion
 * media query is honoured automatically by Framer Motion.
 */

// Easing curves
const EASE_OUT: [number, number, number, number] = [0.22, 1, 0.36, 1];

/** Page transition: subtle fade + 8px upward slide. Used by <PageTransition/>. */
export const fadeSlide: Variants = {
  initial: { opacity: 0, y: 8 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.28, ease: EASE_OUT } },
  exit: { opacity: 0, y: -6, transition: { duration: 0.18, ease: EASE_OUT } },
};

/** Stagger container — children mount with a small delay between them. */
export const stagger: Variants = {
  animate: { transition: { staggerChildren: 0.05, delayChildren: 0.04 } },
};

/** Card mount: spring-driven scale + fade. */
export const cardMount: Variants = {
  initial: { opacity: 0, y: 10, scale: 0.985 },
  animate: {
    opacity: 1,
    y: 0,
    scale: 1,
    transition: { type: "spring", stiffness: 320, damping: 26 },
  },
  exit: { opacity: 0, y: -6, scale: 0.99, transition: { duration: 0.16, ease: EASE_OUT } },
};

/** Hover lift for interactive cards. */
export const cardHover: Variants = {
  rest: { y: 0 },
  hover: { y: -2, transition: { type: "spring", stiffness: 400, damping: 24 } },
};

/** List reordering — relies on layout animation. */
export const listReorder: Variants = {
  initial: { opacity: 0 },
  animate: { opacity: 1, transition: { duration: 0.2 } },
  exit: { opacity: 0, transition: { duration: 0.15 } },
};

/** Workflow stepper connector — width animates as progress advances. */
export const stepperProgress: Variants = {
  initial: { width: 0 },
  animate: (pct: number) => ({
    width: `${pct}%`,
    transition: { type: "spring", stiffness: 120, damping: 20 },
  }),
};

/** Figure SVG draw-in — pathLength 0 → 1. Re-fires on figure_id+version change. */
export const drawIn: Variants = {
  initial: { pathLength: 0, opacity: 0.4 },
  animate: {
    pathLength: 1,
    opacity: 1,
    transition: { duration: 0.7, ease: EASE_OUT },
  },
};

/** Gate reveal — height auto spring for approval-blocked and finding expand. */
export const gateReveal: Variants = {
  hidden: { height: 0, opacity: 0, transition: { duration: 0.18, ease: EASE_OUT } },
  visible: {
    height: "auto",
    opacity: 1,
    transition: { type: "spring", stiffness: 260, damping: 30 },
  },
};

/** Generic spring for toggles / shared-layout steps. */
export const springTransition: Transition = {
  type: "spring",
  stiffness: 320,
  damping: 26,
};

export const EASE = EASE_OUT;