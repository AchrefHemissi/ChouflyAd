import { describe, expect, it } from "vitest";
import { adPath, cardOfPath, fromOldHash, href } from "./nav";

describe("old /app# links open the same screen", () => {
  it.each([
    ["", null],
    ["#", null],
    ["#settings", "settings"],
    ["#/actors/new", "actors/new"],
    ["#brands/12", "brands/12"],
    ["#abc123", "ads/abc123"],
    ["#abc123/3", "ads/abc123/voice"],
    ["#/abc123/7/", "ads/abc123/video"],
    ["#abc123/6", "ads/abc123/video"],
    ["#abc123/99", "ads/abc123"],
  ])("%s -> %s", (hash, screen) => expect(fromOldHash(hash)).toBe(screen));
});

describe("addresses", () => {
  it("names the card", () => expect(adPath("abc", "voice")).toBe("ads/abc/voice"));
  it("reads the old steps' names as cards", () => { expect(cardOfPath("product")).toBe("product"); expect(cardOfPath("script")).toBe("text"); expect(cardOfPath("scenes")).toBe("video"); expect(cardOfPath("actor")).toBe("actor"); });
  it("leaves the card out when there is none", () => expect(adPath("abc", null)).toBe("ads/abc"));
  it("puts the screen under /app", () => { expect(href("")).toBe("/app"); expect(href("settings")).toBe("/app/settings"); });
});
