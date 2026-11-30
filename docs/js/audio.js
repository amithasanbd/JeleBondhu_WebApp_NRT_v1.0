/* JeleBondhu — read-aloud. Uses a recorded/synthesised file when the audio manifest has one, otherwise the device's own speech voice.
   Bangla texts are machine drafts until a native speaker has reviewed them (see config/reason_codes.json). */
(function () {
  "use strict";
  var JB = (window.JB = window.JB || {});
  var A = (JB.audio = { items: {}, ready: null, queue: [], playing: null, status: "idle" });

  A.init = function () {
    if (A.ready) { return A.ready; }
    A.ready = fetch("assets/audio/audio_manifest.json").then(function (r) { return r.json(); }).then(function (m) {
      (m.items || []).forEach(function (it) { A.items[it.id] = it; }); A.reviewed = !!m.native_review_done; return m;
    }).catch(function () { return null; });
    return A.ready;
  };
  A.stop = function () {
    A.queue = [];
    if (A.playing) { try { A.playing.pause(); } catch (e) { /* ignore */ } A.playing = null; }
    if (window.speechSynthesis) { window.speechSynthesis.cancel(); }
    A.status = "idle"; document.dispatchEvent(new CustomEvent("jb:audio", { detail: "idle" }));
  };
  function voiceFor(lang) {
    if (!window.speechSynthesis) { return null; }
    var vs = window.speechSynthesis.getVoices() || [], want = lang === "bn" ? ["bn-BD", "bn-IN", "bn"] : ["en-IN", "en-GB", "en-US", "en"];
    for (var i = 0; i < want.length; i++) { for (var j = 0; j < vs.length; j++) { if (vs[j].lang && vs[j].lang.replace("_", "-").indexOf(want[i]) === 0) { return vs[j]; } } }
    return null;
  }
  function playOne(entry, done) {
    var lang = JB.lang, file = entry.id && A.items[entry.id] && A.items[entry.id].files && A.items[entry.id].files[lang];
    var text = entry.text || (entry.id && A.items[entry.id] && A.items[entry.id].text && A.items[entry.id].text[lang]) || "";
    if (file) {
      var au = new Audio("assets/audio/" + file); A.playing = au; au.onended = done; au.onerror = function () { speak(); }; au.play().catch(speak); return;
    }
    speak();
    function speak() {
      if (!window.speechSynthesis || !text) { done("nospeech"); return; }
      var v = voiceFor(lang);
      if (!v && lang === "bn") { done("novoice"); return; }          /* never read Bangla with a foreign voice */
      var u = new SpeechSynthesisUtterance(text); u.lang = v ? v.lang : (lang === "bn" ? "bn-BD" : "en-GB"); if (v) { u.voice = v; } u.rate = 0.9;
      u.onend = function () { done(); }; u.onerror = function () { done("error"); }; window.speechSynthesis.speak(u);
    }
  }
  /* entries: [{id, text}] — plays them one after another; resolves with "ok" or a reason why not */
  A.say = function (entries) {
    A.stop(); A.queue = entries.slice(); A.status = "playing"; document.dispatchEvent(new CustomEvent("jb:audio", { detail: "playing" }));
    return A.init().then(function () {
      return new Promise(function (resolve) {
        var problem = null;
        (function next(err) {
          if (err) { problem = err; }
          var e = A.queue.shift();
          if (!e || A.status !== "playing") { A.status = "idle"; document.dispatchEvent(new CustomEvent("jb:audio", { detail: "idle" })); resolve(problem || "ok"); return; }
          if (problem === "novoice" || problem === "nospeech") { A.queue = []; next(); return; }
          playOne(e, next);
        })();
      });
    });
  };
  if (window.speechSynthesis) { window.speechSynthesis.onvoiceschanged = function () { /* voices load late on some phones */ }; }
})();
