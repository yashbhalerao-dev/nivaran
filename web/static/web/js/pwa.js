if ("serviceWorker" in navigator && location.protocol !== "file:") {
  window.addEventListener("load", () => { navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => { /* optional feature */ }); });
}

import { flash } from "./core.js";
flash();
