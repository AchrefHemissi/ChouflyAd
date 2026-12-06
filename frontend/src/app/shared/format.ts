// Small formatting rules shared by the screens (same as web/js/app.js).
import { currentLang, t } from "../../lib/i18n";
import type { Config } from "../../lib/types";
import { useSession } from "../session";

export const LOCALE = () => ({ ar: "ar-TN", en: "en-GB", fr: "fr-FR" })[currentLang()];

/** "1 crédit", "12 crédits" */
export const cr = (n: number) => t(n === 1 ? "credit_one" : "credits_n", { n });

const cfg = (): Config => useSession.getState().cfg || {};
/** What each action costs in credits (server settings). */
export const PRICE = (): Record<string, any> => (cfg().credits && cfg().credits.price) || {};

/** Today-style date of a timestamp in seconds, in the interface language. */
export const day = (ts: number) => new Date(ts * 1000).toLocaleDateString(LOCALE());

// The display settings (text size, animations) live in public/display.js, loaded before the page draws.
type Display = { get: () => { size: string; motion: string }; set: (k: string, v: string) => void };
export const DISPLAY = (): Display | undefined => (window as unknown as { DISPLAY?: Display }).DISPLAY;
