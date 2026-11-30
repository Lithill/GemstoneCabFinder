"use strict";
(() => {
  const input = document.getElementById("shop-search");
  const count = document.getElementById("shop-search-count");
  const clear = document.getElementById("shop-search-clear");
  if (!input || !count || !clear) return;
  const cards = Array.from(document.querySelectorAll("[data-shop-name]"));
  // Filter only the displayed seller cards; never change stored shops.
  function filter() {
    const term = input.value.trim().toLowerCase();
    let visible = 0;
    for (const card of cards) {
      const match = card.dataset.shopName.toLowerCase().includes(term);
      card.hidden = !match;
      card.style.display = match ? "" : "none";
      if (match) visible++;
    }
    count.textContent = visible ? "Showing " + visible + " of " + cards.length + " shops" : "No matching shops (" + cards.length + " total)";
  }
  input.addEventListener("input", filter);
  clear.addEventListener("click", () => { input.value = ""; filter(); input.focus(); });
  filter();
})();
