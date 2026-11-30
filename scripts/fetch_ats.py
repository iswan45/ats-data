"""Tarik data ATS dari API publik dasbor Kemendikdasmen dan tulis 2 file JSON:

  public/wilayah.json  - tabel wilayah (provinsi, kab/kota, kecamatan), kolom seperti
                         "Tabel jumlah ATS per provinsi" di dasbor
  public/sekolah.json  - tabel satuan pendidikan, kolom seperti
                         "Daftar satuan pendidikan" di dasbor
  public/meta.json     - info tanggal data, dipakai untuk cek perubahan

Hanya pakai pustaka standar Python.
Pemakaian: python scripts/fetch_ats.py [--out public] [--skip-if-same URL_META_LAMA]
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta

BASE = "https://ats.data.kemendikdasmen.go.id/ats-v2/api/v1/publik/"
UA = "Mozilla/5.0 (compatible; ats-data-bot/1.0; +https://github.com/iswan45/ats-data)"
WORKERS = 4
WIB = timezone(timedelta(hours=7))

# Kolom DO per tingkat yang ditampilkan dasbor (tingkat 14 tidak ditampilkan di dasbor)
TINGKAT = [("kel-a", "do_kel_a"), ("kel-b", "do_kel_b"), ("kb", "do_kb"), ("tpa", "do_tpa"),
           ("sps", "do_sps")] + [(str(i), f"do_{i}") for i in range(1, 14)]
LEVEL = {1: "provinsi", 2: "kab_kota", 3: "kecamatan"}


def get(path, tries=5):
    url = BASE + path
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code < 500 and e.code != 429:
                raise RuntimeError(f"{url} -> HTTP {e.code}") from e
            err = e
        except Exception as e:  # jaringan putus, timeout, dll.
            err = e
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"{url} gagal setelah {tries} percobaan: {err}")


def baris_wilayah(r, nama_prov, nama_kab):
    dpt = {x["kode"]: x["jumlah"] for x in r.get("do_per_tingkat") or []}
    ltm = {x["kode"]: x["jumlah"] for x in r.get("ltm_per_kelas") or []}
    lvl = r["id_level_wilayah"]
    row = {
        "level": LEVEL.get(lvl, str(lvl)),
        "kode_wilayah": r["kode_wilayah"],
        "kode_kemendagri": r.get("kode_kemendagri"),
        "induk_kode_wilayah": r.get("mst_kode_wilayah"),
        "provinsi": r["wilayah"] if lvl == 1 else nama_prov,
        "kab_kota": r["wilayah"] if lvl == 2 else nama_kab,
        "kecamatan": r["wilayah"] if lvl == 3 else None,
        "wilayah": r["wilayah"],
        "bpb": r.get("ats_bpb", 0),
    }
    for kode, kolom in TINGKAT:
        row[kolom] = dpt.get(kode, 0)
    row["jumlah_do"] = r.get("ats_do", 0)
    row["ltm_6"] = ltm.get("6", 0)
    row["ltm_9"] = ltm.get("9", 0)
    row["jumlah_ltm"] = r.get("ats_ltm", 0)
    row["total"] = r.get("ats", 0)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="public")
    ap.add_argument("--skip-if-same", help="URL meta.json versi yang sedang terbit")
    a = ap.parse_args()

    tahun = get("referensi/tahun-ajaran")["data"][0]
    nas = get("grafik?kode_wilayah=000000")
    prov = get("rekap-wilayah?id_level_wilayah=1&rinci=true")
    tgl = prov.get("meta", {}).get("tanggal_pemutakhiran") or nas.get("meta", {}).get("tanggal_pemutakhiran")
    print("tanggal_pemutakhiran:", tgl, flush=True)

    if a.skip_if_same:
        try:
            req = urllib.request.Request(a.skip_if_same, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                lama = json.load(r)
            if lama.get("tanggal_pemutakhiran") == tgl and tgl:
                print("Data sumber belum berubah, tidak perlu diperbarui.")
                gh = os.environ.get("GITHUB_OUTPUT")
                if gh:
                    open(gh, "a").write("changed=false\n")
                return
        except Exception as e:
            print("Tidak bisa membaca meta lama, lanjut tarik penuh:", e)

    prov = prov["data"]
    kab = get("rekap-wilayah?id_level_wilayah=2&rinci=true")["data"]
    nama = {r["kode_wilayah"]: r["wilayah"] for r in prov + kab}
    kab_prov = {r["kode_wilayah"]: r["mst_kode_wilayah"] for r in kab}

    def per_kab(k):
        code = k["kode_wilayah"]
        kec = get(f"rekap-wilayah?id_level_wilayah=3&mst_kode_wilayah={code}&rinci=true")["data"]
        sp = get(f"satuan-pendidikan?kode_wilayah={code}")["data"]
        return code, kec, sp

    kec_all, sek_all, n = [], [], 0
    with ThreadPoolExecutor(WORKERS) as ex:
        for code, kec, sp in ex.map(per_kab, kab):
            kec_all += kec
            sek_all += [(code, s) for s in sp]
            n += 1
            if n % 50 == 0:
                print(f"{n}/{len(kab)} kab/kota", flush=True)

    wilayah = [baris_wilayah(r, r["wilayah"], None) for r in prov]
    wilayah += [baris_wilayah(r, nama.get(r["mst_kode_wilayah"]), None) for r in kab]
    wilayah += [baris_wilayah(r, nama.get(kab_prov.get(r["mst_kode_wilayah"])), nama.get(r["mst_kode_wilayah"]))
                for r in kec_all]

    # Urutan seperti dasbor: per kab/kota, total terbesar dulu
    sek_all.sort(key=lambda t: (t[0], -(t[1]["ats_do"] + t[1]["ats_ltm"]), t[1]["nama"]))
    sekolah, no, prev = [], 0, None
    for code, s in sek_all:
        no = no + 1 if code == prev else 1
        prev = code
        sekolah.append({
            "no": no,
            "provinsi": nama.get(kab_prov.get(code)),
            "kab_kota": nama.get(code),
            "kode_kab_kota": code,
            "kecamatan": s.get("kecamatan"),
            "kode_wilayah": s.get("kode_wilayah"),
            "npsn": s.get("npsn"),
            "satuan_pendidikan": s.get("nama"),
            "bentuk_pendidikan": s.get("bentuk_pendidikan"),
            "status": s.get("status_sekolah"),
            "do": s.get("ats_do", 0),
            "ltm": s.get("ats_ltm", 0),
            "total": s.get("ats_do", 0) + s.get("ats_ltm", 0),
        })

    meta = {
        "sumber": "https://ats.data.kemendikdasmen.go.id/dasbor/grafik-sebaran",
        "tahun_ajaran": tahun.get("tahun_ajaran"),
        "tanggal_cutoff": tahun.get("tanggal_cutoff"),
        "tanggal_pemutakhiran": tgl,
        "ditarik_pada": datetime.now(WIB).isoformat(timespec="seconds"),
        "jumlah_wilayah": {"provinsi": len(prov), "kab_kota": len(kab), "kecamatan": len(kec_all)},
        "jumlah_sekolah": len(sekolah),
        "total_ats_nasional_6_18": nas["data"].get("ats"),
        "catatan": "ATS usia 6-18. total wilayah = BPB + DO + LTM. Data sekolah = DO/LTM menurut "
                   "satuan pendidikan terakhir anak (tanpa BPB). Kolom DO tingkat 14 tidak disertakan, sama seperti dasbor.",
    }

    # Pengecekan sederhana sebelum terbit
    if len(prov) < 38 or len(kab) < 500 or len(sekolah) < 100000:
        sys.exit(f"Data tidak lengkap, batal terbit: prov={len(prov)} kab={len(kab)} sekolah={len(sekolah)}")

    os.makedirs(a.out, exist_ok=True)
    dump = lambda name, obj: json.dump(obj, open(os.path.join(a.out, name), "w", encoding="utf-8"),
                                       ensure_ascii=False, separators=(",", ":"))
    dump("wilayah.json", {"meta": meta, "data": wilayah})
    dump("sekolah.json", {"meta": meta, "data": sekolah})
    dump("meta.json", meta)
    print(f"Selesai: {len(wilayah)} baris wilayah, {len(sekolah)} sekolah")
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh:
        open(gh, "a").write("changed=true\n")


if __name__ == "__main__":
    main()
