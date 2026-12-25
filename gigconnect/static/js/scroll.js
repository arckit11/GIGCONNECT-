/* Lenis smooth scrolling on the landing page. */
import Lenis from "https://unpkg.com/lenis@1.3.23/dist/lenis.mjs";

if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
  const lenis = new Lenis({ duration: 1.15, smoothWheel: true, touchMultiplier: 1.5 });
  const raf = (time) => { lenis.raf(time); requestAnimationFrame(raf); };
  requestAnimationFrame(raf);
}
