import * as Dialog from "@radix-ui/react-dialog";
import { X } from "lucide-react";
import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import type { ReactNode } from "react";
import { cx } from "./primitives";

/** Accessible side sheet (focus trap, Escape to close, labelled). */
export function Drawer({
  open,
  onOpenChange,
  title,
  description,
  children,
  side = "right",
  width = "w-[min(640px,100vw)]",
  footer,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  title: ReactNode;
  description?: ReactNode;
  children: ReactNode;
  side?: "right" | "left";
  width?: string;
  footer?: ReactNode;
}) {
  const reduce = useReducedMotion();
  const offset = side === "right" ? 24 : -24;
  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <AnimatePresence>
        {open && (
          <Dialog.Portal forceMount>
            <Dialog.Overlay asChild forceMount>
              <motion.div
                className="fixed inset-0 z-40 bg-[rgb(10_16_14/0.32)]"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                transition={{ duration: reduce ? 0 : 0.15 }}
              />
            </Dialog.Overlay>
            <Dialog.Content asChild forceMount>
              <motion.div
                className={cx(
                  "fixed inset-y-0 z-50 flex max-w-full flex-col border-line bg-surface shadow-pop focus:outline-none",
                  side === "right" ? "right-0 border-l" : "left-0 border-r",
                  width,
                )}
                initial={{ opacity: 0, x: offset }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: offset }}
                transition={{ duration: reduce ? 0 : 0.18, ease: [0.2, 0.8, 0.2, 1] }}
              >
                <div className="flex items-start justify-between gap-3 border-b border-line px-5 py-4">
                  <div className="min-w-0">
                    <Dialog.Title className="text-[15px] font-semibold text-fg">{title}</Dialog.Title>
                    {description ? (
                      <Dialog.Description className="mt-0.5 text-[12.5px] text-fg-2">{description}</Dialog.Description>
                    ) : (
                      <Dialog.Description className="sr-only">Details</Dialog.Description>
                    )}
                  </div>
                  <Dialog.Close className="rounded-md p-1 text-fg-2 hover:bg-surface-2 hover:text-fg" aria-label="Close">
                    <X className="size-4" />
                  </Dialog.Close>
                </div>
                <div className="scroll-thin min-h-0 flex-1 overflow-y-auto px-5 py-4">{children}</div>
                {footer && <div className="border-t border-line px-5 py-3">{footer}</div>}
              </motion.div>
            </Dialog.Content>
          </Dialog.Portal>
        )}
      </AnimatePresence>
    </Dialog.Root>
  );
}
