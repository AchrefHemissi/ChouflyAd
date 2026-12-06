// chouflyAd · display settings (text size, animations), kept in this browser and applied on <html> before the
// page draws, so there is no flash. The app has one look: dark. Settings > Appearance changes the rest.
(function () {
  var KEY = "chouflyDisplay", DEF = { size: "m", motion: "on" };
  function get() {
    var d = {}; try { d = JSON.parse(localStorage.getItem(KEY) || "{}") || {}; } catch (_) {}
    return { size: d.size || DEF.size, motion: d.motion || DEF.motion };
  }
  function apply(d) {
    d = d || get();
    var r = document.documentElement;
    r.setAttribute("data-theme", "dark");
    if (d.size === "m") r.removeAttribute("data-size"); else r.setAttribute("data-size", d.size);
    if (d.motion === "off") r.setAttribute("data-motion", "off"); else r.removeAttribute("data-motion");
  }
  function set(k, v) {
    var d = get(); d[k] = v;
    try { localStorage.setItem(KEY, JSON.stringify(d)); } catch (_) {}
    apply(d);
  }
  window.addEventListener("storage", function (e) { if (e.key === KEY) apply(); });   // other tabs follow
  window.DISPLAY = { get: get, set: set, apply: apply };
  apply();
})();
