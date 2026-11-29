// chouflyAd · display settings (mode, text size, animations), kept in this browser and applied on <html>
// before the page draws, so there is no flash. Settings > Appearance changes them through window.DISPLAY.
(function () {
  var KEY = "chouflyDisplay", DEF = { theme: "dark",   // the working area opens dark; Light stays one click away
              size: "m", motion: "on" };
  var mq = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  function get() {
    var d = {}; try { d = JSON.parse(localStorage.getItem(KEY) || "{}") || {}; } catch (_) {}
    if (d.theme === "contrast") d.theme = "light";   // a mode that no longer exists
    return { theme: d.theme || DEF.theme, size: d.size || DEF.size, motion: d.motion || DEF.motion };
  }
  function apply(d) {
    d = d || get();
    var r = document.documentElement;
    var th = d.theme === "auto" ? (mq && mq.matches ? "dark" : "light") : d.theme;
    if (th === "light") r.removeAttribute("data-theme"); else r.setAttribute("data-theme", th);
    if (d.size === "m") r.removeAttribute("data-size"); else r.setAttribute("data-size", d.size);
    if (d.motion === "off") r.setAttribute("data-motion", "off"); else r.removeAttribute("data-motion");
  }
  function set(k, v) {
    var d = get(); d[k] = v;
    try { localStorage.setItem(KEY, JSON.stringify(d)); } catch (_) {}
    apply(d);
  }
  if (mq && mq.addEventListener) mq.addEventListener("change", function () { apply(); });
  window.addEventListener("storage", function (e) { if (e.key === KEY) apply(); });   // other tabs follow
  window.DISPLAY = { get: get, set: set, apply: apply };
  apply();
})();
