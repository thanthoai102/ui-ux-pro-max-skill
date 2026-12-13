(function () {
  "use strict";

  var C = window.CATALOG;
  var P = window.PRODUCTS || { items: [] };
  var T = window.TRENDS || { items: [] };
  var trendCats = {};
  T.items.forEach(function (t) { if (t.category) trendCats[t.category] = true; });

  // Biểu tượng SVG nét (phong cách Lucide), không dùng emoji.
  var ICONS = {
    spray: '<path d="M7 10h6v11H7zM9 10V7h2v3M9 7V5h4M15 5h1M18 3v.01M18 7v.01M20 5v.01"/>',
    lipstick: '<path d="M8 22h8V12H8zM9 12V8l6-5v9"/>',
    sparkles: '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9zM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z"/>',
    gem: '<path d="M6 3h12l4 6-10 12L2 9zM2 9h20M12 21L8 9l4-6 4 6z"/>',
    flower: '<circle cx="12" cy="8" r="3"/><path d="M12 11v10M12 5a3 3 0 1 1 3 3M12 5a3 3 0 1 0-3 3M9 8a3 3 0 1 0 3 3M15 8a3 3 0 1 1-3 3M12 16c-2 0-4-1-5-3M12 18c2 0 4-1 5-3"/>',
    bag: '<path d="M6 7h12l1 14H5zM9 7V5a3 3 0 0 1 6 0v2"/>',
    watch: '<circle cx="12" cy="12" r="6"/><path d="M12 9v3l2 1M9 6l1-4h4l1 4M9 18l1 4h4l1-4"/>',
    "heart-pulse": '<path d="M19 14c1.5-1.5 3-3.2 3-5.5A5.5 5.5 0 0 0 12 5 5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4 3 5.5l7 7z"/><path d="M3.2 12H8l1.5-3 3 6 1.5-3h6.8"/>',
    flame: '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.4-.5-2-1-3-1-2.1-.2-4 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.2.4-2.3 1-3.3.5 1.5 1.7 2.8 2.5 2.8z"/>',
    teddy: '<circle cx="12" cy="13" r="7"/><circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="6" r="2.5"/><path d="M10 12v.01M14 12v.01M10.5 16c1 .7 2 .7 3 0"/>',
    gift: '<path d="M20 12v10H4V12M2 7h20v5H2zM12 22V7M12 7H7.5a2.5 2.5 0 0 1 0-5C11 2 12 7 12 7zM12 7h4.5a2.5 2.5 0 0 0 0-5C13 2 12 7 12 7z"/>',
    calendar: '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
    external: '<path d="M15 3h6v6M10 14L21 3M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>'
  };
  function icon(name) {
    return '<svg aria-hidden="true" viewBox="0 0 24 24">' + (ICONS[name] || ICONS.gift) + "</svg>";
  }
  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  var vnd = new Intl.NumberFormat("vi-VN");
  function money(v) { return vnd.format(v) + "₫"; }
  function sold(n) {
    if (!n) return "";
    return "Đã bán " + (n >= 1000 ? (n / 1000).toFixed(n >= 10000 ? 0 : 1).replace(".", ",") + "k" : n);
  }

  // ------------------------------------------------------------------ state
  var state = { occasion: "all", recipient: "all", budget: "all" };
  (function readHash() {
    var h = new URLSearchParams(location.hash.slice(1));
    ["occasion", "recipient", "budget"].forEach(function (k) { if (h.get(k)) state[k] = h.get(k); });
  })();

  // Dịp lễ sắp tới (có ngày cố định)
  function nextOccasion() {
    var now = new Date(); now.setHours(0, 0, 0, 0);
    var best = null;
    C.occasions.forEach(function (o) {
      if (!o.date) return;
      var mm = +o.date.slice(0, 2) - 1, dd = +o.date.slice(3);
      var d = new Date(now.getFullYear(), mm, dd);
      if (d < now) d = new Date(now.getFullYear() + 1, mm, dd);
      var days = Math.round((d - now) / 864e5);
      if (!best || days < best.days) best = { o: o, days: days };
    });
    return best;
  }

  // ------------------------------------------------------------------ filters
  function chipGroup(el, name, items) {
    var all = [{ id: "all", name: "Tất cả" }].concat(items);
    el.innerHTML = all.map(function (it) {
      return '<label class="chip"><input type="radio" name="' + name + '" value="' + esc(it.id) + '"' +
        (state[name] === it.id ? " checked" : "") + "><span>" + esc(it.name) + "</span></label>";
    }).join("");
  }
  chipGroup(document.getElementById("f-occasion"), "occasion", C.occasions);
  chipGroup(document.getElementById("f-recipient"), "recipient", C.recipients);
  chipGroup(document.getElementById("f-budget"), "budget", C.budgets);

  document.getElementById("finder").addEventListener("change", function (e) {
    state[e.target.name] = e.target.value;
    history.replaceState(null, "", "#" + new URLSearchParams(state).toString());
    render();
  });

  var up = nextOccasion();
  if (up) {
    var el = document.getElementById("upcoming");
    el.innerHTML = icon("calendar").replace("<svg", '<svg width="16" height="16" style="stroke:currentColor;fill:none;stroke-width:2"') +
      "Sắp tới: " + esc(up.o.name) + (up.days === 0 ? " là hôm nay!" : " · còn " + up.days + " ngày");
    if (!location.hash) {
      state.occasion = up.o.id;
      var r = document.querySelector('input[name="occasion"][value="' + up.o.id + '"]');
      if (r) r.checked = true;
    }
  }

  // ------------------------------------------------------------------ render
  function byId(list, id) { for (var i = 0; i < list.length; i++) if (list[i].id === id) return list[i]; }

  function productCard(p, cat) {
    var href = p.affiliateLink || p.url;
    var price = p.price
      ? money(p.price) + (p.priceMax && p.priceMax > p.price ? " <small>– " + money(p.priceMax) + "</small>" : "")
      : '<small>Xem giá trên Shopee</small>';
    var meta = [];
    if (p.rating) meta.push("★ " + p.rating.toFixed(1));
    if (p.sold) meta.push(sold(p.sold));
    if (p.shop) meta.push(esc(p.shop));
    return '<article class="product">' +
      '<div class="product__img' + (p.image ? "" : " product__img--empty") + '">' + (p.image
        ? '<img loading="lazy" src="' + esc(p.image) + '" alt="' + esc(p.name) + '">'
        : icon(cat.icon)) + "</div>" +
      '<div class="product__body">' +
      '<p class="product__name" title="' + esc(p.name) + '">' + esc(p.name) + "</p>" +
      (meta.length ? '<div class="product__meta">' + meta.join(" · ") + "</div>" : "") +
      '<div class="product__price">' + price + "</div>" +
      '<a class="btn-shopee" href="' + esc(href) + '" target="_blank" rel="sponsored nofollow noopener">Xem trên Shopee ' + icon("external") + "</a>" +
      "</div></article>";
  }

  function render() {
    var occ = byId(C.occasions, state.occasion);
    var rec = byId(C.recipients, state.recipient);
    var bud = byId(C.budgets, state.budget);

    var tip = document.getElementById("occasion-tip");
    if (occ) {
      tip.hidden = false;
      tip.innerHTML = icon("gift") + "<p><strong>" + esc(occ.name) + ":</strong> " + esc(occ.tip) + "</p>";
    } else { tip.hidden = true; }

    var cats = C.categories.filter(function (c) {
      return (!occ || c.occasions.indexOf(occ.id) > -1) &&
        (!rec || c.recipients.indexOf(rec.id) > -1) &&
        (!bud || c.budgets.indexOf(bud.id) > -1);
    });

    cats.sort(function (a, b) { return (trendCats[b.id] ? 1 : 0) - (trendCats[a.id] ? 1 : 0); });

    var parts = [];
    if (occ) parts.push(occ.name);
    if (rec) parts.push("tặng " + rec.name.toLowerCase());
    if (bud) parts.push(bud.name.toLowerCase());
    document.getElementById("results-title").textContent = "Gợi ý quà" + (parts.length ? " · " + parts.join(", ") : "");
    document.getElementById("results-count").textContent = cats.length + " loại quà phù hợp";

    var out = document.getElementById("results");
    if (!cats.length) {
      out.innerHTML = '<div class="empty"><h3>Chưa có gợi ý cho lựa chọn này</h3><p class="muted">Thử nới ngân sách hoặc chọn "Tất cả" ở mục người nhận.</p></div>';
      return;
    }

    out.innerHTML = cats.map(function (c) {
      var items = P.items.filter(function (p) {
        if (p.category !== c.id) return false;
        if (bud && p.price) return p.price >= bud.min && p.price < bud.max;
        return true;
      }).sort(function (a, b) {
        return (b.pinned === true) - (a.pinned === true) || (b.sold || 0) - (a.sold || 0);
      }).slice(0, 8);

      var search = "https://shopee.vn/search?keyword=" + encodeURIComponent(c.keyword);
      return '<section class="cat' + (trendCats[c.id] ? " cat--trend" : "") + '" id="cat-' + c.id + '">' +
        '<div class="cat__head"><div class="cat__icon">' + icon(c.icon) + "</div><div>" +
        "<h3>" + esc(c.name) + (trendCats[c.id] ? '<span class="cat__trend">Đang hot</span>' : "") + "</h3>" +
        '<p class="cat__advice">' + esc(c.advice) + "</p>" +
        '<ul class="cat__tips">' + c.tips.map(function (t) { return "<li>" + esc(t) + "</li>"; }).join("") + "</ul>" +
        "</div></div>" +
        (items.length ? '<div class="products">' + items.map(function (p) { return productCard(p, c); }).join("") + "</div>"
          : '<p class="muted" style="margin:18px 0 0">Chưa có sản phẩm trong khoảng giá này.</p>') +
        '<a class="more-link" href="' + esc(search) + '" target="_blank" rel="nofollow noopener">Xem thêm ' + esc(c.name.toLowerCase()) + " trên Shopee →</a>" +
        "</section>";
    }).join("");
  }

  if (P.updatedAt) {
    var d = new Date(P.updatedAt);
    document.getElementById("updated").textContent =
      "Giá cập nhật lúc " + d.toLocaleString("vi-VN") + ". Giá và khuyến mãi trên Shopee có thể thay đổi; vui lòng kiểm tra giá cuối cùng khi đặt hàng.";
  }

  function renderTrends() {
    if (!T.items.length) return;
    document.getElementById("xu-huong").hidden = false;
    document.getElementById("trends-summary").textContent = T.summary || "";
    if (T.updatedAt) document.getElementById("trends-updated").textContent =
      "Cập nhật " + new Date(T.updatedAt).toLocaleDateString("vi-VN");
    document.getElementById("trends-list").innerHTML = T.items.map(function (t) {
      var cat = byId(C.categories, t.category);
      var src = (t.sources || []).map(function (u, i) {
        var host = ""; try { host = new URL(u).hostname.replace(/^www\./, ""); } catch (e) { host = "nguồn " + (i + 1); }
        return '<a href="' + esc(u) + '" target="_blank" rel="nofollow noopener">' + esc(host) + "</a>";
      }).join(", ");
      return '<article class="trend"><span class="trend__badge">Xu hướng</span>' +
        "<h3>" + esc(t.title) + "</h3><p>" + esc(t.summary) + "</p>" +
        '<div class="trend__foot">' +
        (cat ? '<button type="button" data-cat="' + esc(cat.id) + '">Xem ' + esc(cat.name.toLowerCase()) + " →</button>" : "<span></span>") +
        (src ? '<span class="trend__src">Nguồn: ' + src + "</span>" : "") +
        "</div></article>";
    }).join("");
    document.getElementById("trends-list").addEventListener("click", function (e) {
      var b = e.target.closest("button[data-cat]");
      if (!b) return;
      // bỏ lọc để chắc chắn loại quà này hiện ra, rồi cuộn tới
      ["occasion", "recipient", "budget"].forEach(function (k) {
        state[k] = "all";
        var r = document.querySelector('input[name="' + k + '"][value="all"]');
        if (r) r.checked = true;
      });
      history.replaceState(null, "", "#" + new URLSearchParams(state).toString());
      render();
      var el = document.getElementById("cat-" + b.dataset.cat);
      if (el) el.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  }

  renderTrends();
  render();
})();
