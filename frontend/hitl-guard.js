/**
 * Pause before approving.
 * Keeps a button locked until the person has had the page open and in focus for a set time.
 *
 * It slows down quick clicks. It does not prove that anyone read the page, a user can
 * bypass it in their own browser, and it is not legal compliance. Check approvals on
 * your server too.
 *
 * <button data-review-guard data-review-ms="2500" data-review-task="TASK-1">Approve</button>
 * The older data-veritas-guard, -dwell and -task-id names still work.
 */
(function (window, document) {
  "use strict";
  if (window.ReviewGuard) return;
  const DEFAULT_MS = 2500;
  const mounted = new WeakSet();

  async function sha256(text) {
    if (!window.crypto || !crypto.subtle) return null; // only works on https pages
    const hash = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
    return "sha256:" + Array.from(new Uint8Array(hash), (b) => b.toString(16).padStart(2, "0")).join("");
  }

  function mount(button) {
    if (mounted.has(button)) return;
    mounted.add(button);
    const asked = parseInt(button.dataset.reviewMs || button.dataset.veritasDwell, 10);
    const needed = Number.isFinite(asked) && asked >= 0 ? asked : DEFAULT_MS;
    const taskId = button.dataset.reviewTask || button.dataset.veritasTaskId || null;

    const note = document.createElement("span");
    note.setAttribute("role", "status");
    note.style.cssText = "display:block;margin-top:6px;font:14px system-ui,sans-serif";
    button.insertAdjacentElement("afterend", note);
    const say = (text) => { if (note.textContent !== text) note.textContent = text; };

    let spent = 0, last = performance.now(), ready = false;
    button.disabled = true;

    button.addEventListener("click", async (event) => {
      if (!ready) { event.preventDefault(); event.stopImmediatePropagation(); return; }
      const detail = { task_id: taskId, oversight_mode: "HITL", operator_dwell_ms: Math.round(spent), approved_at: new Date().toISOString() };
      detail.record_hash = await sha256(JSON.stringify(detail));
      button.dispatchEvent(new CustomEvent("review:approved", { bubbles: true, detail }));
    }, true);

    const timer = setInterval(() => {
      const now = performance.now(), looking = document.visibilityState === "visible" && document.hasFocus();
      if (looking) spent += now - last;
      last = now;
      if (spent >= needed) {
        clearInterval(timer);
        ready = true;
        button.disabled = false;
        say("You can approve now.");
      } else say(looking ? "Please check the details first." : "Paused. Come back to this page to continue.");
    }, 100);
  }

  const scan = () => document.querySelectorAll("[data-review-guard],[data-veritas-guard]").forEach(mount);
  window.ReviewGuard = { mount, scan };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", scan); else scan();
  new MutationObserver(scan).observe(document.documentElement, { childList: true, subtree: true });
})(window, document);
