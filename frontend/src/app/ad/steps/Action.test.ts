import { describe, expect, it } from "vitest";
import { SECS_PER_ACTION, actionsIn } from "./Action";

describe("the Scenario card counts the movements", () => {
  it.each([
    ["", 0],
    ["smiles", 1],
    ["By the shop window, smiling, he shows the product", 1],
    ["smiles, then turns around. Walks away", 3],
    ["elle sourit puis se tourne", 2],
    ["تضحك، تورّي السوم ثم تدور", 2],
  ])("%s -> %i", (text, n) => expect(actionsIn(text)).toBe(n));
  it("allows one action per 2.5 seconds", () => expect(Math.floor(7 / SECS_PER_ACTION)).toBe(2));
});
