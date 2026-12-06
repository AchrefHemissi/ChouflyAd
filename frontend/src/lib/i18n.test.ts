import { describe, expect, it } from "vitest";
import { errText, setLang, t } from "./i18n";
import { I18N } from "./texts";

describe("t()", () => {
  it("falls back to French, then to the key", () => {
    setLang("en");
    expect(t("my_ads")).toBe(I18N.en.my_ads);
    expect(t("no_such_key_anywhere")).toBe("no_such_key_anywhere");
  });

  it("fills {placeholders}", () => {
    setLang("fr");
    expect(t("step_of", { n: 3 })).toBe("Étape 3 sur 7");
  });

  it("uses the _one / _zero forms when they exist", () => {
    setLang("fr");
    expect(t("make_n_images", { n: 1 })).toBe("Créer l'image");
    expect(t("make_n_images", { n: 4 })).toBe("Créer 4 images");
    expect(t("ads_left", { n: 0 })).toBe("pas encore assez pour une pub");
    expect(t("ads_left", { n: 3 })).toBe("environ 3 pubs");
  });

  it("switches <html lang/dir> with the language", () => {
    setLang("ar");
    expect([document.documentElement.lang, document.documentElement.dir]).toEqual(["ar", "rtl"]);
    setLang("fr");
    expect([document.documentElement.lang, document.documentElement.dir]).toEqual(["fr", "ltr"]);
  });
});

describe("errText()", () => {
  it("turns a server error code into a sentence, with its reference", () => {
    setLang("fr");
    const s = errText({ code: "offline", ref: "3f9a1c2e" });
    expect(s.startsWith(t("err_offline"))).toBe(true);
    expect(s).toContain("3f9a1c2e");
  });

  it("uses the generic sentence for an unknown code", () => {
    setLang("fr");
    expect(errText({ code: "nothing_like_this" })).toBe(t("err_unexpected"));
  });
});
