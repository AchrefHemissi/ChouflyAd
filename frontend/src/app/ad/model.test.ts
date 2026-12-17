import { describe, expect, it } from "vitest";
import { batchCosts, offerState, wrongPictures, type Project, type Scene } from "./model";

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

describe("Copilot's paid button (#86)", () => {
  const ad = (...scenes: Scene[]) => ({ script: { lines: [], scenes }, actor: { image: "", st: "idle", err: "" } }) as unknown as Project;
  const all = { action: "pictures" } as const, clips = { action: "clips" } as const;

  it("is busy while the pictures are made, then done, even if a product shot waits for a video", () => {
    expect(offerState(ad(scene("talking"), scene("broll")), {}, all)).toBe("ready");
    expect(offerState(ad(scene("talking", { st_image: "running" }), scene("broll")), {}, all, true)).toBe("running");
    expect(offerState(ad(scene("talking", { image: "a.jpg", st_image: "done" }), scene("broll")), {}, all, true)).toBe("done");
  });
  it("can be pressed again when pictures are still missing after a failure", () => {
    expect(offerState(ad(scene("talking", { st_image: "error" })), {}, all, true)).toBe("ready");
  });
  it("stays busy between two videos, while the product shot's picture is made", () => {
    const first = scene("talking", { image: "a.jpg", clip: "a.mp4", st_clip: "done" });
    expect(offerState(ad(first, scene("broll", { st_image: "running" })), {}, clips, true)).toBe("running");
    expect(offerState(ad(first, scene("broll", { image: "b.jpg", clip: "b.mp4" })), {}, clips, true)).toBe("done");
  });
  it("never offers the same scene, actor or place twice once made", () => {
    const one = { action: "clip", scene: 1 } as const, P = ad(scene("talking", { image: "a.jpg", clip: "a.mp4", st_clip: "done" }));
    expect(offerState(P, {}, one)).toBe("ready");            // a new video of it, asked for: to press
    expect(offerState(P, {}, one, true)).toBe("done");
    expect(offerState(ad(scene("talking", { st_clip: "error" })), {}, one, true)).toBe("ready");
    expect(offerState({ ...P, actor: { image: "x", st: "done", err: "" } }, {}, { action: "new_actor" }, true)).toBe("done");
  });
});

describe("a picture where the product looks wrong (#90)", () => {
  const check = { fr: "f", en: "e", ar: "a" };
  const P = { script: { lines: [], scenes: [scene("talking", { image: "a.jpg" }), scene("broll", { image: "b.jpg", check }),
    scene("broll", { image: "c.jpg", clip: "c.mp4", check }), scene("broll", { check })] } } as unknown as Project;
  it("asks before filming it: all the videos still to make, or the ones asked for", () => {
    expect(wrongPictures(P)).toEqual([1]);                       // not the one already filmed, nor one with no picture
    expect(wrongPictures(P, [2])).toEqual([2]);                  // filming it again
    expect(wrongPictures(P, [0])).toEqual([]);
  });
});
