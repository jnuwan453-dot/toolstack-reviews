/* ToolStack Reviews — share & copy-link buttons on tool cards.
   Buttons carry data-url (the tool's page on this site) and data-name.
   Copy: clipboard with a "Copied" confirmation. Share: native share sheet
   where available, otherwise a small menu of share links. */
(function () {
  "use strict";
  if (window.__toolstackShareLoaded) return;
  window.__toolstackShareLoaded = true;

  var openMenu = null;
  var openBtn = null;

  function closeMenu() {
    if (openMenu) {
      openMenu.remove();
      openMenu = null;
    }
    if (openBtn) {
      openBtn.setAttribute("aria-expanded", "false");
      openBtn = null;
    }
  }

  function shareLinks(url, name) {
    var u = encodeURIComponent(url);
    var title = name + " — ToolStack Reviews";
    var text = encodeURIComponent(title);
    return [
      { label: "X", href: "https://twitter.com/intent/tweet?url=" + u + "&text=" + text },
      { label: "Facebook", href: "https://www.facebook.com/sharer/sharer.php?u=" + u },
      { label: "LinkedIn", href: "https://www.linkedin.com/sharing/share-offsite/?url=" + u },
      { label: "WhatsApp", href: "https://wa.me/?text=" + encodeURIComponent(title + ": " + url) },
      { label: "Email", href: "mailto:?subject=" + text + "&body=" + encodeURIComponent("I thought you might find this tool profile useful: " + url) }
    ];
  }

  function showMenu(btn, url, name) {
    closeMenu();
    var menu = document.createElement("div");
    menu.className = "share-menu";
    menu.setAttribute("role", "menu");
    shareLinks(url, name).forEach(function (item) {
      var a = document.createElement("a");
      a.href = item.href;
      a.textContent = item.label;
      a.setAttribute("role", "menuitem");
      if (item.href.indexOf("mailto:") !== 0) {
        a.target = "_blank";
        a.rel = "noopener";
      }
      menu.appendChild(a);
    });
    document.body.appendChild(menu);

    var r = btn.getBoundingClientRect();
    var menuW = 180;
    var left = Math.max(8, Math.min(r.left, window.innerWidth - menuW - 8));
    menu.style.left = left + "px";
    menu.style.position = "fixed";
    if (r.top > 260) {
      menu.style.bottom = (window.innerHeight - r.top + 6) + "px";
    } else {
      menu.style.top = (r.bottom + 6) + "px";
    }
    openMenu = menu;
    openBtn = btn;
    btn.setAttribute("aria-expanded", "true");
  }

  function showCopied(btn) {
    var label = btn.querySelector(".share-btn-label");
    if (!label || btn.dataset.busy) return;
    btn.dataset.busy = "1";
    var original = label.textContent;
    label.textContent = "Copied ✓";
    btn.classList.add("copied");
    setTimeout(function () {
      label.textContent = original;
      btn.classList.remove("copied");
      delete btn.dataset.busy;
    }, 1500);
  }

  function copyUrl(btn, url) {
    function done() { showCopied(btn); }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(url).then(done, function () { fallback(); });
    } else {
      fallback();
    }
    function fallback() {
      var ta = document.createElement("textarea");
      ta.value = url;
      ta.setAttribute("readonly", "");
      ta.style.position = "fixed";
      ta.style.opacity = "0";
      document.body.appendChild(ta);
      ta.select();
      try { document.execCommand("copy"); } catch (e) { /* clipboard unavailable */ }
      ta.remove();
      done();
    }
  }


  // GA4: outbound "Visit <Tool>" clicks (delegated; sponsored links are
  // the Visit buttons site-wide, text match covers future variants).
  function trackVisitTool(e) {
    if (!e.target.closest) return;
    var link = e.target.closest('a[rel~="sponsored"]');
    if (!link) {
      var a = e.target.closest('a[href^="http"]');
      if (a && a.hostname !== window.location.hostname &&
          /^\s*Visit\s+/.test(a.textContent || "")) link = a;
    }
    if (!link || typeof window.gtag !== "function") return;
    var name = link.getAttribute("data-tool") ||
               link.getAttribute("data-name") || "";
    if (!name) {
      var text = (link.textContent || "").replace(/\s+/g, " ").trim()
        .replace(/^Visit\s+/, "").replace(/\s*(\u2192|&rarr;)\s*$/, "").trim();
      if (text && text.toLowerCase() !== "site") {
        name = text;
      } else {
        var card = link.closest("article, .rec-card, .tool-card");
        var heading = card && card.querySelector("h3");
        name = heading ? heading.textContent.replace(/\s+/g, " ").trim()
                       : link.hostname;
      }
    }
    window.gtag("event", "visit_tool", {
      tool_name: name,
      tool_url: link.href,
      link_url: link.href,
      page_location: window.location.href
    });
  }

  // GA4: every external link click (outbound_click), in addition to
  // visit_tool above. Never blocks navigation.
  function trackOutbound(e) {
    if (!e.target.closest || typeof window.gtag !== "function") return;
    var link = e.target.closest('a[href^="http"]');
    if (!link || link.hostname === window.location.hostname) return;
    var params = {
      link_url: link.href,
      link_domain: link.hostname,
      link_text: (link.textContent || "").replace(/\s+/g, " ").trim().slice(0, 100),
      page_location: window.location.href
    };
    var name = link.getAttribute("data-tool") || link.getAttribute("data-name");
    if (name) params.tool_name = name;
    window.gtag("event", "outbound_click", params);
  }

  document.addEventListener("click", function (e) {
    trackVisitTool(e);
    trackOutbound(e);
    var copyBtn = e.target.closest("[data-copy]");
    if (copyBtn) {
      closeMenu();
      copyUrl(copyBtn, copyBtn.getAttribute("data-url"));
      return;
    }
    var shareBtn = e.target.closest("[data-share]");
    if (shareBtn) {
      var url = shareBtn.getAttribute("data-url");
      var name = shareBtn.getAttribute("data-name") || "this tool";
      if (openBtn === shareBtn) { closeMenu(); return; }
      if (navigator.share) {
        closeMenu();
        navigator.share({ title: name + " — ToolStack Reviews", url: url }).catch(function (err) {
          if (!err || err.name !== "AbortError") showMenu(shareBtn, url, name);
        });
      } else {
        showMenu(shareBtn, url, name);
      }
      return;
    }
    if (openMenu && !e.target.closest(".share-menu")) closeMenu();
    if (openMenu && e.target.closest(".share-menu a")) closeMenu();
  });

  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") closeMenu();
  });
  window.addEventListener("resize", closeMenu);
  document.addEventListener("scroll", closeMenu, true);
})();
