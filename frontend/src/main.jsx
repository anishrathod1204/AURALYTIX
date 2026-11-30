import React from "react";
import ReactDOM from "react-dom/client";
import Lenis from "lenis";
import { gsap } from "gsap";
import App from "./App";
import "./index.css";

const lenis = new Lenis({ duration: 1.05, smoothWheel: true });
function raf(time) {
  lenis.raf(time);
  requestAnimationFrame(raf);
}
requestAnimationFrame(raf);
gsap.defaults({ ease: "power2.out", duration: 0.45 });

ReactDOM.createRoot(document.getElementById("root")).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
