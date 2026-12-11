import { describe, expect, it } from "vitest";
import { fitFirst, mismatch, voiceGender } from "./voices";

describe("voice and actor", () => {
  it("reads ElevenLabs' gender labels", () => {
    expect(voiceGender({ voice_id: "a", name: "A", gender: "male" })).toBe("man");
    expect(voiceGender({ voice_id: "b", name: "B", gender: "female" })).toBe("woman");
    expect(voiceGender({ voice_id: "c", name: "C" })).toBe("");
    expect(voiceGender(null)).toBe("");
  });

  it("puts the actors that fit the voice first, keeping the order", () => {
    const list = [{ id: 1, gender: "man" }, { id: 2, gender: "woman" }, { id: 3, gender: "" }, { id: 4, gender: "woman" }];
    expect(fitFirst(list, "woman").map((x) => x.id)).toEqual([2, 4, 1, 3]);
    expect(fitFirst(list, "").map((x) => x.id)).toEqual([1, 2, 3, 4]);       // unknown voice: nothing moves
  });

  it("warns only when both are known and differ", () => {
    expect(mismatch("man", "woman")).toBe(true);
    expect(mismatch("man", "man")).toBe(false);
    expect(mismatch("", "woman")).toBe(false);
    expect(mismatch("man", "")).toBe(false);
  });
});
