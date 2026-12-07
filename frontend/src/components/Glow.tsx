// The soft orange glow behind the page. With `follow`, it drifts toward the cursor (lib/glow.ts).
import { useEffect, useRef } from "react";
import { followGlow } from "../lib/glow";

export function Glow({ follow = false }: { follow?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => (follow && ref.current ? followGlow(ref.current) : undefined), [follow]);
  return <div ref={ref} className="glow" aria-hidden="true" />;
}
