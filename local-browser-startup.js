"use strict";

(() => {
  const mount = document.querySelector("#mount");
  const manual = document.querySelector("#show-connection");
  const observer = new MutationObserver(checkConnection);

  function openBrowser() {
    observer.disconnect();
    mount.inert = false;
    document.querySelector("#browser-startup").hidden = true;
  }
  function checkConnection() {
    const connected = Array.from(mount.querySelectorAll("h3")).some(
      heading => heading.textContent === "Connected to Neo4j"
    );
    if (connected) openBrowser();
  }
  manual.addEventListener("click", () => {
    openBrowser();
    mount.querySelector('[data-testid="connect"]')?.focus();
  });
  observer.observe(mount, {childList: true, subtree: true, characterData: true});
  checkConnection();
})();
