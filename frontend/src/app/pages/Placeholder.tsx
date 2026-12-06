// Stands in for a screen until it is ported (phase 3). Not shown to users: the old app stays live until then.
import { useLang } from "../../lib/useLang";

export function Placeholder({ name, detail }: { name: string; detail?: string }) {
  useLang();
  return (
    <section className="page-head">
      <p className="muted">React port · “{name}” screen not ported yet{detail ? ` (${detail})` : ""}.</p>
    </section>
  );
}
