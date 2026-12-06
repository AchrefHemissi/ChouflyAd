// React components call useLang() so they draw again when the language changes.
import { useStore } from "zustand";
import { langStore, type Lang } from "./i18n";

export function useLang(): { lang: Lang };
export function useLang<T>(select: (s: { lang: Lang }) => T): T;
export function useLang<T>(select?: (s: { lang: Lang }) => T) {
  return useStore(langStore, select ?? ((s) => s as unknown as T));
}
