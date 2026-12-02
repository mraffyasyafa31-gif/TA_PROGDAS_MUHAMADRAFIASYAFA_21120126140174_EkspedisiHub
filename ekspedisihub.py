"""
EkspedisiHub - Sistem Antrean Sortir Paket dan Pelacakan Riwayat Transit
-----------------------------------------------------------------------
Menyimulasikan operasional pos sortir / drop-off paket.

Penerapan materi praktikum Pemrograman Dasar 2026:
  Modul 1  Variabel, tipe data, array : konstanta (dict/list), array Queue & Stack
  Modul 2  Pengkondisian              : zona jarak, validasi input, logika undo
  Modul 3  Perulangan                 : pencarian resi, filter, pengisian tabel
  Modul 4  Function & Method          : hitung_ongkir, tarif_zona_jarak, dll.
  Modul 5  OOP I                      : class, object, constructor
  Modul 6  OOP II                     : abstract class, polymorphism,
                                        encapsulation, getter/setter, UDT
  Modul 7  Stack & Queue              : antrean sortir (FIFO), log checkpoint (LIFO)
  Modul 8  GUI (tkinter)              : Label, Entry, Combobox, Radiobutton,
                                        Checkbutton, Button, messagebox, Treeview
  Tambahan File I/O                   : simpan/muat JSON, ekspor CSV, nota TXT
"""

import csv
import json
import math
import os
import tkinter as tk
from abc import ABC, abstractmethod
from datetime import datetime
from tkinter import filedialog, messagebox, ttk

FILE_DATA = "data_ekspedisihub.json"

# ---------------------------------------------------------------------------
# KONSTANTA
# ---------------------------------------------------------------------------
KAPASITAS_ANTREAN = 20      # daya tampung pos sortir
KAPASITAS_LOG = 200         # daya tampung stack log

# ---------------------------------------------------------------------------
# PENGATURAN WARNA  (ubah kode warna di sini saja, seluruh GUI ikut berubah)
# Format: "#RRGGBB" (heksadesimal) atau nama warna seperti "white", "red".
# ---------------------------------------------------------------------------
WARNA = {
    # --- bar judul di atas ---
    "header_bg": "#5600ec",         # latar bar judul
    "header_judul": "white",        # tulisan "EkspedisiHub"
    "header_subjudul": "#cfe0f5",   # tulisan di sebelah judul
    "header_statistik": "#ffd166",  # tulisan statistik di kanan
    # --- semua tabel (antrean, log, riwayat) ---
    "tabel_bg": "#ffffff",          # latar isi tabel
    "tabel_teks": "#000000",        # tulisan isi tabel
    "tabel_judul_bg": "#1f3a5f",    # latar judul kolom
    "tabel_judul_teks": "#ffffff",  # tulisan judul kolom
    "tabel_dipilih": "#2563eb",     # baris yang sedang dipilih
    # --- baris khusus ---
    "baris_teratas": "#fff3cd",     # tabel log: aksi terakhir (yang akan di-undo)
    "baris_perlu_cek": "#fbebeb",   # tabel riwayat: paket bertanda (!) perlu dicek
    # --- lain-lain ---
    "kotak_teks_bg": "#f7f9fc",     # kotak nota dan kotak jejak transit
    "teks_keterangan": "#555555",   # tulisan keterangan kecil di bawah tabel
}

PENGALI_LAYANAN = {
    "Reguler": 1.0,
    "Express": 1.6,
}
BIAYA_ASURANSI = 3000
BIAYA_PACKING = 5000
BATAS_MAKANAN_REGULER_KM = 500

STATUS_MENUNGGU = "Menunggu Sortir"
STATUS_DISORTIR = "Disortir"
STATUS_DIKIRIM = "Dalam Pengiriman"


# ---------------------------------------------------------------------------
# FUNGSI UTILITAS (Modul 4)
# ---------------------------------------------------------------------------
def waktu_sekarang():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def rupiah(angka):
    return "Rp" + f"{angka:,.0f}".replace(",", ".")


def tarif_zona_jarak(jarak_km):
    """Biaya dasar berdasarkan zona jarak (percabangan)."""
    if jarak_km <= 50:
        return 8000
    elif jarak_km <= 200:
        return 15000
    elif jarak_km <= 500:
        return 25000
    elif jarak_km <= 1000:
        return 40000
    else:
        return 60000


def baca_angka(teks, nama_field):
    """Ubah teks menjadi float, atau raise ValueError (gaya Modul 8)."""
    try:
        return float(teks.strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"{nama_field} harus berupa angka!")


