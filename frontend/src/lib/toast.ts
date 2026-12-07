// Short messages at the bottom of the page: 2.8 s, or 6.5 s for a problem (as in web/js/app.js).
import { create } from "zustand";

export type Toast = { id: number; msg: string; bad: boolean };

export const useToasts = create<{ list: Toast[] }>(() => ({ list: [] }));

let nextId = 1;
export function toast(msg: string, bad = false, ms?: number) {
  const id = nextId++;
  useToasts.setState((s) => ({ list: [...s.list, { id, msg, bad }] }));
  setTimeout(() => useToasts.setState((s) => ({ list: s.list.filter((x) => x.id !== id) })), ms ?? (bad ? 6500 : 2800));
}
