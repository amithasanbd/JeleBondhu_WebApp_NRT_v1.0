/* JeleBondhu — offline support: registers the service worker and shows the connection state.
   Offline use shows the LAST DOWNLOADED advisory only while it is still inside its validity time (see JB.freshness). */
(function () {
  "use strict";
  var JB = (window.JB = window.JB || {});
  JB.offline = {
    init: function () {
      var bar = document.getElementById("offline-banner");
      function upd() { if (bar) { bar.hidden = navigator.onLine !== false; } document.dispatchEvent(new CustomEvent("jb:online", { detail: navigator.onLine !== false })); }
      window.addEventListener("online", upd); window.addEventListener("offline", upd); upd();
      if ("serviceWorker" in navigator && (location.protocol === "https:" || location.hostname === "localhost" || location.hostname === "127.0.0.1")) {
        navigator.serviceWorker.register("service-worker.js").catch(function (e) { console.warn("service worker not registered", e); });
      }
    }
  };
})();
