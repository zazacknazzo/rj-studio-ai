import { announce, dialog, main } from "./ui.js";

// Only compare editable records in memory. Search, login and one-time codes
// are never drafts. Studio has its own version-aware exit flow.
const editor = "#ag-editor, #ag-contact, #at-edit, #care-task-form, #user, form:has(.care-form)";
const cancelButton = '[data-action="close"], .ag-heading button, #ag-back, #ag-instead, [data-at="return"], .care-form ~ footer [data-back]';
function values(form) {
  return JSON.stringify(Array.from(form.elements)
    .filter(n => n.name && n.type !== "password" && n.type !== "hidden")
    .map(n => [n.name, n.type === "checkbox" || n.type === "radio" ? n.checked : n.value]));
}

function watchEditors() {
  const sources = new WeakMap();
  const prompt = document.createElement("dialog");
  prompt.className = "lv-discard";
  prompt.setAttribute("aria-labelledby", "lv-discard-title");
  prompt.innerHTML = `<h2 id="lv-discard-title">Descartar alterações?</h2>
    <p>Se sair agora, você perderá o que ainda não salvou.</p>
    <div class="decision"><button type="button" class="danger">Descartar</button>
      <button type="button" class="primary" autofocus>Continuar editando</button></div>`;
  let source, bypass;
  const dirty = root => root?.open && root.hasAttribute("data-unsaved");
  function update(root) {
    if (!root.open || !root.isConnected) {
      root.removeAttribute("data-unsaved");
      sources.delete(root);
      if (source === root) prompt.close();
      return;
    }
    const form = root.querySelector(editor);
    const last = sources.get(root);
    if (last?.form !== form) sources.set(root, {form, initial: form && values(form)});
    const changed = !!root.querySelector(".ag-review") ||
      !!form && (form.hasAttribute("data-ag-dirty") || values(form) !== sources.get(root).initial);
    root.toggleAttribute("data-unsaved", changed);
    if (source === root && !changed && !root.querySelector("form[data-edited]")) prompt.close();
  }

  function listen(root) {
    const observer = new MutationObserver(records => {
      if (records.some(r => r.type === "attributes" ||
          [...r.addedNodes, ...r.removedNodes].some(el => el.nodeType === 1 &&
            (el.matches("form, .ag-review, input, select, textarea") ||
             el.querySelector("form, .ag-review, input, select, textarea"))))) update(root);
    });
    observer.observe(root, {subtree: true, childList: true, attributes: true, attributeFilter:["open","data-ag-dirty"]});
    root.addEventListener("input", () => update(root));
    root.addEventListener("change", () => update(root));
    // A non-user closure (permission loss, session end, successful save)
    // must always win over this prompt.
    root.addEventListener("close", () => update(root));
    root.addEventListener("cancel", e => {
      if (root.inert) e.preventDefault();
      else if (dirty(root)) {
        e.preventDefault();
        e.stopImmediatePropagation();
        ask(root, () => root.close());
      }
    }, true);
    root.addEventListener("click", e => {
      if (!dirty(root) || bypass === root) return;
      const button = e.target.closest(cancelButton);
      const bounds = root.getBoundingClientRect();
      const backdrop = e.target === root && (e.clientX < bounds.left || e.clientX > bounds.right ||
        e.clientY < bounds.top || e.clientY > bounds.bottom);
      if (!button && !backdrop) return;
      if (button?.id === "ag-back" && root.querySelector(".ag-review")) return;
      e.stopImmediatePropagation();
      e.preventDefault();
      ask(root, () => button?.isConnected ? button.click() : root.close());
    }, true);
    update(root);
  }
  function ask(root, discard) {
    if (prompt.open || root.inert) return;
    const original = root.querySelector(editor + ", .ag-review, form[data-edited]");
    source = root;
    prompt.querySelector(".primary").onclick = () => prompt.close();
    prompt.querySelector(".danger").onclick = () => {
      prompt.close();
      if (!root.open || !root.isConnected || !original?.isConnected || root.inert) return;
      bypass = root;
      root.removeAttribute("data-unsaved");
      try { discard(); }
      finally { bypass = null; }
    };
    document.body.append(prompt);
    prompt.showModal();
  }
  prompt.onclose = () => {
    // A new confirmation may be open before the queued close event arrives.
    if (prompt.open) return;
    prompt.remove();
    source = null;
    prompt.querySelector(".danger").onclick = null;
  };
  listen(dialog);
  new MutationObserver(records => {
    for (const r of records)
      for (const node of r.addedNodes)
        if (node.matches?.("dialog.ag-dialog")) listen(node);
  }).observe(document.body, {childList:true});
  const changed = () => document.querySelector("dialog[open][data-unsaved], dialog[open]:has(form[data-edited])");
  window.addEventListener("beforeunload", event => {
    if (!changed() || !main.isConnected) return;
    event.preventDefault();
    event.returnValue = true;
  });
  window.addEventListener("hashchange", event => {
    const root = changed();
    if (!root || !main.isConnected || event.newURL !== location.href) return;
    event.stopImmediatePropagation();
    history.replaceState(null, "", event.oldURL);
    ask(root, () => {
      root.close();
      location.assign(event.newURL);
    });
  }, true);
}

