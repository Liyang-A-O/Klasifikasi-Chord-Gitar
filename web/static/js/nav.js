/* Menu tarik-turun pada layar HP dan transisi pudar saat berpindah halaman. */
(function () {
  "use strict";
  const tombol = document.getElementById("tombol-menu");
  const menu = document.getElementById("menu-utama");
  if (tombol && menu) {
    const atur = (buka) => {
      menu.classList.toggle("terbuka", buka);
      tombol.setAttribute("aria-expanded", String(buka));
      tombol.setAttribute("aria-label", buka ? "Tutup menu" : "Buka menu");
    };
    tombol.addEventListener("click", (e) => { e.stopPropagation(); atur(!menu.classList.contains("terbuka")); });
    document.addEventListener("click", (e) => { if (!menu.contains(e.target)) atur(false); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") atur(false); });
  }

  // Pudar keluar sebelum pindah halaman (peramban yang mendukung View Transitions memakai CSS saja)
  const kurangiGerak = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (kurangiGerak || "onpagereveal" in window) return;
  document.addEventListener("click", (e) => {
    const a = e.target.closest("a[href]");
    if (!a || a.target || a.hasAttribute("download") || e.ctrlKey || e.metaKey || e.shiftKey || e.button !== 0) return;
    const url = new URL(a.href, location.href);
    if (url.origin !== location.origin || (url.pathname === location.pathname && url.hash)) return;
    e.preventDefault();
    document.body.classList.add("keluar");
    setTimeout(() => { location.href = a.href; }, 150);
  });
  // kembali lewat tombol Back: pastikan halaman tidak tertinggal dalam keadaan pudar
  window.addEventListener("pageshow", () => document.body.classList.remove("keluar"));
})();
