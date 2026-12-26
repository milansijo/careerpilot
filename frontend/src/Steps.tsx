import { motion } from "motion/react";
import { useEffect, useRef, useState } from "react";

type Props = {
  count: number;
  /** How many steps are filled while a plan is being made. */
  lit?: number;
  /** Whether the next step pulses to show that work is going on. */
  busy?: boolean;
  /** Given once there is a plan: the steps become buttons that open a week. */
  weeks?: { title: string; done: number; total: number }[];
  selected?: number;
  onSelect?: (week: number) => void;
};

/** Eight rising steps, one per week. The same element stays on every screen. */
export default function Steps({ count, lit = 0, busy = false, weeks, selected, onSelect }: Props) {
  const row = useRef<HTMLDivElement>(null);
  useEffect(() => {
    // On a phone the steps scroll sideways, so bring the open week into view
    const button = row.current?.querySelector<HTMLElement>("[aria-pressed=true]");
    if (row.current && button) row.current.scrollLeft = button.offsetLeft - row.current.clientWidth / 2 + button.offsetWidth / 2;
  }, [selected, weeks?.length]);

  // Fade the sides that have more steps to scroll to
  const [more, setMore] = useState({ left: false, right: false });
  useEffect(() => {
    const element = row.current;
    if (!element) return;
    const update = () => {
      const hidden = element.scrollWidth - element.clientWidth;
      const next = { left: element.scrollLeft > 2, right: element.scrollLeft < hidden - 2 };
      setMore((old) => (old.left === next.left && old.right === next.right ? old : next));
    };
    update();
    const resized = new ResizeObserver(update);
    resized.observe(element);
    element.addEventListener("scroll", update, { passive: true });
    return () => {
      resized.disconnect();
      element.removeEventListener("scroll", update);
    };
  }, [weeks?.length]);
  const fade =
    weeks && (more.left || more.right)
      ? `linear-gradient(to right, ${more.left ? "transparent, black 4rem" : "black"}, ${more.right ? "black calc(100% - 4rem), transparent" : "black"})`
      : undefined;

  return (
    <div
      ref={row}
      style={{ maskImage: fade }}
      className={`relative flex w-full items-end gap-1 transition-[height] duration-700 ease-out sm:gap-2 ${
        weeks ? "h-52 overflow-x-auto [scrollbar-width:none] sm:h-64" : "h-[24dvh] max-h-80"
      }`}
      role={weeks ? "group" : undefined}
      aria-label={weeks ? "Choose a week" : undefined}
      aria-hidden={weeks ? undefined : true}
    >
      {Array.from({ length: count }, (_, i) => {
        const week = weeks?.[i];
        const height = `${36 + (64 * i) / (count - 1)}%`;
        const shape = "relative flex-1 overflow-hidden rounded-t-xl sm:rounded-t-2xl";
        if (!week) {
          return (
            <motion.div
              key={i}
              className={`${shape} min-w-0 bg-white/45`}
              initial={{ height: 0 }}
              animate={{ height }}
              transition={{ type: "spring", duration: 0.9, bounce: 0.15, delay: i * 0.05 }}
            >
              <motion.div
                className="absolute inset-x-0 bottom-0 bg-white"
                initial={false}
                animate={{ height: i < lit ? "100%" : "0%" }}
                transition={{ duration: 0.7, ease: "easeOut" }}
              />
              {busy && i === lit && (
                <motion.div
                  className="absolute inset-0 bg-white"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: [0, 0.6, 0] }}
                  transition={{ duration: 1.8, repeat: Infinity, ease: "easeInOut" }}
                />
              )}
            </motion.div>
          );
        }
        const active = i === selected;
        const complete = week.done === week.total;
        return (
          <button
            key={i}
            type="button"
            style={{ height }}
            onClick={() => onSelect?.(i)}
            aria-pressed={active}
            aria-label={`Week ${i + 1}: ${week.title}. ${week.done} of ${week.total} tasks done`}
            className={`${shape} min-w-10 text-left transition-colors duration-300 focus-visible:z-10 focus-visible:outline-offset-[-6px] ${
              active ? "bg-ink text-white focus-visible:outline-white" : "bg-white hover:bg-mist"
            }`}
          >
            <motion.span
              className={`absolute inset-x-0 bottom-0 ${active ? "bg-coral" : "bg-butter"}`}
              initial={false}
              animate={{ height: `${(week.done / week.total) * 100}%` }}
              transition={{ type: "spring", duration: 0.6, bounce: 0.2 }}
            />
            <span
              className={`absolute inset-x-0 top-0 p-2 font-display text-lg font-semibold lg:p-4 lg:text-2xl ${
                active && complete ? "text-ink" : ""
              }`}
            >
              {i + 1}
            </span>
          </button>
        );
      })}
    </div>
  );
}
