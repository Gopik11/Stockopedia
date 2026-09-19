import { useState, type ReactNode } from "react";

interface HoverValueProps {
  display: ReactNode;
  tooltipTitle: string;
  tooltipValue: string;
}

export function HoverValue({ display, tooltipTitle, tooltipValue }: HoverValueProps) {
  const [hovered, setHovered] = useState(false);

  return (
    <span
      className="relative inline-block cursor-crosshair"
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
    >
      <span className={hovered ? "underline decoration-dotted" : ""}>{display}</span>
      {hovered && (
        <span className="pointer-events-none absolute left-1/2 top-full z-10 mt-1 -translate-x-1/2 whitespace-nowrap rounded-md bg-slate-900 px-2 py-1 text-[11px] font-normal normal-case text-white shadow-lg">
          <span className="block font-semibold">{tooltipTitle}</span>
          <span className="block text-slate-300">{tooltipValue}</span>
        </span>
      )}
    </span>
  );
}
