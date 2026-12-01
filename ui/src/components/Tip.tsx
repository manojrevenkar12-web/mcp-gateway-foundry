import { AnimatePresence, motion } from "framer-motion";
import type { ReactNode } from "react";
import { motion as m } from "../theme/tokens";

export interface TipState { x: number; y: number; body: ReactNode }

/** A tooltip that follows the pointer or the focused mark. */
export function Tip({ tip }: { tip: TipState | null }) {
  return (
    <AnimatePresence>
      {tip && (
        <motion.div
          className="tip"
          role="tooltip"
          style={{ left: Math.min(tip.x + 14, window.innerWidth - 300), top: tip.y + 14 }}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0, transition: { duration: m.quick * 0.7 } }}
          transition={{ duration: m.quick }}
        >
          {tip.body}
        </motion.div>
      )}
    </AnimatePresence>
  );
}
