/* Halaman klasifikasi: seret-lepas, pilih berkas, rekam, lalu periksa berkas ke server
 * (/klasifikasi/periksa) agar keterangan berkas dan pesan kesalahan tampil sebelum
 * tombol Klasifikasikan ditekan. Validasi tetap diulang di server saat formulir dikirim. */
(function () {
  "use strict";
  const form = document.getElementById("form-klasifikasi");
  const input = document.getElementById("berkas");
  const area = document.getElementById("area-unggah");
  const tombol = document.getElementById("tombol-klasifikasi");
  const pesan = document.getElementById("pesan-berkas");
  const nama = document.getElementById("nama-berkas");
  const ringkas = document.getElementById("ringkas-berkas");
  const csrf = form.querySelector("input[name=csrf_token]").value;
  const fmt = (x) => x.toFixed(1).replace(".", ",");

  tombol.disabled = true;

  function tampilkanGalat(teks) {
    pesan.textContent = teks;
    pesan.hidden = false;
    tombol.disabled = true;
  }

  async function periksa(file) {
    pesan.hidden = true;
    nama.textContent = file.name;
    ringkas.textContent = "Memeriksa berkas…";
    tombol.disabled = true;
    const data = new FormData();
    data.append("berkas", file);
    try {
      const resp = await fetch(form.dataset.periksa, {
        method: "POST", body: data, headers: { "X-CSRF-Token": csrf }, credentials: "same-origin",
      });
      const hasil = await resp.json();
      if (hasil.ok) {
        ringkas.textContent = hasil.info.ringkas;
        tombol.disabled = false;
      } else {
        ringkas.textContent = "Berkas tidak memenuhi ketentuan";
        tampilkanGalat(hasil.pesan);
      }
    } catch (e) {
      ringkas.textContent = "";
      tampilkanGalat("Berkas tidak dapat diperiksa. Periksa koneksi lalu coba lagi.");
    }
  }

  function pasangBerkas(file) {
    const dt = new DataTransfer();          // masukkan berkas (hasil seret/rekam) ke kolom formulir
    dt.items.add(file);
    input.files = dt.files;
    periksa(file);
  }

  input.addEventListener("change", () => { if (input.files.length) periksa(input.files[0]); });

  ["dragenter", "dragover"].forEach((ev) => area.addEventListener(ev, (e) => {
    e.preventDefault(); area.classList.add("seret");
  }));
  ["dragleave", "drop"].forEach((ev) => area.addEventListener(ev, (e) => {
    e.preventDefault(); area.classList.remove("seret");
  }));
  area.addEventListener("drop", (e) => {
    if (e.dataTransfer.files.length) pasangBerkas(e.dataTransfer.files[0]);
  });

  form.addEventListener("submit", (e) => {
    if (!input.files.length) {
      e.preventDefault();
      tampilkanGalat("Berkas belum dipilih. Pilih berkas WAV atau rekam audio terlebih dahulu.");
      return;
    }
    tombol.disabled = true;
    tombol.classList.add("sedang-proses");
    tombol.querySelector(".label").hidden = true;
  });

  // ---------- perekaman ----------
  const tRekam = document.getElementById("tombol-rekam");
  const waktu = document.getElementById("waktu-rekam");
  const status = document.getElementById("status-rekam");
  let perekam = null;

  if (!window.PerekamWav || !PerekamWav.didukung()) {
    tRekam.disabled = true;
    status.textContent = "Peramban tidak mendukung perekaman. Gunakan unggah berkas.";
    return;
  }

  tRekam.addEventListener("click", async () => {
    if (perekam && perekam.aktif) { perekam.berhenti(); return; }
    perekam = new PerekamWav({
      maksDetik: 5,
      onTick: (d) => { waktu.textContent = `${fmt(d)} / 5,0 detik`; },
      onSelesai: (file, durasi) => {
        tRekam.classList.remove("aktif");
        tRekam.setAttribute("aria-label", "Mulai merekam");
        status.textContent = `Rekaman ${fmt(durasi)} detik siap diklasifikasikan. Tekan lagi untuk merekam ulang.`;
        pasangBerkas(file);
      },
    });
    try {
      await perekam.mulai();
      tRekam.classList.add("aktif");
      tRekam.setAttribute("aria-label", "Hentikan rekaman");
      status.textContent = "Merekam… petik chord sekarang. Tekan lagi untuk berhenti.";
    } catch (e) {
      status.textContent = "Mikrofon tidak dapat diakses. Izinkan akses mikrofon pada peramban.";
    }
  });
})();
