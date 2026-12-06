// Two places in the layout that the screens fill:
// - <BarMid>: the middle of the top bar (an ad's name and steps). Empty on home, libraries and settings,
//   which the CSS relies on (#barMid:empty).
// - useMainClass("settings"): the class of <main id="main">, which app.css styles each screen by.
import { useEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { create } from "zustand";

// tight: the ad's top line does not fit, the other steps show their number only (ad/AdPage.tsx)
export const useMain = create<{ cls: string; withAd: boolean; tight: boolean }>(() => ({ cls: "", withAd: false, tight: false }));

export function useMainClass(cls: string) {
  useEffect(() => {
    useMain.setState({ cls });
    return () => useMain.setState({ cls: "" });
  }, [cls]);
}

export function BarMid({ children }: { children: ReactNode }) {
  const [el, setEl] = useState<HTMLElement | null>(null);
  useEffect(() => {
    setEl(document.getElementById("barMid"));
    useMain.setState({ withAd: true });
    return () => useMain.setState({ withAd: false });
  }, []);
  return el ? createPortal(children, el) : null;
}
