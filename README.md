# ats-data

API JSON harian data Anak Tidak Sekolah (ATS) dari [dasbor ATS Kemendikdasmen](https://ats.data.kemendikdasmen.go.id/dasbor/grafik-sebaran).

## Endpoint

| URL | Isi |
|---|---|
| `https://iswan45.github.io/ats-data/wilayah.json` | Tabel wilayah: provinsi, kab/kota, kecamatan |
| `https://iswan45.github.io/ats-data/sekolah.json` | Tabel satuan pendidikan |
| `https://iswan45.github.io/ats-data/meta.json` | Tanggal pemutakhiran dan jumlah baris |

Setiap file berbentuk `{"meta": {...}, "data": [...]}`.

**wilayah.json**: `level` (provinsi/kab_kota/kecamatan), `kode_wilayah`, `kode_kemendagri`, `induk_kode_wilayah`, `provinsi`, `kab_kota`, `kecamatan`, `wilayah`, `bpb`, `do_kel_a`, `do_kel_b`, `do_kb`, `do_tpa`, `do_sps`, `do_1` … `do_13`, `jumlah_do`, `ltm_6`, `ltm_9`, `jumlah_ltm`, `total`.

**sekolah.json**: `no` (peringkat dalam kab/kota, total terbesar dulu), `provinsi`, `kab_kota`, `kode_kab_kota`, `kecamatan`, `kode_wilayah`, `npsn`, `satuan_pendidikan`, `bentuk_pendidikan`, `status`, `do`, `ltm`, `total`.

## Jadwal

Workflow `.github/workflows/update.yml` jalan setiap hari pukul 05.17 WIB. Kalau `tanggal_pemutakhiran` di sumber sama dengan yang sudah terbit, tidak ada penarikan ulang. Untuk menarik paksa: tab **Actions** → *Update data ATS harian* → **Run workflow** → centang *paksa*.

## Catatan

- Total wilayah = BPB + DO + LTM (ATS usia 6–18), sama dengan kolom Total di dasbor.
- Data sekolah = DO/LTM menurut satuan pendidikan terakhir anak, dikelompokkan menurut lokasi sekolah; BPB tidak punya sekolah sehingga tidak ada di file ini.
- DO tingkat 14 tidak disertakan karena tidak ditampilkan di dasbor.
- API sumber tidak resmi didokumentasikan; strukturnya bisa berubah sewaktu-waktu. Run yang gagal akan terlihat di tab Actions dan GitHub mengirim email notifikasi.
# ats-data
