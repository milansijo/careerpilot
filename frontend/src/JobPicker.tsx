import { useId, useRef, useState } from "react";
import { JOBS } from "./plan";

type Props = { value: string; onChange: (job: string) => void; invalid: boolean };

/** A text field inside the sentence, with suggestions. Any job can be typed. */
export default function JobPicker({ value, onChange, invalid }: Props) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [open, setOpen] = useState(false);
  const [filtering, setFiltering] = useState(false);
  const [active, setActive] = useState(-1);

  const query = value.trim().toLowerCase();
  const options = filtering && query ? JOBS.filter((job) => job.includes(query)) : JOBS;
  // A job that is typed in full needs no suggestion, which would only cover the buttons
  const complete = options.length === 1 && options[0] === query;
  const expanded = open && options.length > 0 && !complete;

  function choose(job: string) {
    onChange(job);
    setOpen(false);
    setActive(-1);
    input.current?.focus();
  }

  function onKeyDown(event: React.KeyboardEvent) {
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      setOpen(true);
      const move = event.key === "ArrowDown" ? 1 : -1;
      const next = active < 0 && move < 0 ? options.length - 1 : active + move;
      const index = (next + options.length) % options.length;
      setActive(index);
      document.getElementById(`${id}-${index}`)?.scrollIntoView({ block: "nearest" });
    } else if (event.key === "Enter" && expanded && options[active]) {
      event.preventDefault();
      choose(options[active]);
    } else if (event.key === "Escape" && open) {
      setOpen(false);
      setActive(-1);
    }
  }

  return (
    <span className="relative inline-block max-w-full align-baseline">
      {/* The hidden copy of the text gives the field its width */}
      <span
        className={`inline-grid max-w-full rounded-[0.22em] bg-white px-[0.22em] transition-shadow focus-within:ring-[3px] focus-within:ring-ink ${
          invalid ? "ring-[3px] ring-coral" : ""
        }`}
        // Shrink long jobs so they stay readable in full, also on a phone
        style={{ fontSize: `min(1em, ${(16 / Math.max(value.length, 1)).toFixed(2)}em, ${(150 / Math.max(value.length, 1)).toFixed(1)}vw)` }}
      >
        <span className="invisible col-start-1 row-start-1 overflow-hidden whitespace-pre pr-[0.08em]" aria-hidden="true">
          {value || "a job"}
        </span>
        <input
          ref={input}
          size={1}
          value={value}
          placeholder="a job"
          autoComplete="off"
          spellCheck={false}
          role="combobox"
          aria-label="The job you want"
          aria-expanded={expanded}
          aria-controls={`${id}-list`}
          aria-autocomplete="list"
          aria-activedescendant={expanded && active >= 0 ? `${id}-${active}` : undefined}
          aria-invalid={invalid}
          className="col-start-1 row-start-1 w-full min-w-0 text-ellipsis bg-transparent text-ink outline-none placeholder:text-slate"
          onFocus={(event) => {
            setOpen(true);
            setFiltering(false);
            event.target.select();
          }}
          onClick={() => setOpen(true)}
          onBlur={() => setOpen(false)}
          onKeyDown={onKeyDown}
          onChange={(event) => {
            onChange(event.target.value);
            setFiltering(true);
            setActive(-1);
            setOpen(true);
          }}
        />
      </span>
      {expanded && (
        <ul
          id={`${id}-list`}
          role="listbox"
          aria-label="Suggested jobs"
          className="absolute left-0 top-[calc(100%+0.5rem)] z-20 max-h-64 w-72 max-w-[calc(100vw-2.5rem)] overflow-y-auto rounded-2xl bg-white p-2 font-sans text-lg font-normal leading-normal tracking-normal shadow-[0_24px_60px_-12px_rgb(17_29_69/0.35)]"
        >
          {options.map((job, i) => (
            <li
              key={job}
              id={`${id}-${i}`}
              role="option"
              aria-selected={i === active}
              className={`cursor-pointer rounded-lg px-3 py-2 ${i === active ? "bg-sky" : "hover:bg-mist"}`}
              // Keep the focus in the field, so its blur doesn't close the list first
              onMouseDown={(event) => event.preventDefault()}
              onClick={() => choose(job)}
            >
              {job}
            </li>
          ))}
        </ul>
      )}
    </span>
  );
}
