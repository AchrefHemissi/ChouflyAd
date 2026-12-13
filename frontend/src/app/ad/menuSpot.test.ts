import { describe, expect, it } from "vitest";
import { menuSpot } from "./menuSpot";

describe("menuSpot", () => {
  it("puts the menu centred above its + with no zoom", () => {
    // bar 1000 px wide at (100, 500); the + 20 px wide at x 500..520, y 600; menu 200 x 100
    expect(menuSpot({ left: 500, top: 600, width: 20 }, { left: 100, top: 500, width: 1000 }, 1000, 200, 100)).toEqual({ left: 310, top: -8 });
  });
  it("lands on the same + when the page is zoomed (the Large text size)", () => {
    const z = 1.25;   // the same layout, every screen distance 1.25 times bigger
    const at = menuSpot({ left: 500 * z, top: 600 * z, width: 20 * z }, { left: 100 * z, top: 500 * z, width: 1000 * z }, 1000, 200, 100);
    expect(at.left).toBeCloseTo(310); expect(at.top).toBeCloseTo(-8);
  });
  it("stays inside the bar", () => {
    expect(menuSpot({ left: 105, top: 600, width: 20 }, { left: 100, top: 500, width: 1000 }, 1000, 200, 100).left).toBe(8);
    expect(menuSpot({ left: 1090, top: 600, width: 20 }, { left: 100, top: 500, width: 1000 }, 1000, 200, 100).left).toBe(792);
  });
});