function hints() {
  const tip = document.createElement("span");
  tip.className = "lv-tip";
  tip.setAttribute("aria-hidden","true");
  let timeout, anchor;
  const clear = () => {
    clearTimeout(timeout);
    tip.remove();
    anchor = null;
  };
  function point(e) {
    if (e.pointerType && e.pointerType !== "mouse") return;
    const btn = e.target.closest?.("button[aria-label], a[aria-label]");
    if (!btn || btn === anchor || btn.title || btn.textContent.trim() ||
        !btn.querySelector("svg") || (e.type === "focusin" && !btn.matches(":focus-visible"))) return;
    clear();
    anchor = btn;
    timeout = setTimeout(() => {
      if (!btn.isConnected) return;
      tip.textContent = btn.getAttribute("aria-label");
      (btn.closest("dialog") || document.body).append(tip);
      const b = btn.getBoundingClientRect(), t = tip.getBoundingClientRect();
      tip.style.left = Math.max(8, Math.min(b.left + (b.width - t.width)/2, innerWidth - t.width - 8)) + "px";
      tip.style.top = (b.bottom + t.height + 12 <= innerHeight ? b.bottom + 6 : b.top - t.height - 6) + "px";
    }, 480);
  }
  document.addEventListener("pointerover", point);
  document.addEventListener("focusin", point);
  for (const event of ["pointerout","focusout"]) document.addEventListener(event, e => {
    if (anchor && !anchor.contains(e.relatedTarget)) clear();
  });
  for (const event of ["scroll","pointerdown","keydown","close"])
    document.addEventListener(event, clear, true);

  document.addEventListener("click", async e => {
    const button = e.target.closest("[data-copy]");
    if (!button?.dataset.copy || button.disabled) return;
    const value = button.dataset.copy;
    button.disabled = true;
    try {
      await navigator.clipboard.writeText(value);
      if (button.isConnected) announce("Telefone copiado.");
    } catch {
      if (button.isConnected) announce("Não foi possível copiar. Selecione o telefone e copie manualmente.");
    } finally {
      button.disabled = false;
    }
  });
}

function viewport() {
  const screen = window.visualViewport;
  if (!screen) return;
  let frame;
  const reflow = () => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(() => {
      if (!main.isConnected) return;
      const root = document.documentElement;
      const keyboard = screen.scale === 1 && innerHeight - screen.height > 100;
      root.classList.toggle("lv-keyboard", keyboard);
      if (keyboard) {
        root.style.setProperty("--lv-height", screen.height + "px");
        root.style.setProperty("--lv-top", screen.offsetTop + "px");
        const field = document.activeElement;
        if (field?.closest("dialog:not(.ag-dialog)") && field.matches("input,textarea,select"))
          field.scrollIntoView({block:"nearest"});
      }
    });
  };
  screen.addEventListener("resize", reflow);
  screen.addEventListener("scroll", reflow);
  reflow();
}

export function installInteractions() {
  watchEditors();
  hints();
  viewport();
}