# ---------------------------------------------------------------------------
# OOP II: ABSTRACT CLASS PAKET + TURUNAN (polymorphism, encapsulation, UDT)
# ---------------------------------------------------------------------------
class Paket(ABC):
    """UDT paket. Atribut bersifat private, diakses lewat getter/setter."""

    kategori = ""
    ASURANSI_WAJIB = False
    PACKING_WAJIB = False

    def __init__(self, pengirim, penerima, tujuan, berat, jarak,
                 layanan="Reguler", asuransi=False, packing=False,
                 resi="", waktu_masuk=None, status=STATUS_MENUNGGU,
                 perlu_cek=False, jejak=None):
        # encapsulation: atribut private
        self.__resi = resi
        self.__pengirim = ""
        self.__penerima = ""
        self.__tujuan = ""
        self.__berat = 0.0
        self.__jarak = 0.0
        self.__layanan = "Reguler"
        self.__asuransi = bool(asuransi) or self.ASURANSI_WAJIB
        self.__packing = bool(packing) or self.PACKING_WAJIB
        self.__waktu_masuk = waktu_masuk or waktu_sekarang()
        self.__status = status
        self.__perlu_cek = perlu_cek
        self.__jejak = list(jejak) if jejak else []
        # setter dengan validasi
        self.pengirim = pengirim
        self.penerima = penerima
        self.tujuan = tujuan
        self.berat = berat
        self.jarak = jarak
        self.layanan = layanan

    # ----- getter & setter -----
    @property
    def resi(self):
        return self.__resi

    @resi.setter
    def resi(self, nilai):
        self.__resi = nilai

    @property
    def pengirim(self):
        return self.__pengirim

    @pengirim.setter
    def pengirim(self, nilai):
        if not str(nilai).strip():
            raise ValueError("Nama pengirim wajib diisi!")
        self.__pengirim = str(nilai).strip()

    @property
    def penerima(self):
        return self.__penerima

    @penerima.setter
    def penerima(self, nilai):
        if not str(nilai).strip():
            raise ValueError("Nama penerima wajib diisi!")
        self.__penerima = str(nilai).strip()

    @property
    def tujuan(self):
        return self.__tujuan

    @tujuan.setter
    def tujuan(self, nilai):
        if not str(nilai).strip():
            raise ValueError("Kota tujuan wajib diisi!")
        self.__tujuan = str(nilai).strip()

    @property
    def berat(self):
        return self.__berat

    @berat.setter
    def berat(self, nilai):
        if nilai <= 0 or nilai > 50:
            raise ValueError("Berat harus di antara 0,1 sampai 50 kg!")
        self.__berat = nilai

    @property
    def jarak(self):
        return self.__jarak

    @jarak.setter
    def jarak(self, nilai):
        if nilai <= 0 or nilai > 5000:
            raise ValueError("Jarak harus di antara 1 sampai 5000 km!")
        self.__jarak = nilai

    @property
    def layanan(self):
        return self.__layanan

    @layanan.setter
    def layanan(self, nilai):
        if nilai not in PENGALI_LAYANAN:
            raise ValueError("Layanan tidak dikenal!")
        self.__layanan = nilai

    @property
    def asuransi(self):
        return self.__asuransi

    @property
    def packing(self):
        return self.__packing

    @property
    def waktu_masuk(self):
        return self.__waktu_masuk

    @property
    def status(self):
        return self.__status

    @status.setter
    def status(self, nilai):
        self.__status = nilai

    @property
    def perlu_cek(self):
        return self.__perlu_cek

    @perlu_cek.setter
    def perlu_cek(self, nilai):
        self.__perlu_cek = bool(nilai)

    @property
    def jejak(self):
        return list(self.__jejak)

    @property
    def ongkir(self):
        return self.hitung_ongkir()["total"]

    # ----- perilaku -----
    def tambah_jejak(self, status, keterangan):
        """Ganti status dan catat di jejak transit."""
        self.__status = status
        self.__jejak.append(f"{waktu_sekarang()} | {status} | {keterangan}")

    def tambah_catatan(self, label, keterangan):
        """Catat jejak tanpa mengubah status."""
        self.__jejak.append(f"{waktu_sekarang()} | {label} | {keterangan}")

    def validasi(self):
        """Hook aturan khusus kategori. Boleh di-override oleh class turunan."""
        return True

    def _hitung(self, tarif_per_kg, penanganan):
        """Rumus ongkir bersama; dipanggil oleh hitung_ongkir tiap kategori."""
        berat_tagih = max(1, math.ceil(self.berat))
        biaya_zona = tarif_zona_jarak(self.jarak)
        biaya_berat = berat_tagih * tarif_per_kg
        pengali = PENGALI_LAYANAN[self.layanan]
        asuransi = BIAYA_ASURANSI if self.asuransi else 0
        packing = BIAYA_PACKING if self.packing else 0
        total = int(round((biaya_zona + biaya_berat) * pengali)) \
            + penanganan + asuransi + packing
        return {
            "berat_tagih": berat_tagih,
            "biaya_zona": biaya_zona,
            "biaya_berat": biaya_berat,
            "pengali": pengali,
            "penanganan": penanganan,
            "asuransi": asuransi,
            "packing": packing,
            "total": total,
        }

    @abstractmethod
    def hitung_ongkir(self):
        """Wajib di-override: polymorphism tiap kategori paket."""

    def to_dict(self):
        return {
            "kategori": self.kategori,
            "resi": self.__resi,
            "pengirim": self.__pengirim,
            "penerima": self.__penerima,
            "tujuan": self.__tujuan,
            "berat": self.__berat,
            "jarak": self.__jarak,
            "layanan": self.__layanan,
            "asuransi": self.__asuransi,
            "packing": self.__packing,
            "waktu_masuk": self.__waktu_masuk,
            "status": self.__status,
            "perlu_cek": self.__perlu_cek,
            "jejak": list(self.__jejak),
        }


class PaketDokumen(Paket):
    kategori = "Dokumen"

    def hitung_ongkir(self):
        return self._hitung(8000, 0)


class PaketReguler(Paket):
    kategori = "Paket Reguler"

    def hitung_ongkir(self):
        return self._hitung(10000, 0)


class PaketMakanan(Paket):
    kategori = "Makanan"

    def validasi(self):
        if self.layanan == "Reguler" and self.jarak > BATAS_MAKANAN_REGULER_KM:
            raise ValueError(
                f"Makanan dengan jarak di atas {BATAS_MAKANAN_REGULER_KM} km "
                "wajib memakai layanan Express!")
        return True

    def hitung_ongkir(self):
        return self._hitung(12000, 3000)


