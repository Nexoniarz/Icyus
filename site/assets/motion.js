/* Icyus motion: the small bits CSS can't do alone.
   - The ripple: pressing a button, card, menu row or navigation item spreads a soft circle
     out from where you pressed.
   - One after another: children of an element with data-ic-arrive come in one by one when it
     scrolls into view.
   Both stay still when the system asks for less motion. Load it once with
   <script src="motion.js" defer></script>; it needs nothing else. */
(() => {
  "use strict";
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  const PRESSABLE = ".nv-button, .nv-card--interactive, .nv-menu__item, .nv-nav__item, .nv-chip, [data-ic-ripple]";

  document.addEventListener("pointerdown", (event) => {
    if (still.matches || event.button !== 0) return;
    const target = event.target.closest(PRESSABLE);
    if (!target || target.disabled || target.getAttribute("aria-disabled") === "true") return;
    const box = target.getBoundingClientRect();
    const x = event.clientX - box.left, y = event.clientY - box.top;
    // big enough to reach the farthest corner from the press
    const size = 2 * Math.hypot(Math.max(x, box.width - x), Math.max(y, box.height - y));
    if (getComputedStyle(target).position === "static") target.style.position = "relative";
    target.style.isolation = "isolate";
    target.style.overflow = "hidden";
    const wave = document.createElement("span");
    wave.className = "ic-wave";
    wave.setAttribute("aria-hidden", "true");
    wave.style.setProperty("--ic-wave-x", x + "px");
    wave.style.setProperty("--ic-wave-y", y + "px");
    wave.style.setProperty("--ic-wave-size", size + "px");
    target.append(wave);
    const release = () => {
      wave.classList.add("ic-wave--out");
      wave.addEventListener("animationend", (e) => { if (e.animationName === "ic-wave-out") wave.remove(); });
      setTimeout(() => wave.remove(), 1500); // in case the animation never ends (hidden tab)
    };
    addEventListener("pointerup", release, { once: true });
    addEventListener("pointercancel", release, { once: true });
  }, { passive: true });

  const arrive = (group) => {
    const children = [...group.children];
    if (still.matches) return;
    children.forEach((child, i) => { child.classList.add("ic-pending"); child.style.setProperty("--ic-index", Math.min(i, 12)); });
    const seen = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        seen.disconnect();
        for (const child of children) { child.classList.remove("ic-pending"); child.classList.add("ic-shown"); }
      }
    }, { threshold: 0 });
    seen.observe(group);
    // never leave anything hidden: if the group hasn't come in after a while, show it anyway
    setTimeout(() => { if (children.some((c) => c.classList.contains("ic-pending")) && group.getBoundingClientRect().top < innerHeight) {
      seen.disconnect(); for (const child of children) { child.classList.remove("ic-pending"); child.classList.add("ic-shown"); } } }, 1200);
  };
  const start = () => document.querySelectorAll("[data-ic-arrive]").forEach(arrive);
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
