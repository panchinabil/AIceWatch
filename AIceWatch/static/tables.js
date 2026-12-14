// Sort shared RecordTable columns without changing the records or making a request.
(function () {
  "use strict";
  document.addEventListener("click", function (event) {
    const button = event.target.closest("[data-sort-column]");
    if (!button) return;
    const table = button.closest("table"), tbody = table && table.querySelector("tbody");
    if (!tbody) return;
    const column = Number(button.dataset.sortColumn);
    const dir = button.getAttribute("aria-sort") === "ascending" ? -1 : 1;
    table.querySelectorAll("[data-sort-column]").forEach(b => b.removeAttribute("aria-sort"));
    button.setAttribute("aria-sort", dir === 1 ? "ascending" : "descending");
    const value = row => row.children[column] && row.children[column].dataset.sortValue || "";
    const rows = [...tbody.rows];
    const numeric = rows.every(r => value(r) === "" || Number.isFinite(Number(value(r))));
    rows.sort((a, b) => {
      const av = value(a), bv = value(b);
      if (!av && bv) return 1;
      if (av && !bv) return -1;
      const out = numeric ? Number(av) - Number(bv) : av.localeCompare(bv, undefined, { numeric: true, sensitivity: "base" });
      return out * dir;
    });
    rows.forEach(row => tbody.appendChild(row));
  });
})();
