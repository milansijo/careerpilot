import type { Resource } from "./plan";

/** Opens the course on its own website. */
export default function CourseLink({ resource, dark = false }: { resource: Resource; dark?: boolean }) {
  const { name, by, url, use } = resource;
  return (
    <a
      href={url}
      target="_blank"
      rel="noreferrer"
      className={`group flex items-center justify-between gap-4 rounded-2xl p-5 transition-colors ${
        dark ? "bg-white/10 hover:bg-white/20 focus-visible:outline-white" : "bg-mist hover:bg-sky"
      }`}
    >
      <span>
        <span className="block text-lg font-semibold">{name}</span>
        <span className={`block ${dark ? "text-sky" : "text-slate group-hover:text-ink"}`}>{by}</span>
        <span className="mt-2 block">{use}</span>
      </span>
      <Arrow className="size-6" />
      <span className="sr-only">Opens in a new tab</span>
    </a>
  );
}

export function Arrow({ className }: { className: string }) {
  return (
    <svg viewBox="0 0 24 24" className={`shrink-0 ${className}`} fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M7 17L17 7M9 7h8v8" />
    </svg>
  );
}
