// The soft orange glow behind the page drifts lazily toward the cursor.
// It only moves for a real mouse (not touch). It moves only when the visitor
// moves the mouse, never on its own, so it stays on with "reduced motion" too,
// just slower. Windows turns that setting on whenever "Animation effects" is off.
(function () {
  const glow = document.querySelector(".glow");
  if (!glow) return;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Where the glow's centre sits when the cursor is away (its CSS position).
  const home = () => {
    const r = glow.getBoundingClientRect();
    return { x: r.left + r.width / 2, y: r.top + r.height / 2 };
  };
  let start = home();
  glow.classList.add("follow");

  let pos = { ...start }, target = { ...start }, running = false;
  const EASE = reduced ? 0.03 : 0.06; // lower = lazier

  function frame() {
    pos.x += (target.x - pos.x) * EASE;
    pos.y += (target.y - pos.y) * EASE;
    glow.style.transform = `translate(${pos.x}px, ${pos.y}px) translate(-50%, -50%)`;
    if (Math.abs(target.x - pos.x) + Math.abs(target.y - pos.y) > 0.5) requestAnimationFrame(frame);
    else running = false;
  }
  function go(x, y) {
    target = { x, y };
    if (!running) { running = true; requestAnimationFrame(frame); }
  }

  glow.style.transform = `translate(${pos.x}px, ${pos.y}px) translate(-50%, -50%)`;
  addEventListener("pointermove", (e) => { if (e.pointerType === "mouse") go(e.clientX, e.clientY); }, { passive: true });
  document.documentElement.addEventListener("mouseleave", () => go(start.x, start.y));
  addEventListener("resize", () => {
    glow.classList.remove("follow"); glow.style.transform = "";
    start = home(); glow.classList.add("follow"); go(start.x, start.y);
  });
})();