class PaketElektronik(Paket):
    kategori = "Elektronik"
    ASURANSI_WAJIB = True

    def hitung_ongkir(self):
        return self._hitung(15000, 5000)


class PaketFragile(Paket):
    kategori = "Fragile / Pecah Belah"
    PACKING_WAJIB = True

    def hitung_ongkir(self):
        return self._hitung(18000, 7500)


KELAS_KATEGORI = {
    "Dokumen": PaketDokumen,
    "Paket Reguler": PaketReguler,
    "Makanan": PaketMakanan,
    "Elektronik": PaketElektronik,
    "Fragile / Pecah Belah": PaketFragile,
}


def buat_paket(kategori, pengirim, penerima, tujuan, berat, jarak,
               layanan="Reguler", asuransi=False, packing=False):
    """Factory: pilih class turunan sesuai kategori, lalu validasi."""
    if kategori not in KELAS_KATEGORI:
        raise ValueError("Kategori tidak dikenal!")
    paket = KELAS_KATEGORI[kategori](pengirim, penerima, tujuan, berat, jarak,
                                     layanan, asuransi, packing)
    paket.validasi()
    return paket


def hitung_ongkir(kategori, berat, jarak, layanan, asuransi=False, packing=False):
    """Fungsi kalkulasi ongkir (pratinjau tanpa nama pengirim/penerima)."""
    paket = buat_paket(kategori, "-", "-", "-", berat, jarak,
                       layanan, asuransi, packing)
    return paket.hitung_ongkir()


def paket_dari_dict(d):
    kelas = KELAS_KATEGORI[d["kategori"]]
    return kelas(d["pengirim"], d["penerima"], d["tujuan"], d["berat"], d["jarak"],
                 d.get("layanan", "Reguler"), d.get("asuransi", False),
                 d.get("packing", False), d.get("resi", ""), d.get("waktu_masuk"),
                 d.get("status", STATUS_MENUNGGU), d.get("perlu_cek", False),
                 d.get("jejak"))


# ---------------------------------------------------------------------------
# MODUL 7: QUEUE (FIFO) - array sirkular dengan front, rear, count, capacity
# ---------------------------------------------------------------------------
class Queue:
    def __init__(self, kapasitas):
        self.kapasitas = kapasitas
        self.data = [None] * kapasitas
        self.front = 0
        self.rear = -1
        self.count = 0

    def is_empty(self):
        return self.count == 0

    def is_full(self):
        return self.count >= self.kapasitas

    def size(self):
        return self.count

    def enqueue(self, item):
        if self.is_full():
            return False
        self.rear = (self.front + self.count) % self.kapasitas
        self.data[self.rear] = item
        self.count += 1
        return True

    def dequeue(self):
        if self.is_empty():
            return None
        item = self.data[self.front]
        self.data[self.front] = None
        self.front = (self.front + 1) % self.kapasitas
        self.count -= 1
        return item

    def peek(self):
        return None if self.is_empty() else self.data[self.front]

    def peek_belakang(self):
        if self.is_empty():
            return None
        return self.data[(self.front + self.count - 1) % self.kapasitas]

    def to_list(self):
        hasil = []
        for i in range(self.count):
            hasil.append(self.data[(self.front + i) % self.kapasitas])
        return hasil

    # --- khusus UNDO ---
    def push_front(self, item):
        """Undo sortir: kembalikan paket ke posisi terdepan."""
        if self.is_full():
            return False
        self.front = (self.front - 1) % self.kapasitas
        self.data[self.front] = item
        self.count += 1
        return True

    def pop_belakang(self):
        """Undo penerimaan: tarik paket yang terakhir masuk."""
        if self.is_empty():
            return None
        idx = (self.front + self.count - 1) % self.kapasitas
        item = self.data[idx]
        self.data[idx] = None
        self.count -= 1
        self.rear = (self.front + self.count - 1) % self.kapasitas
        return item


# ---------------------------------------------------------------------------
# MODUL 7: STACK (LIFO) - array dengan penanda top
# ---------------------------------------------------------------------------
class Stack:
    def __init__(self, kapasitas):
        self.kapasitas = kapasitas
        self.data = []

    def is_empty(self):
        return len(self.data) == 0

    def is_full(self):
        return len(self.data) >= self.kapasitas

    def size(self):
        return len(self.data)

    def push(self, item):
        if self.is_full():
            return False
        self.data.append(item)
        return True

    def pop(self):
        return None if self.is_empty() else self.data.pop()

    def peek(self):
        return None if self.is_empty() else self.data[-1]

    def to_list_teratas_dulu(self):
        hasil = []
        for i in range(len(self.data) - 1, -1, -1):
            hasil.append(self.data[i])
        return hasil

    def buang_dasar(self):
        """Buang entri paling lama bila stack penuh."""
        if not self.is_empty():
            self.data.pop(0)


