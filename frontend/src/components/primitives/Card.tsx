import { motion } from "framer-motion";
import { cardMount } from "../../lib/motion";

/**
 * Motion-aware card wrapper. Adds a spring mount + (optional) hover lift while
 * preserving the existing `.card` class so styled content is unchanged.
 * Pass `layout` for shared-layout reordering (e.g. severity-ranked findings).
 */
export function Card({
  children,
  className = "",
  hover = false,
  layout = false,
  id,
}: {
  children: React.ReactNode;
  className?: string;
  hover?: boolean;
  layout?: boolean;
  id?: string;
}) {
  return (
    <motion.div
      id={id}
      layout={layout}
      variants={cardMount}
      initial="initial"
      animate="animate"
      exit="exit"
      whileHover={hover ? { y: -2, transition: { type: "spring", stiffness: 400, damping: 24 } } : undefined}
      className={`card ${className}`}
    >
      {children}
    </motion.div>
  );
}