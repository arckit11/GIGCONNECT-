/* GigConnect progressive enhancement. Every page also works without it. */
(() => {
  "use strict";
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const csrf = $('meta[name="csrf-token"]').content;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function el(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, v));
    node.append(...children);
    return node;
  }

  /* ---------- toasts ---------- */
  const toasts = $(".toasts");
  function armToast(node) {
    const close = () => node.remove();
    $("button", node).addEventListener("click", close);
    if (!node.classList.contains("error")) setTimeout(close, 6000);
  }
  function toast(text, kind = "info") {
    const node = el("div", { class: `toast ${kind}` }, el("span", {}, text),
      el("button", { type: "button", "aria-label": "Dismiss" }, "×"));
    toasts.append(node);
    armToast(node);
  }
  $$(".toast").forEach(armToast);

  /* ---------- mobile nav ---------- */
  const menu = $(".menu-btn");
  const nav = $("#nav");
  function setMenu(open) {
    nav.classList.toggle("open", open);
    menu.setAttribute("aria-expanded", String(open));
  }
  menu.addEventListener("click", () => setMenu(!nav.classList.contains("open")));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") setMenu(false); });

  /* ---------- staggered scroll reveal ---------- */
  const observer = "IntersectionObserver" in window && !reducedMotion
    ? new IntersectionObserver((entries) => entries.forEach((entry) => {
        if (!entry.isIntersecting) return;
        entry.target.classList.add("in");
        observer.unobserve(entry.target);
      }), { threshold: 0.18, rootMargin: "0px 0px -8% 0px" })
    : null;
  function reveal(root = document) {
    $$("[data-reveal]", root).forEach((node) => (observer ? observer.observe(node) : node.classList.add("in")));
  }
  reveal();

  $$("[data-year]").forEach((node) => { node.textContent = new Date().getFullYear(); });

  /* ---------- live filtering ---------- */
  const filterForm = $("form[data-live]");
  if (filterForm) {
    const results = $(filterForm.dataset.live);
    let timer, controller;

    async function load(url) {
      controller?.abort();
      controller = new AbortController();
      results.classList.add("loading");
      try {
        const response = await fetch(url, { headers: { "X-Partial": "1" }, signal: controller.signal });
        if (!response.ok) throw new Error(response.status);
        results.innerHTML = await response.text();   // server-rendered and escaped
        history.replaceState(null, "", url);
        reveal(results);
        results.classList.remove("loading");
      } catch (error) {
        if (error.name === "AbortError") return;
        results.classList.remove("loading");
        toast("Couldn't update the results. Check your connection.", "error");
      }
    }
    function apply() {
      const params = new URLSearchParams();
      new FormData(filterForm).forEach((value, key) => { if (value) params.append(key, value); });
      load(`${filterForm.getAttribute("action")}?${params}`);
    }
    filterForm.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(apply, 250); });
    filterForm.addEventListener("submit", (e) => { e.preventDefault(); clearTimeout(timer); apply(); });
    results.addEventListener("click", (e) => {
      const link = e.target.closest(".pager a");
      if (!link || e.ctrlKey || e.metaKey) return;
      e.preventDefault();
      load(link.href).then(() => filterForm.scrollIntoView({ block: "start" }));
    });
  }

  /* ---------- save / unsave a freelancer ---------- */
  document.addEventListener("submit", async (e) => {
    const form = e.target.closest("form[data-save]");
    if (!form) return;
    e.preventDefault();
    const button = $("button", form);
    button.disabled = true;
    try {
      const response = await fetch(form.action, {
        method: "POST",
        headers: { "X-CSRF-Token": csrf, "X-Requested-With": "fetch" },
      });
      if (!response.ok) throw new Error(response.status);
      const { saved } = await response.json();
      button.setAttribute("aria-pressed", String(saved));
      toast(saved ? "Saved to your dashboard." : "Removed from saved.", "success");
    } catch (error) {
      toast("Couldn't save that. Please reload and try again.", "error");
    } finally {
      button.disabled = false;
    }
  });

  /* ---------- confirmation dialog ---------- */
  const dialog = $("dialog.confirm");
  $$("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      if (form.dataset.confirmed) return;
      e.preventDefault();
      $("p", dialog).textContent = form.dataset.confirm;
      dialog.returnValue = "";
      dialog.addEventListener("close", () => {
        if (dialog.returnValue !== "yes") return;
        form.dataset.confirmed = "1";
        form.requestSubmit();
      }, { once: true });
      dialog.showModal();
    });
  });

  /* ---------- password helpers ---------- */
  $$("[data-reveal-password]").forEach((button) => button.addEventListener("click", () => {
    const input = button.previousElementSibling;
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.textContent = show ? "Hide" : "Show";
  }));
  $$("[data-strength]").forEach((input) => {
    const meter = $("meter.strength", input.form);
    input.addEventListener("input", () => {
      const v = input.value;
      meter.value = v.length < 8 ? Math.min(1, v.length) :
        1 + [v.length >= 12, /[a-z]/.test(v) && /[A-Z]/.test(v), /\d/.test(v) && /[^A-Za-z0-9]/.test(v)]
          .filter(Boolean).length;
    });
  });

  /* ---------- username availability ---------- */
  const username = $("[data-username]");
  if (username) {
    const hint = $("[data-username-hint]");
    let timer;
    username.addEventListener("input", () => {
      clearTimeout(timer);
      hint.textContent = "";
      const value = username.value.trim();
      if (value.length < 3) return;
      timer = setTimeout(async () => {
        try {
          const response = await fetch(`/api/username-available?u=${encodeURIComponent(value)}`);
          if (!response.ok || value !== username.value.trim()) return;
          const data = await response.json();
          hint.textContent = data.reason;
          hint.className = `hint ${data.available ? "good" : "bad"}`;
        } catch (e) { /* the server validates on submit anyway */ }
      }, 300);
    });
  }

  /* ---------- character counters ---------- */
  $$("textarea[maxlength]:not(.composer textarea)").forEach((area) => {
    const counter = el("small", { class: "counter muted" });
    const update = () => { counter.textContent = `${area.value.length} / ${area.maxLength}`; };
    area.after(counter);
    area.addEventListener("input", update);
    update();
  });

  /* ---------- skill chips ---------- */
  $$("input[data-tags]").forEach((source) => {
    let tags = source.value.split(",").map((s) => s.trim()).filter(Boolean);
    const entry = el("input", { type: "text", maxlength: "30", "aria-label": "Add a skill", placeholder: "Add a skill" });
    const list = el("span", { class: "tag-list" });
    const box = el("span", { class: "tag-box" }, list, entry);
    source.type = "hidden";
    source.after(box);

    function render() {
      source.value = tags.join(",");
      list.replaceChildren(...tags.map((tag, i) => {
        const remove = el("button", { type: "button", "aria-label": `Remove ${tag}` }, "×");
        remove.addEventListener("click", (e) => { e.preventDefault(); tags.splice(i, 1); changed(); });
        return el("span", { class: "tag" }, tag, remove);
      }));
    }
    function changed() {
      render();
      source.dispatchEvent(new Event("input", { bubbles: true }));
    }
    function commit() {
      entry.value.split(",").map((s) => s.trim()).filter(Boolean).forEach((value) => {
        if (tags.length < 12 && !tags.some((t) => t.toLowerCase() === value.toLowerCase())) tags.push(value);
      });
      entry.value = "";
      changed();
    }
    entry.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === ",") { e.preventDefault(); commit(); }
      else if (e.key === "Backspace" && !entry.value) { tags.pop(); changed(); }
    });
    entry.addEventListener("blur", () => { if (entry.value.trim()) commit(); });
    render();
  });

  /* ---------- warn about unsaved changes ---------- */
  $$("form[data-dirty-check]").forEach((form) => {
    let dirty = false;
    form.addEventListener("input", () => { dirty = true; });
    form.addEventListener("submit", () => { dirty = false; });
    window.addEventListener("beforeunload", (e) => { if (dirty) e.preventDefault(); });
  });

  /* ---------- chat ---------- */
  const chat = $("[data-chat]");
  if (chat) {
    const url = chat.dataset.chat;
    const form = $(".composer");
    const area = $("textarea", form);
    let last = Number(chat.dataset.last);
    const seen = new Set($$("li[data-id]", chat).map((li) => Number(li.dataset.id)));
    const clock = new Intl.DateTimeFormat(undefined, { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
    const toBottom = () => { chat.scrollTop = chat.scrollHeight; };
    $$("time", chat).forEach((t) => { t.textContent = clock.format(new Date(t.dateTime)); });
    toBottom();

    function append(message) {
      if (seen.has(message.id)) return;
      seen.add(message.id);
      $(".placeholder", chat)?.remove();
      chat.append(el("li", { class: message.mine ? "mine" : "theirs", "data-id": message.id },
        el("p", {}, message.body),
        el("time", { datetime: message.at }, clock.format(new Date(message.at)))));
    }

    let polling = false;
    async function poll() {
      if (polling || document.hidden) return;
      polling = true;
      try {
        const response = await fetch(`${url}?after=${last}`);
        if (response.ok) {
          const { messages } = await response.json();
          const pinned = chat.scrollHeight - chat.scrollTop - chat.clientHeight < 60;
          messages.forEach((m) => { append(m); last = Math.max(last, m.id); });
          if (messages.length && pinned) toBottom();
        }
      } catch (e) { /* retry on the next tick */ }
      polling = false;
    }
    setInterval(poll, 4000);
    document.addEventListener("visibilitychange", poll);

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const body = area.value.trim();
      if (!body) return;
      const button = $("button", form);
      button.disabled = true;
      try {
        const response = await fetch(url, {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
          body: JSON.stringify({ body }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error);
        append(data);   // `last` only advances via poll, so nothing in between is skipped
        area.value = "";
        toBottom();
      } catch (error) {
        toast(error.message || "Message not sent.", "error");
      } finally {
        button.disabled = false;
        area.focus();
      }
    });
    area.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); }
    });
  }

  /* ---------- unread badge ---------- */
  if ("signedIn" in document.body.dataset) {
    const badge = $("[data-unread]");
    setInterval(async () => {
      if (document.hidden) return;
      try {
        const response = await fetch("/api/unread");
        if (!response.ok) return;
        const { unread } = await response.json();
        badge.textContent = unread;
        badge.hidden = !unread;
      } catch (e) { /* offline */ }
    }, 15000);
  }
})();
