// The soft orange glow behind the page drifts lazily toward the cursor (web/js/glow.js).
// It only moves for a real mouse (not touch). It moves only when the visitor moves the mouse, never on its
// own, so it stays on with "reduced motion" too, just slower. Returns a function that stops it.
export function followGlow(glow: HTMLElement): () => void {
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Where the glow's centre sits when the cursor is away (its CSS position).
  const home = () => {
    const r = glow.getBoundingClientRect();
    return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
  };
  let start = home();
  glow.classList.add("follow");

  let pos = { ...start }, target = { ...start }, running = false, raf = 0;
  const EASE = reduced ? 0.03 : 0.06; // lower = lazier
  const place = () => { glow.style.transform = `translate(${pos.x}px, ${pos.y}px) translate(-50%, -50%)`; };

  function frame() {
    pos.x += (target.x - pos.x) * EASE;
    pos.y += (target.y - pos.y) * EASE;
    place();
    if (Math.abs(target.x - pos.x) + Math.abs(target.y - pos.y) > 0.5) raf = requestAnimationFrame(frame);
    else running = false;
  }
  function go(x: number, y: number) {
    target = { x, y };
    if (!running) { running = true; raf = requestAnimationFrame(frame); }
  }

  place();
  const onMove = (e: PointerEvent) => { if (e.pointerType === "mouse") go(e.clientX, e.clientY); };
  const onLeave = () => go(start.x, start.y);
  const onResize = () => {
    glow.classList.remove("follow"); glow.style.transform = "";
    start = home(); glow.classList.add("follow"); go(start.x, start.y);
  };
  addEventListener("pointermove", onMove, { passive: true });
  document.documentElement.addEventListener("mouseleave", onLeave);
  addEventListener("resize", onResize);
  return () => {
    cancelAnimationFrame(raf);
    removeEventListener("pointermove", onMove);
    document.documentElement.removeEventListener("mouseleave", onLeave);
    removeEventListener("resize", onResize);
  };
}
