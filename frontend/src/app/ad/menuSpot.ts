// Where the timeline's + menu goes: centred above the + that opened it, kept inside the bar.
// The page can be zoomed (the Large and Larger text sizes): getBoundingClientRect gives zoomed pixels, while
// offsetWidth and style.left/top are in CSS pixels, so the screen distances are divided by the zoom first.
type Box = { left: number; top: number; width: number };

export function menuSpot(plus: Box, bar: Box, barCssWidth: number, menuW: number, menuH: number): { left: number; top: number } {
  const z = barCssWidth ? bar.width / barCssWidth : 1;
  const left = Math.min(Math.max(8, (plus.left - bar.left + plus.width / 2) / z - menuW / 2), barCssWidth - menuW - 8);
  const top = Math.max(8 - bar.top / z, (plus.top - bar.top) / z - menuH - 8);
  return { left, top };
}
