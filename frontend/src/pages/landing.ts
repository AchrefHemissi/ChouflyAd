// The public homepage (index.html): language menu, glow, top bar on scroll, and "Open the app" for
// visitors who are logged in. Same as the inline script of web/index.html.
import "../styles/base.css";
import "../styles/landing.css";
import { followGlow } from "../lib/glow";
import { initLang } from "../lib/staticPage";

initLang();
const glow = document.querySelector<HTMLElement>(".glow");
if (glow) followGlow(glow);

// The top bar is transparent at the top of the page and gets a light background once you scroll.
const bar = document.querySelector(".lp-bar")!;
const onScroll = () => bar.classList.toggle("scrolled", window.scrollY > 8);
window.addEventListener("scroll", onScroll, { passive: true });
onScroll();

// Logged-in visitors get "Open the app" instead of "Log in / Sign up".
fetch("/api/auth/me").then((r) => {
  if (!r.ok) return;
  document.querySelectorAll(".guest").forEach((el) => el.classList.add("hidden"));
  document.querySelectorAll(".member").forEach((el) => el.classList.remove("hidden"));
}).catch(() => {});
