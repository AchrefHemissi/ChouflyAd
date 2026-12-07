import { afterEach, describe, expect, it, vi } from "vitest";
import { toast, useToasts } from "./toast";

describe("toast()", () => {
  afterEach(() => { vi.runOnlyPendingTimers(); vi.useRealTimers(); });

  it("shows the same message once, and keeps it while it repeats", () => {
    vi.useFakeTimers();
    toast("Something went wrong", true);
    vi.advanceTimersByTime(5000);
    toast("Something went wrong", true);   // a failing poll, a second call failing at once
    expect(useToasts.getState().list).toHaveLength(1);
    vi.advanceTimersByTime(5000);           // 10 s after the first: the repeat kept it up
    expect(useToasts.getState().list).toHaveLength(1);
    vi.advanceTimersByTime(2000);
    expect(useToasts.getState().list).toHaveLength(0);
  });

  it("still stacks different messages", () => {
    vi.useFakeTimers();
    toast("Saved");
    toast("Photo removed");
    expect(useToasts.getState().list.map((x) => x.msg)).toEqual(["Saved", "Photo removed"]);
  });
});
