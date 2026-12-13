import { describe, expect, it } from "vitest";
import { previewWidth } from "./fit";

// a box in a page zoomed 1.1: its CSS size is 714 x 541, getBoundingClientRect says 1.1 times more
function box(w: number, h: number, zoom = 1.1): HTMLElement {
  const el = document.createElement("div");
  Object.defineProperty(el, "clientWidth", { value: w });
  Object.defineProperty(el, "clientHeight", { value: h });
  el.getBoundingClientRect = () => ({ width: w * zoom, height: h * zoom } as DOMRect);
  return el;
}

describe("previewWidth", () => {
  it("fits the video in its box in CSS pixels, never in zoomed ones", () => {
    expect(previewWidth(box(714, 541))).toBe(304);          // 541 * 9 / 16, not 334 (the zoomed height)
    expect((previewWidth(box(714, 541)) * 16) / 9).toBeLessThanOrEqual(541);
  });
  it("is held by a narrow box, and never below 160", () => {
    expect(previewWidth(box(250, 900))).toBe(250);
    expect(previewWidth(box(100, 100))).toBe(160);
  });
});
