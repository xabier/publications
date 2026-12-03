/* Landing pages (p/{slug}/): the audio player of the "Listen" section.
 *
 * build_pages.py writes, for each audio file of a publication (narration, podcast):
 *
 *   <div class="ap" id="listen-audio" data-file="audio/....m4b" data-duration="3768.65" data-label="Audio narration">
 *     <audio controls preload="none" src="..."></audio>
 *     <ol class="ap-chapter-list"><li><a href="....m4b#t=194" data-t="194.825">...</a></li></ol>
 *   </div>
 *
 * Without JavaScript that is already a working player (the browser's own).
 * This script replaces the browser controls with one consistent player:
 *   - chapters: list, marks on the timeline, previous / next
 *   - skip back 15 s / forward 30 s, playback speed (remembered)
 *   - remembers where you stopped, per file, and resumes there
 *   - a small bar docked at the bottom while you scroll the rest of the page
 *   - lock-screen / headphone / media-key controls (Media Session)
 *   - nothing is downloaded until you press play
 * Positions and speed are kept in this browser only (localStorage); nothing is sent anywhere.
 */
(function () {
  "use strict";

  var RATES = [0.75, 1, 1.25, 1.5, 1.75, 2];
  var BACK = 15, FWD = 30;
  var ICON = {
    play: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 5.1v13.8a.6.6 0 0 0 .92.5l10.6-6.9a.6.6 0 0 0 0-1L8.92 4.6a.6.6 0 0 0-.92.5z"/></svg>',
    pause: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="6.5" y="5" width="4" height="14" rx=".8"/><rect x="13.5" y="5" width="4" height="14" rx=".8"/></svg>'
  };
  var players = [];
  var active = null;   // the player last started
  var dock = null;

  function store(key, value) {
    try {
      if (value === undefined) return window.localStorage.getItem(key);
      if (value === null) window.localStorage.removeItem(key);
      else window.localStorage.setItem(key, String(value));
    } catch (e) { /* private mode, storage disabled: just don't remember */ }
    return null;
  }

  function clock(sec) {
    sec = Math.max(0, Math.floor(sec || 0));
    var h = Math.floor(sec / 3600), m = Math.floor(sec % 3600 / 60), s = sec % 60;
    return (h ? h + ":" + (m < 10 ? "0" : "") : "") + m + ":" + (s < 10 ? "0" : "") + s;
  }

  function el(tag, cls, html) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (html !== undefined) n.innerHTML = html;
    return n;
  }

  function button(cls, text, label) {
    var b = el("button", cls, text);
    b.type = "button";
    if (label) { b.setAttribute("aria-label", label); b.title = label; }
    return b;
  }

  function Player(root) {
    var self = this;
    var audio = root.querySelector("audio");
    var file = root.getAttribute("data-file") || audio.getAttribute("src");
    var label = root.getAttribute("data-label") || "Audio";
    var known = parseFloat(root.getAttribute("data-duration")) || 0;
    var posKey = "ap:pos:" + file;
    var pending = null;      // position to jump to once the file is open
    var lastSave = 0, counted = false, dragging = false, chapterNow = -2;

    var chapters = Array.prototype.map.call(root.querySelectorAll(".ap-chapter-list a[data-t]"), function (a) {
      var name = a.querySelector(".ap-ch-name");
      return { t: parseFloat(a.getAttribute("data-t")) || 0, link: a, item: a.parentNode,
               title: (name || a).textContent.trim() };
    });

    function duration() { return isFinite(audio.duration) && audio.duration > 0 ? audio.duration : known; }
    function now() { return pending !== null ? pending : audio.currentTime || 0; }
    function chapterAt(t) {
      var i = -1;
      for (var k = 0; k < chapters.length; k++) if (t + 0.25 >= chapters[k].t) i = k;
      return i;
    }

    // ---- controls
    var ui = el("div", "ap-ui");
    var playBtn = button("ap-play", ICON.play, "Play");
    var nowLine = el("p", "ap-now");
    var seek = el("input", "ap-seek");
    seek.type = "range"; seek.min = 0; seek.max = Math.max(1, Math.round(duration())); seek.step = 1; seek.value = 0;
    seek.setAttribute("aria-label", label + ": position");
    var ticks = el("div", "ap-ticks");
    ticks.setAttribute("aria-hidden", "true");
    var bar = el("div", "ap-bar");
    bar.appendChild(seek); bar.appendChild(ticks);
    var tNow = el("span", "ap-t-now", "0:00");
    var tEnd = el("span", "ap-t-end", clock(duration()));
    var times = el("div", "ap-times");
    times.appendChild(tNow); times.appendChild(tEnd);
    var backBtn = button("ap-btn ap-back", "&minus;" + BACK + " s", "Back " + BACK + " seconds");
    var fwdBtn = button("ap-btn ap-fwd", "+" + FWD + " s", "Forward " + FWD + " seconds");
    var prevBtn = button("ap-btn ap-prev", "&lsaquo; Chapter", "Previous chapter");
    var nextBtn = button("ap-btn ap-next", "Chapter &rsaquo;", "Next chapter");
    var rate = el("select", "ap-rate");
    rate.setAttribute("aria-label", "Playback speed");
    rate.title = "Playback speed";
    RATES.forEach(function (r) {
      var o = el("option", "", r + "&times;");
      o.value = r;
      rate.appendChild(o);
    });
    var resume = el("p", "ap-resume");
    resume.hidden = true;
    var error = el("p", "ap-error");
    error.hidden = true;
    error.setAttribute("role", "alert");

    var top = el("div", "ap-top");
    var main = el("div", "ap-main");
    main.appendChild(nowLine); main.appendChild(bar); main.appendChild(times);
    top.appendChild(playBtn); top.appendChild(main);
    var row = el("div", "ap-controls");
    row.appendChild(backBtn); row.appendChild(fwdBtn);
    if (chapters.length > 1) { row.appendChild(prevBtn); row.appendChild(nextBtn); }
    var speed = el("label", "ap-speed", '<span>Speed</span> ');
    speed.appendChild(rate);
    row.appendChild(speed);
    ui.appendChild(top); ui.appendChild(row); ui.appendChild(resume); ui.appendChild(error);
    audio.parentNode.insertBefore(ui, audio.nextSibling);
    audio.controls = false;
    audio.removeAttribute("controls");
    root.classList.add("ap-ready");

    if (duration() > 0) {
      chapters.forEach(function (c, i) {
        if (!i || c.t <= 0) return;
        var mark = el("span");
        mark.style.left = (c.t / duration() * 100) + "%";
        ticks.appendChild(mark);
      });
    }

    // ---- state -> screen
    function render() {
      var t = now(), d = duration();
      if (!dragging) seek.value = Math.round(t);
      var shown = dragging ? parseFloat(seek.value) : t;
      seek.style.setProperty("--ap-p", (d ? Math.min(100, shown / d * 100) : 0) + "%");
      tNow.textContent = clock(shown);
      tEnd.textContent = d ? "\u2212" + clock(Math.max(0, d - shown)) : "";
      tEnd.title = d ? "Total " + clock(d) : "";
      var i = chapterAt(shown);
      seek.setAttribute("aria-valuetext", clock(shown) + " of " + clock(d) + (i >= 0 ? ", " + chapters[i].title : ""));
      if (i !== chapterNow) {
        chapterNow = i;
        chapters.forEach(function (c, k) {
          if (k === i) { c.item.classList.add("is-current"); c.link.setAttribute("aria-current", "true"); }
          else { c.item.classList.remove("is-current"); c.link.removeAttribute("aria-current"); }
        });
        nowLine.textContent = i >= 0 ? chapters[i].title : "";
        nowLine.hidden = i < 0;
        prevBtn.disabled = false;
        nextBtn.disabled = i >= chapters.length - 1;
      }
      if (active === self && dock) dock.render();
    }

    function renderPlay() {
      var playing = !audio.paused && !audio.ended;
      playBtn.innerHTML = playing ? ICON.pause : ICON.play;
      playBtn.setAttribute("aria-label", playing ? "Pause" : "Play");
      playBtn.title = playing ? "Pause" : "Play";
      root.classList.toggle("is-playing", playing);
      if (active === self && dock) dock.render();
    }

    function save(force) {
      var t = now(), d = duration(), stamp = Date.now();
      if (!force && stamp - lastSave < 5000) return;
      lastSave = stamp;
      if (t > 5 && (!d || t < d - 15)) store(posKey, Math.floor(t));
      else store(posKey, null);
    }

    // ---- actions
    function seekTo(t) {
      t = Math.max(0, Math.min(duration() ? duration() - 0.25 : t, t));
      if (audio.readyState > 0) { audio.currentTime = t; pending = null; }
      else pending = t;
      resume.hidden = true;
      render();
      save(true);
      position();
    }

    function play() {
      players.forEach(function (p) { if (p !== self) p.pause(); });
      active = self;
      error.hidden = true;
      resume.hidden = true;
      root.classList.add("is-loading");
      var p = audio.play();
      if (p && p.catch) p.catch(function () { root.classList.remove("is-loading"); renderPlay(); });
      session();
      if (dock) dock.attach(self);
      if (!counted && window.goatcounter && window.goatcounter.count) {
        counted = true;
        window.goatcounter.count({ path: "play/" + file, title: label, event: true });
      }
    }

    function toggle() { if (audio.paused || audio.ended) play(); else audio.pause(); }

    function chapterStep(dir) {
      var t = now(), i = chapterAt(t);
      if (dir < 0) seekTo(i > 0 && t - chapters[i].t < 3 ? chapters[i - 1].t : (i >= 0 ? chapters[i].t : 0));
      else if (i < chapters.length - 1) seekTo(chapters[i + 1].t);
    }

    // ---- lock screen, headphones, media keys
    function session() {
      if (!("mediaSession" in navigator) || !window.MediaMetadata) return;
      var sec = root.closest(".pub-listen") || root;
      var art = sec.getAttribute("data-artwork");
      try {
        navigator.mediaSession.metadata = new window.MediaMetadata({
          title: sec.getAttribute("data-title") || document.title,
          artist: sec.getAttribute("data-artist") || "",
          album: label,
          artwork: art ? [{ src: new URL(art, location.href).href }] : []
        });
        var acts = {
          play: play,
          pause: function () { audio.pause(); },
          seekbackward: function (d) { seekTo(now() - (d && d.seekOffset || BACK)); },
          seekforward: function (d) { seekTo(now() + (d && d.seekOffset || FWD)); },
          seekto: function (d) { if (d && typeof d.seekTime === "number") seekTo(d.seekTime); },
          previoustrack: chapters.length > 1 ? function () { chapterStep(-1); } : null,
          nexttrack: chapters.length > 1 ? function () { chapterStep(1); } : null
        };
        Object.keys(acts).forEach(function (k) {
          try { navigator.mediaSession.setActionHandler(k, acts[k]); } catch (e) {}
        });
      } catch (e) {}
    }
    function position() {
      if (active !== self || !("mediaSession" in navigator) || !navigator.mediaSession.setPositionState) return;
      var d = duration();
      if (!d || audio.readyState === 0) return;
      try {
        navigator.mediaSession.setPositionState({ duration: d, playbackRate: audio.playbackRate,
                                                  position: Math.min(d, audio.currentTime) });
      } catch (e) {}
    }

    // ---- wiring
    playBtn.addEventListener("click", toggle);
    backBtn.addEventListener("click", function () { seekTo(now() - BACK); });
    fwdBtn.addEventListener("click", function () { seekTo(now() + FWD); });
    prevBtn.addEventListener("click", function () { chapterStep(-1); });
    nextBtn.addEventListener("click", function () { chapterStep(1); });
    seek.addEventListener("input", function () { dragging = true; render(); });
    seek.addEventListener("change", function () { dragging = false; seekTo(parseFloat(seek.value)); });
    rate.addEventListener("change", function () {
      var r = parseFloat(rate.value) || 1;
      store("ap:rate", r);
      players.forEach(function (p) { p.setRate(r); });
    });
    chapters.forEach(function (c) {
      c.link.setAttribute("href", "#" + root.id);   // without JS the link opens the file at that time
      c.link.addEventListener("click", function (e) {
        e.preventDefault();
        seekTo(c.t);
        if (audio.paused) play();
      });
    });

    audio.addEventListener("loadedmetadata", function () {
      seek.max = Math.max(1, Math.round(duration()));
      audio.playbackRate = parseFloat(rate.value) || 1;
      if (pending !== null) { audio.currentTime = Math.min(pending, Math.max(0, duration() - 1)); pending = null; }
      render();
    });
    audio.addEventListener("timeupdate", function () { render(); save(false); });
    audio.addEventListener("seeked", function () { render(); position(); });
    ["play", "playing", "pause"].forEach(function (ev) { audio.addEventListener(ev, renderPlay); });
    audio.addEventListener("playing", function () { root.classList.remove("is-loading"); position(); });
    audio.addEventListener("waiting", function () { root.classList.add("is-loading"); });
    audio.addEventListener("canplay", function () { root.classList.remove("is-loading"); });
    audio.addEventListener("pause", function () { root.classList.remove("is-loading"); save(true); });
    audio.addEventListener("ratechange", position);
    audio.addEventListener("ended", function () {
      store(posKey, null);
      renderPlay();
      if (dock) dock.render();
    });
    audio.addEventListener("error", function () {
      if (!audio.error) return;
      root.classList.remove("is-loading");
      error.innerHTML = "This browser could not play the file. ";
      var a = el("a", "", "Download it instead");
      a.href = audio.currentSrc || audio.getAttribute("src");
      a.setAttribute("download", "");
      error.appendChild(a);
      error.appendChild(document.createTextNode("."));
      error.hidden = false;
      renderPlay();
    });

    // ---- public
    this.root = root; this.audio = audio; this.label = label; this.ui = ui;
    this.play = play;
    this.pause = function () { if (!audio.paused) audio.pause(); };
    this.toggle = toggle;
    this.seekTo = seekTo;
    this.skip = function (d) { seekTo(now() + d); };
    this.now = now; this.duration = duration;
    this.chapterTitle = function () { var i = chapterAt(now()); return i >= 0 ? chapters[i].title : ""; };
    this.playing = function () { return !audio.paused && !audio.ended; };
    this.setRate = function (r) {
      rate.value = String(r);
      audio.defaultPlaybackRate = r;
      audio.playbackRate = r;
    };
    this.save = function () { if (audio.readyState > 0 || pending !== null) save(true); };

    // ---- start: remembered speed and position
    var r0 = parseFloat(store("ap:rate"));
    this.setRate(RATES.indexOf(r0) >= 0 ? r0 : 1);
    var p0 = parseFloat(store(posKey));
    if (p0 > 5 && (!known || p0 < known - 15)) {
      pending = p0;
      resume.innerHTML = "Resumes at " + clock(p0) + ", where you stopped. ";
      var again = button("ap-link", "Start from the beginning");
      again.addEventListener("click", function () { seekTo(0); store(posKey, null); });
      resume.appendChild(again);
      resume.hidden = false;
    }
    render();
    renderPlay();
  }

  // ---- the bar docked at the bottom of the window while the player is out of sight
  function Dock() {
    var self = this, player = null, offscreen = false, closed = false, seen = null;
    var bar = el("div", "ap-dock");
    bar.hidden = true;
    bar.setAttribute("role", "region");
    bar.setAttribute("aria-label", "Audio player");
    var line = el("div", "ap-dock-line", "<span></span>");
    var playBtn = button("ap-play ap-dock-play", ICON.play, "Play");
    var text = el("a", "ap-dock-text");
    text.href = "#listen";
    var title = el("span", "ap-dock-title"), sub = el("span", "ap-dock-sub");
    text.appendChild(title); text.appendChild(sub);
    var back = button("ap-btn", "&minus;" + BACK + " s", "Back " + BACK + " seconds");
    var fwd = button("ap-btn", "+" + FWD + " s", "Forward " + FWD + " seconds");
    var close = button("ap-dock-close", "&times;", "Pause and hide this bar");
    bar.appendChild(line); bar.appendChild(playBtn); bar.appendChild(text);
    bar.appendChild(back); bar.appendChild(fwd); bar.appendChild(close);
    document.body.appendChild(bar);

    playBtn.addEventListener("click", function () { if (player) player.toggle(); });
    back.addEventListener("click", function () { if (player) player.skip(-BACK); });
    fwd.addEventListener("click", function () { if (player) player.skip(FWD); });
    close.addEventListener("click", function () { closed = true; if (player) player.pause(); show(); });

    if ("IntersectionObserver" in window) {
      seen = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) { if (player && e.target === player.ui) offscreen = !e.isIntersecting; });
        show();
      });
    }

    function show() {
      var on = !!player && offscreen && !closed;
      if (bar.hidden === !on) return;
      bar.hidden = !on;
      document.body.classList.toggle("ap-has-dock", on);
    }

    this.attach = function (p) {
      closed = false;
      if (player === p) { show(); return; }
      if (seen && player) seen.unobserve(player.ui);
      player = p;
      offscreen = false;
      text.href = "#" + p.root.id;
      if (seen) seen.observe(p.ui);
      self.render();
    };
    this.render = function () {
      if (!player) return;
      var playing = player.playing(), d = player.duration(), t = player.now();
      playBtn.innerHTML = playing ? ICON.pause : ICON.play;
      playBtn.setAttribute("aria-label", playing ? "Pause" : "Play");
      title.textContent = player.chapterTitle() || player.label;
      sub.textContent = clock(t) + " / " + clock(d) + (player.chapterTitle() ? " \u00b7 " + player.label : "");
      line.firstChild.style.width = (d ? Math.min(100, t / d * 100) : 0) + "%";
    };
  }

  // ---- start
  Array.prototype.forEach.call(document.querySelectorAll(".ap"), function (root) {
    if (root.querySelector("audio")) players.push(new Player(root));
  });
  if (!players.length) return;
  dock = new Dock();

  // "Listen" tiles and any other link to a player (#listen-audio, #listen-podcast): scroll there and play
  document.addEventListener("click", function (e) {
    var a = e.target.closest ? e.target.closest('a.res[href^="#listen"]') : null;
    if (!a) return;
    var id = a.getAttribute("href").slice(1);
    var target = id === "listen" ? players[0] : players.filter(function (p) { return p.root.id === id; })[0];
    if (target && !target.playing()) target.play();
  });

  // keep the position when the tab is closed or the phone locks
  function saveAll() { players.forEach(function (p) { p.save(); }); }
  window.addEventListener("pagehide", saveAll);
  document.addEventListener("visibilitychange", function () { if (document.hidden) saveAll(); });
})();
