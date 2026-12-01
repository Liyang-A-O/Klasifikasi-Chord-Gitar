-- Skema basis data sistem klasifikasi chord gitar (Tabel 3.4, Gambar 3.8) untuk SQLite.
-- Jalankan di DB Browser for SQLite (tab Execute SQL) atau: sqlite3 chord.db < schema_sqlite.sql
-- Catatan: aplikasi juga membuat tabel ini otomatis di web/instance/chord.db.

PRAGMA foreign_keys = OFF;
DROP TABLE IF EXISTS riwayat_klasifikasi;
DROP TABLE IF EXISTS fitur;
DROP TABLE IF EXISTS sampel_audio;
DROP TABLE IF EXISTS model;
DROP TABLE IF EXISTS chord;
DROP TABLE IF EXISTS pengguna;
PRAGMA foreign_keys = ON;

CREATE TABLE pengguna (
	id_pengguna INTEGER NOT NULL, 
	nama_lengkap VARCHAR(100) NOT NULL, 
	email VARCHAR(100) NOT NULL, 
	kata_sandi_hash VARCHAR(255) NOT NULL, 
	waktu_daftar DATETIME NOT NULL, 
	PRIMARY KEY (id_pengguna)
);

CREATE UNIQUE INDEX ix_pengguna_email ON pengguna (email);

CREATE TABLE chord (
	id_chord INTEGER NOT NULL, 
	nama_chord VARCHAR(10) NOT NULL, 
	jenis_chord VARCHAR(15) NOT NULL, 
	susunan_nada VARCHAR(20) NOT NULL, 
	PRIMARY KEY (id_chord), 
	UNIQUE (nama_chord)
);


CREATE TABLE model (
	id_model INTEGER NOT NULL, 
	kombinasi_fitur VARCHAR(20) NOT NULL, 
	nilai_c FLOAT NOT NULL, 
	nilai_gamma VARCHAR(10) NOT NULL, 
	f1_macro FLOAT, 
	PRIMARY KEY (id_model)
);


CREATE TABLE sampel_audio (
	id_sampel INTEGER NOT NULL, 
	id_chord INTEGER NOT NULL, 
	nama_berkas VARCHAR(100) NOT NULL, 
	sumber_gitar VARCHAR(20) NOT NULL, 
	durasi FLOAT NOT NULL, 
	sampling_rate INTEGER NOT NULL, 
	PRIMARY KEY (id_sampel), 
	FOREIGN KEY(id_chord) REFERENCES chord (id_chord) ON DELETE RESTRICT
);


CREATE TABLE fitur (
	id_fitur INTEGER NOT NULL, 
	id_sampel INTEGER NOT NULL, 
	jenis_fitur VARCHAR(20) NOT NULL, 
	vektor_nilai TEXT NOT NULL, 
	PRIMARY KEY (id_fitur), 
	FOREIGN KEY(id_sampel) REFERENCES sampel_audio (id_sampel) ON DELETE CASCADE
);

CREATE INDEX ix_fitur_id_sampel ON fitur (id_sampel);

CREATE TABLE riwayat_klasifikasi (
	id_riwayat INTEGER NOT NULL, 
	id_pengguna INTEGER NOT NULL, 
	id_model INTEGER NOT NULL, 
	id_chord_prediksi INTEGER NOT NULL, 
	nama_berkas_uji VARCHAR(100) NOT NULL, 
	tingkat_keyakinan FLOAT NOT NULL, 
	peluang_teratas TEXT NOT NULL, 
	waktu_klasifikasi DATETIME NOT NULL, 
	PRIMARY KEY (id_riwayat), 
	FOREIGN KEY(id_pengguna) REFERENCES pengguna (id_pengguna) ON DELETE CASCADE, 
	FOREIGN KEY(id_model) REFERENCES model (id_model) ON DELETE RESTRICT, 
	FOREIGN KEY(id_chord_prediksi) REFERENCES chord (id_chord) ON DELETE RESTRICT
);

CREATE INDEX ix_riwayat_klasifikasi_id_pengguna ON riwayat_klasifikasi (id_pengguna);
CREATE INDEX ix_riwayat_klasifikasi_waktu_klasifikasi ON riwayat_klasifikasi (waktu_klasifikasi);

-- Data awal tabel chord
INSERT INTO chord (id_chord, nama_chord, jenis_chord, susunan_nada) VALUES (1, 'Am', 'minor', 'A, C, E');
INSERT INTO chord (id_chord, nama_chord, jenis_chord, susunan_nada) VALUES (2, 'Bb', 'mayor', 'B♭, D, F');
INSERT INTO chord (id_chord, nama_chord, jenis_chord, susunan_nada) VALUES (3, 'Bdim', 'diminished', 'B, D, F');
INSERT INTO chord (id_chord, nama_chord, jenis_chord, susunan_nada) VALUES (4, 'C', 'mayor', 'C, E, G');
INSERT INTO chord (id_chord, nama_chord, jenis_chord, susunan_nada) VALUES (5, 'Dm', 'minor', 'D, F, A');
INSERT INTO chord (id_chord, nama_chord, jenis_chord, susunan_nada) VALUES (6, 'Em', 'minor', 'E, G, B');
INSERT INTO chord (id_chord, nama_chord, jenis_chord, susunan_nada) VALUES (7, 'F', 'mayor', 'F, A, C');
INSERT INTO chord (id_chord, nama_chord, jenis_chord, susunan_nada) VALUES (8, 'G', 'mayor', 'G, B, D');
