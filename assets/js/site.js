/* Beyond the Stars — progressive enhancement only.
   Loaded in <head> (small, synchronous) so the "js" class is set before first
   paint; everything that touches the DOM waits for DOMContentLoaded. */
(function () {
  "use strict";

  var root = document.documentElement;
  root.classList.add("js");

  var reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  function onReady() {
    revealOnScroll();
    headerState();
    heroParallax();
    mobileMenu();
  }

  /* Text emerges gently as it enters the viewport. */
  function revealOnScroll() {
    var items = document.querySelectorAll(".reveal");
    if (!("IntersectionObserver" in window)) {
      items.forEach(function (el) { el.classList.add("is-visible"); });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          io.unobserve(entry.target);
        }
      });
    }, { rootMargin: "0px 0px -12% 0px", threshold: 0.15 });
    items.forEach(function (el) { io.observe(el); });
  }

  /* A faint black backing behind the header once the page has moved. */
  function headerState() {
    var header = document.querySelector(".masthead");
    if (!header) return;
    var update = function () {
      header.classList.toggle("is-scrolled", window.scrollY > 40);
    };
    update();
    window.addEventListener("scroll", update, { passive: true });
  }

  /* The sky recedes a little more slowly than the text. */
  function heroParallax() {
    var sky = document.querySelector(".sky--hero");
    var hero = document.querySelector(".hero");
    if (!sky || !hero) return;
    var ticking = false;
    var apply = function () {
      ticking = false;
      if (reduceMotion.matches) {
        sky.style.transform = "";
        return;
      }
      var y = Math.min(window.scrollY, hero.offsetHeight);
      sky.style.transform = "translate3d(0," + (y * 0.22).toFixed(1) + "px,0)";
    };
    window.addEventListener("scroll", function () {
      if (!ticking) {
        ticking = true;
        window.requestAnimationFrame(apply);
      }
    }, { passive: true });
    apply();
  }

  /* Full-screen navigation on small screens.
     While the overlay is open it behaves as a modal: everything outside the
     header is inert, Tab / Shift+Tab cycle through the visible header controls
     (wordmark, Close, the three links), Escape closes it and returns focus to
     the toggle. Following a link, the wordmark, or widening the viewport
     closes it and releases the scroll lock and the inert state. */
  function mobileMenu() {
    var header = document.querySelector(".masthead");
    var toggle = document.querySelector(".menu-toggle");
    var nav = document.getElementById("site-nav");
    if (!header || !toggle || !nav) return;
    var small = window.matchMedia("(max-width: 760px)");
    var outside = Array.prototype.filter.call(document.body.children, function (el) {
      return el !== header && el.tagName !== "SCRIPT";
    });

    var isOpen = function () { return nav.classList.contains("is-open"); };

    var controls = function () {
      return Array.prototype.filter.call(
        header.querySelectorAll("a[href], button"),
        function (el) { return el.getClientRects().length > 0; }
      );
    };

    /* The overlay becomes visible through a CSS transition; focus the first
       link as soon as it can actually take focus (normally at once). */
    var focusFirstLink = function (attempt) {
      var first = nav.querySelector("a");
      if (!first || !isOpen()) return;
      first.focus();
      if (document.activeElement !== first && attempt < 30) {
        window.requestAnimationFrame(function () { focusFirstLink(attempt + 1); });
      }
    };

    var setOpen = function (open, restoreFocus) {
      toggle.setAttribute("aria-expanded", open ? "true" : "false");
      nav.classList.toggle("is-open", open);
      document.body.classList.toggle("menu-open", open);
      outside.forEach(function (el) {
        if (open) el.setAttribute("inert", "");
        else el.removeAttribute("inert");
      });
      if (open) {
        focusFirstLink(0);
      } else if (restoreFocus) {
        toggle.focus();
      }
    };

    toggle.addEventListener("click", function () {
      setOpen(!isOpen(), true);
    });
    header.addEventListener("click", function (e) {
      if (isOpen() && e.target.closest("a")) setOpen(false, false);
    });
    document.addEventListener("keydown", function (e) {
      if (!isOpen()) return;
      if (e.key === "Escape") {
        e.preventDefault();
        setOpen(false, true);
        return;
      }
      if (e.key !== "Tab") return;
      var list = controls();
      if (!list.length) return;
      var index = list.indexOf(document.activeElement);
      var next;
      if (e.shiftKey) next = index <= 0 ? list[list.length - 1] : list[index - 1];
      else next = index === -1 || index === list.length - 1 ? list[0] : list[index + 1];
      e.preventDefault();
      next.focus();
    });
    small.addEventListener("change", function () {
      if (isOpen()) setOpen(false, false);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", onReady);
  } else {
    onReady();
  }
})();
