/* Halaman riwayat: konfirmasi sebelum menghapus dan penyaringan otomatis saat chord dipilih. */
(function () {
  "use strict";
  document.querySelectorAll("form[data-konfirmasi]").forEach((f) => {
    f.addEventListener("submit", (e) => {
      if (!window.confirm(f.dataset.konfirmasi)) e.preventDefault();
    });
  });
  // tombol geser tabel (hanya tampil di layar sempit)
  const gulir = document.getElementById("gulir-tabel");
  if (gulir) {
    const wadah = gulir.querySelector(".wadah-tabel");
    const tombol = gulir.querySelectorAll("button[data-arah]");
    const perbarui = () => {
      const maks = wadah.scrollWidth - wadah.clientWidth;
      gulir.classList.toggle("bisa-geser", maks > 2);
      tombol[0].disabled = wadah.scrollLeft <= 2;
      tombol[1].disabled = wadah.scrollLeft >= maks - 2;
    };
    tombol.forEach((b) => b.addEventListener("click", () => {
      wadah.scrollBy({ left: Number(b.dataset.arah) * wadah.clientWidth * 0.7, behavior: "smooth" });
    }));
    wadah.addEventListener("scroll", perbarui, { passive: true });
    window.addEventListener("resize", perbarui);
    perbarui();
  }

  const saring = document.getElementById("form-saring");
  if (saring) {
    saring.querySelector("select").addEventListener("change", () => saring.submit());
  }
})();
