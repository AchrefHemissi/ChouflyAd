import { describe, expect, it } from "vitest";
import { batchCosts, type Project, type Scene } from "./model";

const scene = (type: Scene["type"], more: Partial<Scene> = {}): Scene =>
  ({ type, line: null, image_prompt: "", motion_prompt: "", overlay: "", duration: 3, ...more });

describe("what 'make every picture' costs, by the server's rules", () => {
  // the anchor, two talking scenes that share its picture, a product shot waiting for the clip before it,
  // and a product shot of its own
  const P = { script: { lines: [], scenes: [scene("talking"), scene("talking"), scene("talking"), scene("broll"), scene("broll")] } } as unknown as Project;
  const cfg = { credits: { scene_image: 10, image_options: 1 } };

  it("charges the anchor and the free-standing product shot only", () => {
    const b = batchCosts(P, cfg);
    expect(b.imgPrice(1)).toBe(0);                 // shares the anchor's picture
    expect(b.waits(3)).toBe(true);                 // starts from the talking clip before it
    expect(b.imgCost).toBe(20);                    // not 5 x 10: what the server really charges
  });
});
