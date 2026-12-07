// What is coming, in its own shape, while it loads: the page doesn't jump when it arrives.
import { t } from "../../lib/i18n";

const Busy = () => <span className="sr">{t("loading")}</span>;

/** Tiles like the reels and picture tiles of a list. */
export const SkelTiles = ({ n = 5, id }: { n?: number; id?: string }) => (
  <div className="reel-grid sk-grid" id={id} aria-busy="true"><Busy />
    {Array.from({ length: n }, (_, i) => <div key={i} className="sk-card" aria-hidden="true"><div className="sk sk-media" /><div className="sk sk-l1" /><div className="sk sk-l2" /></div>)}
  </div>
);

/** A few lines of text or list rows. */
export const SkelLines = ({ n = 3 }: { n?: number }) => (
  <div className="sk-lines" aria-busy="true"><Busy />
    {Array.from({ length: n }, (_, i) => <div key={i} className="sk sk-line" aria-hidden="true" />)}
  </div>
);
