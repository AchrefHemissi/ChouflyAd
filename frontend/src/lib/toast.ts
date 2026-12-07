// Short messages at the bottom of the page: 2.8 s, or 6.5 s for a problem (as in web/js/app.js).
import { create } from "zustand";

export type Toast = { id: number; msg: string; bad: boolean };

export const useToasts = create<{ list: Toast[] }>(() => ({ list: [] }));

let nextId = 1;
const timers = new Map<number, ReturnType<typeof setTimeout>>();

export function toast(msg: string, bad = false, ms?: number) {
  const life = ms ?? (bad ? 6500 : 2800);
  // The same message again (a failing poll, two calls failing together) restarts the one on screen
  // instead of stacking a copy on top of it.
  const same = useToasts.getState().list.find((x) => x.msg === msg && x.bad === bad);
  const id = same ? same.id : nextId++;
  if (!same) useToasts.setState((s) => ({ list: [...s.list, { id, msg, bad }] }));
  clearTimeout(timers.get(id));
  timers.set(id, setTimeout(() => {
    timers.delete(id);
    useToasts.setState((s) => ({ list: s.list.filter((x) => x.id !== id) }));
  }, life));
}
