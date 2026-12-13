(function () {
  if (!("serviceWorker" in navigator)) return;

  var isLocalhost =
    location.hostname === "localhost" || location.hostname === "127.0.0.1";
  if (location.protocol !== "https:" && !isLocalhost) return;

  var offlineRow = document.getElementById("offline-row");
  var offlineStatus = document.getElementById("offline-status");
  var checkBtn = document.getElementById("btn-check-update");
  if (offlineRow) {
    offlineRow.hidden = false;
  }

  var swReg = null;
  var pendingUserReload = false;
  var reloaded = false;
  var toastHost = null;

  function setStatus(text) {
    if (offlineStatus) offlineStatus.textContent = text;
  }

  function triggerReload() {
    if (reloaded) return;
    pendingUserReload = true;
    if (swReg && swReg.waiting) {
      swReg.waiting.postMessage({ type: "SKIP_WAITING" });
    } else {
      reloaded = true;
      window.location.reload();
    }
  }

  function showUpdateToast() {
    if (toastHost) return;
    toastHost = document.createElement("div");
    toastHost.id = "sw-update-toast";
    var shadow = toastHost.attachShadow({ mode: "open" });

    var style = document.createElement("style");
    style.textContent =
      ":host{all:initial;position:fixed;left:max(16px,env(safe-area-inset-left));bottom:max(16px,env(safe-area-inset-bottom));z-index:2000;max-width:calc(100vw - 32px);font-family:system-ui,-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif}" +
      ".toast{display:flex;align-items:center;gap:10px;padding:10px 12px;border-radius:12px;background:#111111;color:#f0f0f0;border:1px solid #2e2e2e;box-shadow:0 10px 30px rgba(0,0,0,0.35);font-size:13px;line-height:1.35}" +
      "@media(prefers-color-scheme:light){.toast{background:#f6f5f0;color:#1f2328;border-color:#d8d5c9;box-shadow:0 10px 28px rgba(0,0,0,0.16)}}" +
      ".msg{flex:1;min-width:0}" +
      ".reload{border:0;border-radius:8px;padding:6px 11px;font-size:12px;font-weight:600;cursor:pointer;background:#e07a3c;color:#140903;white-space:nowrap}" +
      "@media(prefers-color-scheme:light){.reload{background:#8b2500;color:#ffffff}}" +
      ".dismiss{border:0;background:transparent;color:inherit;opacity:0.7;cursor:pointer;font-size:16px;line-height:1;padding:2px 4px;border-radius:6px}" +
      ".dismiss:hover{opacity:1}";

    var box = document.createElement("div");
    box.className = "toast";
    box.setAttribute("role", "status");
    box.setAttribute("aria-live", "polite");

    var msg = document.createElement("span");
    msg.className = "msg";
    msg.textContent = "New version available · Có phiên bản mới";

    var reloadBtn = document.createElement("button");
    reloadBtn.type = "button";
    reloadBtn.className = "reload";
    reloadBtn.textContent = "Reload / Cập nhật";
    reloadBtn.addEventListener("click", triggerReload);

    var closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "dismiss";
    closeBtn.setAttribute("aria-label", "Dismiss update notification");
    closeBtn.textContent = "\u00d7";
    closeBtn.addEventListener("click", function () {
      if (toastHost && toastHost.parentNode) {
        toastHost.parentNode.removeChild(toastHost);
      }
      toastHost = null;
    });

    box.appendChild(msg);
    box.appendChild(reloadBtn);
    box.appendChild(closeBtn);
    shadow.appendChild(style);
    shadow.appendChild(box);
    document.body.appendChild(toastHost);
  }

  function runUpdateCheck(manual) {
    if (!swReg) return;
    if (manual) {
      setStatus("Checking for updates…");
      if (checkBtn) checkBtn.disabled = true;
    }
    swReg.update().catch(function () {});
    var target = swReg.active || navigator.serviceWorker.controller;
    if (target) {
      target.postMessage({ type: "CHECK_UPDATES" });
    } else if (manual && checkBtn) {
      checkBtn.disabled = false;
    }
  }

  navigator.serviceWorker.addEventListener("controllerchange", function () {
    if (pendingUserReload && !reloaded) {
      reloaded = true;
      window.location.reload();
    }
  });

  navigator.serviceWorker.addEventListener("message", function (event) {
    var data = event.data || {};
    if (data.type === "OFFLINE_READY") {
      setStatus("Ready offline · Sẵn sàng ngoại tuyến");
    } else if (data.type === "UPDATE_AVAILABLE") {
      setStatus("New version ready · Có bản mới");
      showUpdateToast();
    } else if (data.type === "CHECK_RESULT") {
      if (checkBtn) checkBtn.disabled = false;
      if (data.offline) {
        setStatus("Offline · Ngoại tuyến");
      } else if (data.updated) {
        setStatus("New version ready · Có bản mới");
        showUpdateToast();
      } else {
        setStatus("Up to date · Đã mới nhất");
      }
    }
  });

  if (checkBtn) {
    checkBtn.addEventListener("click", function () {
      runUpdateCheck(true);
    });
  }

  window.addEventListener("load", function () {
    navigator.serviceWorker
      .register("./sw.js", { scope: "./", updateViaCache: "none" })
      .then(function (reg) {
        swReg = reg;
        if (reg.waiting && navigator.serviceWorker.controller) {
          setStatus("New version ready · Có bản mới");
          showUpdateToast();
        }
        reg.addEventListener("updatefound", function () {
          var worker = reg.installing;
          if (!worker) return;
          worker.addEventListener("statechange", function () {
            if (worker.state === "installed" && navigator.serviceWorker.controller) {
              setStatus("New version ready · Có bản mới");
              showUpdateToast();
            }
          });
        });
        return navigator.serviceWorker.ready;
      })
      .then(function () {
        setStatus("Ready offline · Sẵn sàng ngoại tuyến");
        if (navigator.onLine) {
          setTimeout(function () {
            runUpdateCheck(false);
          }, 1500);
        }
      })
      .catch(function () {
        setStatus("Offline cache unavailable");
      });
  });
})();
