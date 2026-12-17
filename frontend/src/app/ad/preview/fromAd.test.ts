// The live preview must time things like the final video: the expected values are what the backend's
// assemble.caption_chunks / cue_time return for the same lines.
import { describe, expect, it } from "vitest";
import type { Project } from "../model";
import { captionChunks, cueTime, fromAd, places, totalFrames } from "./fromAd";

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

  it("keeps the label and subtitles off the face like the backend", () => {
    // assemble.places() for the same faces
    expect(places(null, true)).toEqual([0.35, 0.7]);
    expect(places(null, false)).toEqual([0.1, 0.7]);
    expect(places([0.08, 0.32], true)).toEqual([0.35, 0.7]);
    expect(places([0.3, 0.6], true)).toEqual([0.1, 0.7]);
    expect(places([0.05, 0.9], true)).toEqual([0.1, 0.78]);
    expect(places([0.55, 0.8], false)).toEqual([0.1, 0.78]);
  });

  it("plays the voices with the server's loudness, and the sounds under them at its volumes", () => {
    const P = {
      id: "x", brand: "Hares", photos: [], end_card: true,
      preview: { ambience: "/api/preview/ambience/street", ambience_volume: 0.18, music: "", music_volume: 0.12, brand: "Hares shop", logo: "/l.png", watermark: true },
      script: { actor_prompt: "", lines: [
        { text: "a", converted: "a.mp3", duration: 1, gain: { of: "a.mp3", db: 6 } },
        { text: "b", converted: "b.mp3", duration: 1, gain: { of: "old.mp3", db: 9 } },     // measured on an older file: ignored
      ], scenes: [{ type: "talking", line: 0, image: "i.jpg", overlay: "", face: { of: "i.jpg", band: [0.3, 0.6] } },
                  { type: "talking", line: 1, image: "j.jpg", overlay: "" }] },
    } as unknown as Project;
    const ad = fromAd(P, (r) => `/files/x/${r}`, false);
    expect(ad.scenes[0].volume).toBeCloseTo(1);                    // the loudest boost plays at full volume…
    expect(ad.scenes[1].volume).toBeCloseTo(Math.pow(10, -6 / 20)); // …and the others keep their distance to it
    expect(ad.scenes[0].labelY).toBe(0.1);                          // the face band is used
    expect(ad.beds).toEqual([{ src: "/api/preview/ambience/street", volume: expect.closeTo(0.18 * Math.pow(10, -6 / 20)), fadeIn: 12 }]);
    expect(ad.end).toMatchObject({ brand: "Hares shop", logo: "/l.png" });
    expect(ad.watermark).toBe(true);
  });
});