# ---------------------------------------------------------------------------
# LOGIKA UTAMA
# ---------------------------------------------------------------------------
class EkspedisiHub:
    def __init__(self, file_data=FILE_DATA):
        self.file_data = file_data
        self.antrean = Queue(KAPASITAS_ANTREAN)   # FIFO: antrean sortir
        self.log = Stack(KAPASITAS_LOG)           # LIFO: log checkpoint / undo
        self.daftar_paket = []                    # list seluruh paket
        self.counter = 0

    def cari_paket(self, resi):
        for paket in self.daftar_paket:
            if paket.resi == resi:
                return paket
        return None

    def _buat_resi(self):
        self.counter += 1
        return f"EKH-{datetime.now().strftime('%Y%m%d')}-{self.counter:04d}"

    def _catat_log(self, aksi, paket, status_lama, status_baru, catatan=""):
        if self.log.is_full():
            self.log.buang_dasar()
        self.log.push({
            "aksi": aksi,
            "resi": paket.resi,
            "status_lama": status_lama,
            "status_baru": status_baru,
            "catatan": catatan,
            "waktu": waktu_sekarang(),
        })

    # ----- operasi utama -----
    def terima_paket(self, kategori, pengirim, penerima, tujuan, berat, jarak,
                     layanan, asuransi=False, packing=False):
        if self.antrean.is_full():
            raise ValueError(
                f"Antrean penuh (kapasitas {self.antrean.kapasitas} paket). "
                "Sortir paket terlebih dahulu.")
        paket = buat_paket(kategori, pengirim, penerima, tujuan, berat, jarak,
                           layanan, asuransi, packing)
        paket.resi = self._buat_resi()
        paket.tambah_jejak(STATUS_MENUNGGU,
                           "Diterima di pos drop-off, masuk antrean sortir")
        self.daftar_paket.append(paket)
        self.antrean.enqueue(paket)
        self._catat_log("TERIMA", paket, "-", STATUS_MENUNGGU)
        self.simpan()
        return paket

    def proses_sortir(self):
        """Dequeue paket terdepan (FIFO)."""
        paket = self.antrean.dequeue()
        if paket is None:
            return None
        lama = paket.status
        paket.tambah_jejak(STATUS_DISORTIR, "Selesai disortir, siap kirim")
        self._catat_log("SORTIR", paket, lama, STATUS_DISORTIR)
        self.simpan()
        return paket

    def kirim_paket(self, resi):
        paket = self.cari_paket(resi)
        if paket is None:
            raise ValueError("Resi tidak ditemukan.")
        if paket.status != STATUS_DISORTIR:
            raise ValueError("Hanya paket berstatus 'Disortir' yang bisa dikirim.")
        lama = paket.status
        paket.tambah_jejak(STATUS_DIKIRIM, "Diserahkan ke kurir")
        self._catat_log("KIRIM", paket, lama, STATUS_DIKIRIM)
        self.simpan()
        return paket

    def catat_pemeriksaan(self, resi, catatan):
        """Push log pemeriksaan yang perlu dicek ulang."""
        paket = self.cari_paket(resi)
        if paket is None:
            raise ValueError("Resi tidak ditemukan.")
        if not catatan.strip():
            raise ValueError("Catatan pemeriksaan tidak boleh kosong.")
        paket.perlu_cek = True
        paket.tambah_catatan("CHECKPOINT", catatan.strip())
        self._catat_log("CEK", paket, paket.status, paket.status, catatan.strip())
        self.simpan()
        return paket

    def undo_terakhir(self):
        """Pop log teratas (LIFO) dan kembalikan efeknya."""
        entri = self.log.peek()
        if entri is None:
            return None
        paket = self.cari_paket(entri["resi"])
        aksi = entri["aksi"]

        if paket is not None:
            if aksi == "TERIMA":
                if self.antrean.peek_belakang() is paket:
                    self.antrean.pop_belakang()
                self.daftar_paket.remove(paket)
            elif aksi == "SORTIR":
                if not self.antrean.push_front(paket):
                    raise ValueError("Antrean penuh, undo sortir tidak bisa dilakukan.")
                paket.status = entri["status_lama"]
                paket.tambah_catatan("UNDO", "Sortir dibatalkan, kembali ke antrean terdepan")
            elif aksi == "KIRIM":
                paket.status = entri["status_lama"]
                paket.tambah_catatan("UNDO", "Pengiriman dibatalkan")
            elif aksi == "CEK":
                paket.tambah_catatan("UNDO", "Catatan pemeriksaan dicabut")
                self.log.pop()                      # keluarkan dulu, lalu cek sisa
                masih_ada = False
                for e in self.log.data:             # perulangan
                    if e["aksi"] == "CEK" and e["resi"] == paket.resi:
                        masih_ada = True
                        break
                paket.perlu_cek = masih_ada
                self.simpan()
                return entri
        self.log.pop()
        self.simpan()
        return entri

    # ----- statistik -----
    def total_pendapatan(self):
        total = 0
        for p in self.daftar_paket:
            total += p.ongkir
        return total

    def jumlah_per_status(self):
        hitung = {STATUS_MENUNGGU: 0, STATUS_DISORTIR: 0, STATUS_DIKIRIM: 0}
        for p in self.daftar_paket:
            hitung[p.status] = hitung.get(p.status, 0) + 1
        return hitung

    # ----- FILE I/O -----
    def simpan(self):
        data = {
            "counter": self.counter,
            "paket": [p.to_dict() for p in self.daftar_paket],
            "antrean": [p.resi for p in self.antrean.to_list()],
            "log": self.log.data,
        }
        sementara = self.file_data + ".tmp"
        with open(sementara, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(sementara, self.file_data)

    def muat(self):
        if not os.path.exists(self.file_data):
            return False
        try:
            with open(self.file_data, "r", encoding="utf-8") as f:
                data = json.load(f)
            daftar = [paket_dari_dict(d) for d in data.get("paket", [])]
        except (OSError, ValueError, KeyError):
            return False
        self.counter = data.get("counter", 0)
        self.daftar_paket = daftar
        self.antrean = Queue(KAPASITAS_ANTREAN)
        for resi in data.get("antrean", []):
            paket = self.cari_paket(resi)
            if paket is not None:
                self.antrean.enqueue(paket)
        self.log = Stack(KAPASITAS_LOG)
        for entri in data.get("log", []):
            self.log.push(entri)
        return True

    def ekspor_csv(self, path):
        kolom = ["resi", "pengirim", "penerima", "tujuan", "berat", "jarak",
                 "kategori", "layanan", "ongkir", "status", "waktu_masuk"]
        with open(path, "w", newline="", encoding="utf-8") as f:
            penulis = csv.writer(f)
            penulis.writerow(kolom)
            for p in self.daftar_paket:
                penulis.writerow([p.resi, p.pengirim, p.penerima, p.tujuan, p.berat,
                                  p.jarak, p.kategori, p.layanan, p.ongkir,
                                  p.status, p.waktu_masuk])

    def teks_nota(self, paket):
        r = paket.hitung_ongkir()
        baris = [
            "=" * 44,
            "          EKSPEDISIHUB - NOTA PENGIRIMAN",
            "=" * 44,
            f"No. Resi   : {paket.resi or '-'}",
            f"Waktu      : {paket.waktu_masuk}",
            f"Pengirim   : {paket.pengirim}",
            f"Penerima   : {paket.penerima}",
            f"Tujuan     : {paket.tujuan} ({paket.jarak:g} km)",
            f"Kategori   : {paket.kategori}",
            f"Layanan    : {paket.layanan}",
            f"Berat      : {paket.berat:g} kg (ditagih {r['berat_tagih']} kg)",
            "-" * 44,
            f"Biaya zona jarak   : {rupiah(r['biaya_zona'])}",
            f"Biaya berat        : {rupiah(r['biaya_berat'])}",
            f"Pengali layanan    : x{r['pengali']}",
            f"Biaya penanganan   : {rupiah(r['penanganan'])}",
            f"Asuransi           : {rupiah(r['asuransi'])}",
            f"Packing tambahan   : {rupiah(r['packing'])}",
            "-" * 44,
            f"TOTAL ONGKIR       : {rupiah(r['total'])}",
            "=" * 44,
        ]
        return "\n".join(baris)

    def simpan_nota(self, paket, path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.teks_nota(paket))


# ---------------------------------------------------------------------------
# MODUL 8: GUI (tkinter)
# ---------------------------------------------------------------------------
class AplikasiGUI:
    def __init__(self, root):
        self.root = root
        self.hub = EkspedisiHub()
        self.hub.muat()

        root.title("EkspedisiHub - Antrean Sortir & Riwayat Transit")
        root.geometry("1020x660")
        root.minsize(920, 580)

        self._terapkan_tema()
        self._buat_header()
        self.tab = ttk.Notebook(root)
        self.tab.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self._buat_tab_terima()
        self._buat_tab_antrean()
        self._buat_tab_log()
        self._buat_tab_riwayat()
        self.refresh_semua()

    # ---------- tema warna ----------
    def _terapkan_tema(self):
        """Terapkan WARNA ke semua tabel (Treeview) lewat ttk.Style."""
        gaya = ttk.Style()
        gaya.theme_use("clam")   # wajib agar warna tabel berlaku di Windows
        gaya.configure("Treeview",
                       background=WARNA["tabel_bg"],
                       fieldbackground=WARNA["tabel_bg"],
                       foreground=WARNA["tabel_teks"])
        gaya.configure("Treeview.Heading",
                       background=WARNA["tabel_judul_bg"],
                       foreground=WARNA["tabel_judul_teks"])
        gaya.map("Treeview",
                 background=[("selected", WARNA["tabel_dipilih"])],
                 foreground=[("selected", "white")])
        gaya.map("Treeview.Heading",
                 background=[("active", WARNA["tabel_judul_bg"])])

    # ---------- header ----------
    def _buat_header(self):
        bar = tk.Frame(self.root, bg=WARNA["header_bg"])
        bar.pack(fill="x")
        tk.Label(bar, text="EkspedisiHub", bg=WARNA["header_bg"],
                 fg=WARNA["header_judul"],
                 font=("Arial", 18, "bold")).pack(side="left", padx=14, pady=10)
        tk.Label(bar, text="Sistem Antrean Sortir Paket & Pelacakan Riwayat Transit",
                 bg=WARNA["header_bg"], fg=WARNA["header_subjudul"],
                 font=("Arial", 10)).pack(side="left")
        self.lbl_statistik = tk.Label(bar, text="", bg=WARNA["header_bg"],
                                      fg=WARNA["header_statistik"],
                                      font=("Arial", 10, "bold"))
        self.lbl_statistik.pack(side="right", padx=14)

    def _isi_teks(self, widget, teks):
        widget.config(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", teks)
        widget.config(state="disabled")

    # ---------- tab 1: terima paket ----------
    def _buat_tab_terima(self):
        f = ttk.Frame(self.tab, padding=16)
        self.tab.add(f, text="1. Terima Paket")

        form = ttk.LabelFrame(f, text="Data Paket", padding=12)
        form.pack(side="left", fill="y")

        self.var_pengirim = tk.StringVar()
        self.var_penerima = tk.StringVar()
        self.var_tujuan = tk.StringVar()
        self.var_berat = tk.StringVar()
        self.var_jarak = tk.StringVar()
        self.var_kategori = tk.StringVar(value="Paket Reguler")
        self.var_layanan = tk.StringVar(value="Reguler")
        self.var_asuransi = tk.IntVar()
        self.var_packing = tk.IntVar()

        # Label + Entry (perulangan)
        kolom_input = [
            ("Nama Pengirim", self.var_pengirim),
            ("Nama Penerima", self.var_penerima),
            ("Kota Tujuan", self.var_tujuan),
            ("Berat (kg)", self.var_berat),
            ("Jarak (km)", self.var_jarak),
        ]
        for i, (label, var) in enumerate(kolom_input):
            ttk.Label(form, text=label).grid(row=i, column=0, sticky="w", pady=5)
            ttk.Entry(form, textvariable=var, width=30).grid(row=i, column=1, pady=5, padx=8)

        # Combobox
        ttk.Label(form, text="Kategori").grid(row=5, column=0, sticky="w", pady=5)
        ttk.Combobox(form, textvariable=self.var_kategori, state="readonly",
                     values=list(KELAS_KATEGORI), width=27).grid(row=5, column=1, pady=5, padx=8)

        # Radiobutton
        ttk.Label(form, text="Layanan").grid(row=6, column=0, sticky="w", pady=5)
        frame_layanan = ttk.Frame(form)
        frame_layanan.grid(row=6, column=1, sticky="w", padx=8)
        for nama in PENGALI_LAYANAN:
            ttk.Radiobutton(frame_layanan, text=nama, variable=self.var_layanan,
                            value=nama).pack(side="left", padx=(0, 12))

        # Checkbutton
        ttk.Label(form, text="Tambahan").grid(row=7, column=0, sticky="nw", pady=5)
        frame_tambah = ttk.Frame(form)
        frame_tambah.grid(row=7, column=1, sticky="w", padx=8)
        ttk.Checkbutton(frame_tambah, text=f"Asuransi (+{rupiah(BIAYA_ASURANSI)})",
                        variable=self.var_asuransi).pack(anchor="w")
        ttk.Checkbutton(frame_tambah, text=f"Packing tambahan (+{rupiah(BIAYA_PACKING)})",
                        variable=self.var_packing).pack(anchor="w")

        # Button
        tombol = ttk.Frame(form)
        tombol.grid(row=8, column=0, columnspan=2, pady=(14, 0))
        ttk.Button(tombol, text="Hitung Ongkir", command=self.aksi_hitung).pack(side="left", padx=4)
        ttk.Button(tombol, text="Terima & Masuk Antrean", command=self.aksi_terima).pack(side="left", padx=4)
        ttk.Button(tombol, text="Reset", command=self.reset_form).pack(side="left", padx=4)

        hasil = ttk.LabelFrame(f, text="Rincian Ongkir / Nota", padding=12)
        hasil.pack(side="left", fill="both", expand=True, padx=(16, 0))
        self.txt_ongkir = tk.Text(hasil, height=14, state="disabled",
                                  font=("Consolas", 11), bg=WARNA["kotak_teks_bg"], relief="flat")
        self.txt_ongkir.pack(fill="both", expand=True)

    def _baca_form(self):
        """Baca form -> objek Paket (raise ValueError jika tidak valid)."""
        berat = baca_angka(self.var_berat.get(), "Berat")
        jarak = baca_angka(self.var_jarak.get(), "Jarak")
        return buat_paket(
            self.var_kategori.get(), self.var_pengirim.get(),
            self.var_penerima.get(), self.var_tujuan.get(), berat, jarak,
            self.var_layanan.get(), self.var_asuransi.get() == 1,
            self.var_packing.get() == 1)

    def aksi_hitung(self):
        try:
            paket = self._baca_form()
        except ValueError as e:
            messagebox.showerror("Input tidak valid", str(e))
            return
        self._isi_teks(self.txt_ongkir, self.hub.teks_nota(paket))

    def aksi_terima(self):
        try:
            paket = self._baca_form()
            paket = self.hub.terima_paket(
                paket.kategori, paket.pengirim, paket.penerima, paket.tujuan,
                paket.berat, paket.jarak, paket.layanan,
                paket.asuransi, paket.packing)
        except ValueError as e:
            messagebox.showerror("Gagal menerima paket", str(e))
            return
        self._isi_teks(self.txt_ongkir, self.hub.teks_nota(paket))
        self.reset_form(hapus_hasil=False)
        self.refresh_semua()
        messagebox.showinfo("Paket diterima",
                            f"Resi {paket.resi} masuk antrean sortir "
                            f"(posisi ke-{self.hub.antrean.size()}).")

    def reset_form(self, hapus_hasil=True):
        for var in (self.var_pengirim, self.var_penerima, self.var_tujuan,
                    self.var_berat, self.var_jarak):
            var.set("")
        self.var_asuransi.set(0)
        self.var_packing.set(0)
        self.var_layanan.set("Reguler")
        if hapus_hasil:
            self._isi_teks(self.txt_ongkir, "")

    # ---------- tab 2: antrean ----------
    def _buat_tab_antrean(self):
        f = ttk.Frame(self.tab, padding=12)
        self.tab.add(f, text="2. Antrean Sortir (FIFO)")

        self.lbl_depan = ttk.Label(f, text="", font=("Arial", 11, "bold"))
        self.lbl_depan.pack(anchor="w", pady=(0, 8))

        kolom = ("no", "resi", "rute", "berat", "kategori", "layanan", "ongkir", "masuk")
        judul = ("No", "Resi", "Pengirim -> Tujuan", "Berat", "Kategori",
                 "Layanan", "Ongkir", "Waktu Masuk")
        lebar = (40, 150, 230, 60, 140, 80, 100, 140)
        self.tree_antrean = ttk.Treeview(f, columns=kolom, show="headings", height=14)
        for k, j, w in zip(kolom, judul, lebar):
            self.tree_antrean.heading(k, text=j)
            self.tree_antrean.column(k, width=w, anchor="w")
        self.tree_antrean.pack(fill="both", expand=True)

        bawah = ttk.Frame(f)
        bawah.pack(fill="x", pady=(10, 0))
        ttk.Button(bawah, text="Proses Sortir Paket Terdepan",
                   command=self.aksi_sortir).pack(side="left")
        ttk.Label(bawah, text="  Paket yang masuk lebih dulu akan diproses lebih dulu.",
                  foreground=WARNA["teks_keterangan"]).pack(side="left")

    def aksi_sortir(self):
        paket = self.hub.proses_sortir()
        if paket is None:
            messagebox.showinfo("Antrean kosong", "Tidak ada paket yang menunggu sortir.")
            return
        self.refresh_semua()
        messagebox.showinfo("Sortir selesai",
                            f"{paket.resi} ({paket.tujuan}) selesai disortir.")

    # ---------- tab 3: log / stack ----------
    def _buat_tab_log(self):
        f = ttk.Frame(self.tab, padding=12)
        self.tab.add(f, text="3. Log Checkpoint (LIFO)")

        atas = ttk.LabelFrame(f, text="Catat Pemeriksaan Baru (Push)", padding=10)
        atas.pack(fill="x")
        self.var_resi_cek = tk.StringVar()
        self.var_catatan = tk.StringVar()
        ttk.Label(atas, text="No. Resi").grid(row=0, column=0, sticky="w")
        ttk.Entry(atas, textvariable=self.var_resi_cek, width=24).grid(row=0, column=1, padx=8)
        ttk.Label(atas, text="Catatan").grid(row=0, column=2, sticky="w")
        ttk.Entry(atas, textvariable=self.var_catatan, width=44).grid(row=0, column=3, padx=8)
        ttk.Button(atas, text="Catat Pemeriksaan", command=self.aksi_catat).grid(row=0, column=4)

        kolom = ("waktu", "aksi", "resi", "perubahan", "catatan")
        judul = ("Waktu", "Aksi", "Resi", "Perubahan Status", "Catatan")
        lebar = (140, 70, 150, 250, 300)
        self.tree_log = ttk.Treeview(f, columns=kolom, show="headings", height=13)
        for k, j, w in zip(kolom, judul, lebar):
            self.tree_log.heading(k, text=j)
            self.tree_log.column(k, width=w, anchor="w")
        self.tree_log.pack(fill="both", expand=True, pady=10)
        self.tree_log.tag_configure("atas", background=WARNA["baris_teratas"],
                                    foreground=WARNA["tabel_teks"])

        bawah = ttk.Frame(f)
        bawah.pack(fill="x")
        ttk.Button(bawah, text="Lihat Teratas (Peek)", command=self.aksi_peek).pack(side="left")
        ttk.Button(bawah, text="Undo Aksi Terakhir (Pop)", command=self.aksi_undo).pack(side="left", padx=8)
        ttk.Label(bawah, text="Baris paling atas (kuning) = aksi terakhir yang akan dibatalkan.",
                  foreground=WARNA["teks_keterangan"]).pack(side="left", padx=8)

    def aksi_catat(self):
        try:
            self.hub.catat_pemeriksaan(self.var_resi_cek.get().strip(), self.var_catatan.get())
        except ValueError as e:
            messagebox.showerror("Gagal", str(e))
            return
        self.var_catatan.set("")
        self.refresh_semua()

    def aksi_peek(self):
        e = self.hub.log.peek()
        if e is None:
            messagebox.showinfo("Log kosong", "Belum ada log checkpoint.")
            return
        messagebox.showinfo(
            "Log teratas",
            f"Aksi   : {e['aksi']}\nResi   : {e['resi']}\n"
            f"Status : {e['status_lama']} -> {e['status_baru']}\n"
            f"Waktu  : {e['waktu']}\nCatatan: {e['catatan'] or '-'}")

    def aksi_undo(self):
        e = self.hub.log.peek()
        if e is None:
            messagebox.showinfo("Log kosong", "Tidak ada aksi untuk di-undo.")
            return
        if not messagebox.askyesno("Konfirmasi Undo",
                                   f"Batalkan aksi {e['aksi']} pada {e['resi']}?"):
            return
        try:
            self.hub.undo_terakhir()
        except ValueError as err:
            messagebox.showerror("Undo gagal", str(err))
            return
        self.refresh_semua()

    # ---------- tab 4: riwayat ----------
    def _buat_tab_riwayat(self):
        f = ttk.Frame(self.tab, padding=12)
        self.tab.add(f, text="4. Riwayat & Pelacakan")

        atas = ttk.Frame(f)
        atas.pack(fill="x")
        ttk.Label(atas, text="Cari (resi / nama / tujuan):").pack(side="left")
        self.var_cari = tk.StringVar()
        self.var_cari.trace_add("write", lambda *_: self.refresh_riwayat())
        ttk.Entry(atas, textvariable=self.var_cari, width=30).pack(side="left", padx=8)
        ttk.Label(atas, text="Status:").pack(side="left", padx=(12, 0))
        self.var_filter = tk.StringVar(value="Semua")
        cb = ttk.Combobox(atas, textvariable=self.var_filter, state="readonly", width=18,
                          values=["Semua", STATUS_MENUNGGU, STATUS_DISORTIR, STATUS_DIKIRIM])
        cb.pack(side="left", padx=6)
        cb.bind("<<ComboboxSelected>>", lambda _e: self.refresh_riwayat())

        kolom = ("resi", "penerima", "tujuan", "kategori", "ongkir", "status")
        judul = ("Resi", "Penerima", "Tujuan", "Kategori", "Ongkir", "Status")
        lebar = (150, 150, 120, 140, 100, 130)
        self.tree_riwayat = ttk.Treeview(f, columns=kolom, show="headings", height=8)
        for k, j, w in zip(kolom, judul, lebar):
            self.tree_riwayat.heading(k, text=j)
            self.tree_riwayat.column(k, width=w, anchor="w")
        self.tree_riwayat.pack(fill="x", pady=8)
        self.tree_riwayat.tag_configure("cek", background=WARNA["baris_perlu_cek"],
                                        foreground=WARNA["tabel_teks"])
        self.tree_riwayat.bind("<<TreeviewSelect>>", lambda _e: self.tampil_jejak())

        ttk.Label(f, text="Jejak transit paket terpilih:").pack(anchor="w")
        self.txt_jejak = tk.Text(f, height=9, state="disabled", font=("Consolas", 10),
                                 bg=WARNA["kotak_teks_bg"], relief="flat")
        self.txt_jejak.pack(fill="both", expand=True, pady=(2, 8))

        bawah = ttk.Frame(f)
        bawah.pack(fill="x")
        ttk.Button(bawah, text="Tandai Dikirim", command=self.aksi_kirim).pack(side="left")
        ttk.Button(bawah, text="Simpan Nota (.txt)", command=self.aksi_nota).pack(side="left", padx=8)
        ttk.Button(bawah, text="Ekspor Semua (.csv)", command=self.aksi_csv).pack(side="left")

    def _resi_terpilih(self):
        pilih = self.tree_riwayat.selection()
        if not pilih:
            return None
        return self.tree_riwayat.item(pilih[0], "values")[0]

    def tampil_jejak(self):
        resi = self._resi_terpilih()
        paket = self.hub.cari_paket(resi) if resi else None
        if paket is None:
            self._isi_teks(self.txt_jejak, "")
            return
        baris = [f"{paket.resi}  ->  {paket.status}", "-" * 60]
        for j in paket.jejak:
            baris.append(j)
        self._isi_teks(self.txt_jejak, "\n".join(baris))

    def aksi_kirim(self):
        resi = self._resi_terpilih()
        if resi is None:
            messagebox.showinfo("Pilih paket", "Pilih satu paket pada tabel terlebih dahulu.")
            return
        try:
            self.hub.kirim_paket(resi)
        except ValueError as e:
            messagebox.showerror("Tidak bisa dikirim", str(e))
            return
        self.refresh_semua()

    def aksi_nota(self):
        resi = self._resi_terpilih()
        paket = self.hub.cari_paket(resi) if resi else None
        if paket is None:
            messagebox.showinfo("Pilih paket", "Pilih satu paket pada tabel terlebih dahulu.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".txt", initialfile=f"Nota_{paket.resi}.txt",
            filetypes=[("Teks", "*.txt")])
        if path:
            self.hub.simpan_nota(paket, path)
            messagebox.showinfo("Tersimpan", f"Nota disimpan di:\n{path}")

    def aksi_csv(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", initialfile="riwayat_paket.csv",
            filetypes=[("CSV", "*.csv")])
        if path:
            self.hub.ekspor_csv(path)
            messagebox.showinfo("Tersimpan", f"Data diekspor ke:\n{path}")

    # ---------- refresh ----------
    def refresh_semua(self):
        self.refresh_antrean()
        self.refresh_log()
        self.refresh_riwayat()
        s = self.hub.jumlah_per_status()
        self.lbl_statistik.config(
            text=f"Antrean: {s[STATUS_MENUNGGU]}  |  Disortir: {s[STATUS_DISORTIR]}  |  "
                 f"Dikirim: {s[STATUS_DIKIRIM]}  |  Total ongkir: {rupiah(self.hub.total_pendapatan())}")

    def refresh_antrean(self):
        self.tree_antrean.delete(*self.tree_antrean.get_children())
        nomor = 1
        for p in self.hub.antrean.to_list():
            self.tree_antrean.insert("", "end", values=(
                nomor, p.resi, f"{p.pengirim} -> {p.tujuan}", f"{p.berat:g} kg",
                p.kategori, p.layanan, rupiah(p.ongkir), p.waktu_masuk))
            nomor += 1
        info = f"Terisi {self.hub.antrean.size()}/{self.hub.antrean.kapasitas}"
        depan = self.hub.antrean.peek()
        if depan is None:
            self.lbl_depan.config(text=f"Antrean kosong.   |   {info}")
        else:
            self.lbl_depan.config(
                text=f"Terdepan: {depan.resi}  ({depan.pengirim} -> {depan.tujuan})   |   {info}")

    def refresh_log(self):
        self.tree_log.delete(*self.tree_log.get_children())
        urutan = 0
        for e in self.hub.log.to_list_teratas_dulu():
            tag = ("atas",) if urutan == 0 else ()
            self.tree_log.insert("", "end", tags=tag, values=(
                e["waktu"], e["aksi"], e["resi"],
                f"{e['status_lama']} -> {e['status_baru']}", e["catatan"]))
            urutan += 1

    def refresh_riwayat(self):
        if not hasattr(self, "tree_riwayat"):
            return
        kata = self.var_cari.get().strip().lower()
        filter_status = self.var_filter.get()
        self.tree_riwayat.delete(*self.tree_riwayat.get_children())
        for p in reversed(self.hub.daftar_paket):          # terbaru di atas
            if filter_status != "Semua" and p.status != filter_status:
                continue
            gabungan = f"{p.resi} {p.pengirim} {p.penerima} {p.tujuan}".lower()
            if kata and kata not in gabungan:
                continue
            tanda = " (!)" if p.perlu_cek else ""
            tag = ("cek",) if p.perlu_cek else ()
            self.tree_riwayat.insert("", "end", tags=tag, values=(
                p.resi, p.penerima, p.tujuan, p.kategori,
                rupiah(p.ongkir), p.status + tanda))
        self.tampil_jejak()


def main():
    root = tk.Tk()
    AplikasiGUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
