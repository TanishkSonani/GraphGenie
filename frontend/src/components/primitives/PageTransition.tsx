import { motion } from "framer-motion";
import { fadeSlide } from "../../lib/motion";

/**
 * Wraps page content with a fade+slide transition. Used inside route elements
 * so AnimatePresence (in AnimatedShell) can animate enter/exit on navigation.
 */
export function PageTransition({ children, className = "min-h-0 flex-1" }: { children: React.ReactNode; className?: string }) {
  return (
    <motion.div variants={fadeSlide} initial="initial" animate="animate" exit="exit" className={className}>
      {children}
    </motion.div>
  );
}