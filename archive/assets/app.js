// Archive navigation: dropdown menus, mobile toggle, live search filter.
(function () {
  document.querySelectorAll(".nav-item > button").forEach(function (btn) {
    btn.addEventListener("click", function (e) {
      var item = btn.parentElement;
      var wasOpen = item.classList.contains("open");
      document.querySelectorAll(".nav-item.open").forEach(function (n) { n.classList.remove("open"); });
      if (!wasOpen) item.classList.add("open");
      e.stopPropagation();
    });
  });
  document.addEventListener("click", function () {
    document.querySelectorAll(".nav-item.open").forEach(function (n) { n.classList.remove("open"); });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") document.querySelectorAll(".nav-item.open").forEach(function (n) { n.classList.remove("open"); });
  });

  var search = document.getElementById("archive-search");
  if (search) {
    search.addEventListener("input", function () {
      var q = search.value.trim().toLowerCase();
      document.querySelectorAll("[data-search]").forEach(function (el) {
        el.style.display = (!q || el.getAttribute("data-search").toLowerCase().indexOf(q) !== -1) ? "" : "none";
      });
    });
  }
})();
