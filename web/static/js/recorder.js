/* Perekam mikrofon -> berkas WAV PCM 16-bit mono (KF-05).
 * Tidak memakai pustaka luar. Audio direkam di peramban lalu hanya dikirim ke server ini.
 * Pemakaian:
 *   const r = new PerekamWav({ maksDetik: 5, onTick: (detik) => ..., onSelesai: (file) => ... });
 *   await r.mulai();  r.berhenti();
 */
(function () {
  "use strict";

  function tulisString(view, offset, s) {
    for (let i = 0; i < s.length; i++) view.setUint8(offset + i, s.charCodeAt(i));
  }

  function keWav(sampel, sampleRate) {
    const buffer = new ArrayBuffer(44 + sampel.length * 2);
    const v = new DataView(buffer);
    tulisString(v, 0, "RIFF");
    v.setUint32(4, 36 + sampel.length * 2, true);
    tulisString(v, 8, "WAVE");
    tulisString(v, 12, "fmt ");
    v.setUint32(16, 16, true);            // ukuran chunk fmt
    v.setUint16(20, 1, true);             // PCM
    v.setUint16(22, 1, true);             // mono
    v.setUint32(24, sampleRate, true);
    v.setUint32(28, sampleRate * 2, true);
    v.setUint16(32, 2, true);
    v.setUint16(34, 16, true);
    tulisString(v, 36, "data");
    v.setUint32(40, sampel.length * 2, true);
    let o = 44;
    for (let i = 0; i < sampel.length; i++, o += 2) {
      const s = Math.max(-1, Math.min(1, sampel[i]));
      v.setInt16(o, s < 0 ? s * 0x8000 : s * 0x7fff, true);
    }
    return new Blob([buffer], { type: "audio/wav" });
  }

  class PerekamWav {
    constructor(opsi) {
      this.maksDetik = opsi.maksDetik || 5;
      this.onTick = opsi.onTick || function () {};
      this.onSelesai = opsi.onSelesai || function () {};
      this.aktif = false;
    }

    static didukung() {
      return !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia &&
                (window.AudioContext || window.webkitAudioContext));
    }

    async mulai() {
      this.stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false, channelCount: 1 },
      });
      const AC = window.AudioContext || window.webkitAudioContext;
      this.ctx = new AC();
      this.sumber = this.ctx.createMediaStreamSource(this.stream);
      this.proses = this.ctx.createScriptProcessor(4096, 1, 1);
      this.potongan = [];
      this.jumlah = 0;
      const maksSampel = Math.round(this.maksDetik * this.ctx.sampleRate);
      this.proses.onaudioprocess = (e) => {
        if (!this.aktif) return;
        const data = e.inputBuffer.getChannelData(0);
        const sisa = maksSampel - this.jumlah;
        const ambil = data.length <= sisa ? data : data.subarray(0, sisa);
        this.potongan.push(new Float32Array(ambil));
        this.jumlah += ambil.length;
        this.onTick(this.jumlah / this.ctx.sampleRate);
        if (this.jumlah >= maksSampel) this.berhenti();      // batas 5 detik
      };
      this.sumber.connect(this.proses);
      this.proses.connect(this.ctx.destination);
      this.aktif = true;
    }

    berhenti() {
      if (!this.aktif) return;
      this.aktif = false;
      this.proses.disconnect();
      this.sumber.disconnect();
      this.stream.getTracks().forEach((t) => t.stop());
      const sampel = new Float32Array(this.jumlah);
      let o = 0;
      for (const p of this.potongan) { sampel.set(p, o); o += p.length; }
      const sr = this.ctx.sampleRate;
      this.ctx.close();
      const waktu = new Date();
      const pad = (n) => String(n).padStart(2, "0");
      const nama = `rekaman_${waktu.getFullYear()}${pad(waktu.getMonth() + 1)}${pad(waktu.getDate())}_` +
                   `${pad(waktu.getHours())}${pad(waktu.getMinutes())}${pad(waktu.getSeconds())}.wav`;
      this.onSelesai(new File([keWav(sampel, sr)], nama, { type: "audio/wav" }), sampel.length / sr);
    }
  }

  window.PerekamWav = PerekamWav;
})();
