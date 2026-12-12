// The live preview must time things like the final video: the expected values are what the backend's
// assemble.caption_chunks / cue_time return for the same lines.
import { describe, expect, it } from "vitest";
import type { Project } from "../model";
import { captionChunks, cueTime, fromAd, totalFrames } from "./fromAd";

const LINE = "W ki tekhou zouz, compression au choix m3a el baggy Hares te7sebhomlek b 79 DT. Enzel taw 3adi commande: 7adhernalkom stock mo7taram, ama el kemeya ma7douda";
const near = (got: [string, number, number][], want: [string, number, number][]) => {
  expect(got.map((c) => c[0])).toEqual(want.map((c) => c[0]));
  got.forEach((c, k) => { expect(c[1]).toBeCloseTo(want[k][1], 2); expect(c[2]).toBeCloseTo(want[k][2], 2); });
};

describe("the live preview's timing", () => {
  it("cuts subtitles like the backend", () => {
    near(captionChunks(LINE, 9.92), [["W ki tekhou zouz", 0.0, 1.132], ["compression au choix", 1.132, 2.463], ["m3a el baggy Hares", 2.463, 3.662],
      ["te7sebhomlek b 79 DT", 3.662, 5.06], ["Enzel taw 3adi commande", 5.06, 6.658], ["7adhernalkom stock mo7taram", 6.658, 8.522],
      ["ama el kemeya", 8.522, 9.387], ["ma7douda", 9.387, 9.92]]);
    near(captionChunks("بـ 49 دينار برك، الباقي عليك", 3), [["بـ 49 دينار برك", 0, 1.778], ["الباقي عليك", 1.778, 3]]);
  });

  it("puts a price label on its word", () => {
    expect(cueTime(LINE, "79 DT", 9.92)).toBeCloseTo(4.642, 2);
    expect(cueTime(LINE, "", 9.92)).toBe(0);
  });

  it("gives each scene its voice plus a breath, then the end card", () => {
    const P = {
      id: "x", brand: "Hares", photos: [], end_card: true, captions: true,
      script: { actor_prompt: "", lines: [{ text: "Baggy b 49 DT", converted: "a.mp3", duration: 2.0 }],
        scenes: [{ type: "broll", line: 0, image_prompt: "", motion_prompt: "", overlay: "49 DT", cue: "49 DT", duration: 3, image: "i.jpg", clip: "c.mp4" }] },
    } as unknown as Project;
    const ad = fromAd(P, (r) => `/files/x/${r}`, true, { "c.mp4": 1.5 });
    expect(ad.scenes[0].frames).toBe(64);            // (2.0 + 0.12) s at 30 fps
    expect(ad.scenes[0].clipFrames).toBe(45);        // the clip is shorter: it holds its last frame
    expect(ad.end).toMatchObject({ brand: "Hares", offer: "49 DT", cta: "Commandi tawa", frames: 30 });
    expect(totalFrames(ad)).toBe(94);
  });
});
