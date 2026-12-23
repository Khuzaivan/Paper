# Protokol Main Experiment V2.1 — mean-before-RF

Status: usulan pembekuan protokol sebelum main, 17 Desember 2026. Belum disetujui pembimbing. Bukan hasil eksperimen. Gunakan bersama `Evaluation_Metrics_Aggregated.md` dan `Main_Schedule_Audit_V2_Private.json`. Bila diterima, dokumentasikan tanggal persetujuan, versi script main, dan hash protokol sebelum menjalankan model.

## 1. Lingkup

Komparasi lima konfigurasi LLM-provider pada tugas menjelaskan prediksi Random Forest dengan SHAP dan sembilan chunk referensi tetap. Satu kondisi, bukan ablation SHAP/RAG, bukan komparasi classifier. Ground truth adalah acuan faithfulness terhadap model dan input, bukan kebenaran kimia. Lima sampel dipertahankan dari pemilihan awal, satu kode per kategori A/C/D/E/F.

## 2. Data yang dibekukan secara operasional

- Mean aritmetika 60 pembacaan × 10 sensor per sesi sebelum RF. 54 baris training, 27 testing. RF 200 pohon, entropy, random_state=42, parameter lain sesuai aggregation_report.json. SHAP pada satu baris agregat untuk kelas prediksi; additivity 135 pemeriksaan.
- Status masih provisional_mean_before_rf_pending_session_and_classifier_confirmation. Batas sesi diasumsikan dari urutan baris, belum dikonfirmasi Noval. Semua 27 kode teh overlap antarsesi; bukan evaluasi generalisasi kode baru. Mean membuang dinamika waktu. Tidak ada verifikasi kimia. Jika data/aturan berubah, buat versi baru dan ulangi eksperimen dengan acuan baru; jangan menimpa hasil.
- Penggunaan sementara atas snapshot ini untuk komparasi LLM bersifat eksploratif sampai pembimbing mengonfirmasi. Tidak mengklaim validasi data final. Hash input, truth, RAG, prompt, metrics dan manifest ada di JSON pendamping; truth tidak dikirim ke LLM.

## 3. Eksekusi

- 5 model × 5 sampel × 3 repeat = 75 job; 15 per model. Satu sesi CLI/HTTP baru per job sesuai script; seed jadwal 42 (bukan seed generasi). Serial, jeda 4 detik; timeout parameter 300 detik (HTTP connect/read bukan jaminan wall-clock). OpenRouter max_tokens=8192, OpenCode default model; sampling default masing-masing. Alias/routing bisa berubah, bukan kontrol arsitektur. Catat ID, provider aktual jika tersedia, versi CLI, timestamp, latency, usage dan status. Gunakan lingkungan/jaringan yang sama sejauh mungkin.
- Model: opencode/big-pickle; opencode/iceman-free; opencode/mimo-v2.6-flash-free; opencode/deepseek-v4.1-flash-free; nvidia/nemotron-3-ultra-550b-a55b:free (OpenRouter).
- Usulan kebijakan utama: first-attempt per job merupakan dataset utama, tanpa retry manual dan tanpa substitusi model. Bila akses diblokir, pause; lanjutkan job yang belum dicoba setelah akses pulih. Percobaan gagal tetap tercatat; retry diagnostik jika diperlukan dilakukan terpisah setelah main dan tidak mengganti first-attempt. CLI/provider dapat melakukan retry internal yang tidak seluruhnya teramati. Jangan menghapus kegagalan, mengubah prompt atau parameter selama main. Job belum dijalankan dilaporkan sebagai not_attempted, bukan halusinasi; bila main terhenti permanen, skor end-to-end memakai denominator 15 dan keterbatasan cakupan dilaporkan.
- Izin pengiriman data ke layanan eksternal diperlukan; audit tool bukan sandbox; katalog/price cap hanya mengurangi risiko biaya OpenRouter, bukan menjamin kuota/biaya provider lain.
- Simpan hasil di Results/main_aggregated dan evaluasi di Evaluation/main_aggregated_v2; tidak mencampur pilot lama maupun pilot PEONY.

## 4. Evaluasi dan audit

Gunakan definisi toleransi, 46 slot, HR terstruktur, FA/RA/SA/VA/SVA, top-3, negative set/recall, Q, consistency, coverage, JSON validity, success dan latency dari Evaluation_Metrics_Aggregated.md. HR = 100(C+U)/(S+C+U); tanpa klaim = NA. Job gagal tidak mendapat HR=0. Latency hanya respons sukses untuk median/mean/P95; kegagalan dilaporkan terpisah. Urutan array salah adalah diagnostik format; rank dinilai berdasarkan nama sensor. Laporkan first-attempt, cakupan, dan jumlah klaim.

Usulan audit terbatas: 25 job terjadwal (satu repeat per sampel, repeat yang sama di semua model; seed audit 20261217), bukan memilih narasi terbaik. Review semua klaim atomik S/C/U/X beserta bukti dan lima komponen NC. Reviewer manusia menerima narasi dengan audit_id, input dan konteks, tanpa identitas model. File jadwal private jangan dibagikan ke reviewer. Audit ganda independen di lima job terpilih (satu per model, satu per sampel), jika valid; plus semua klaim C/U/ambigu sebagai pemeriksaan tambahan. Catat kesepakatan label sebelum konsensus pada unit klaim sama. Kegagalan tidak diganti. Jika reviewer kedua tidak tersedia, laporkan tanpa klaim audit independen. Sisa 50 job dapat dinilai AI-assisted sebagai diagnostik; bukan audit manusia. HR narasi subset dilaporkan dengan denominator klaim dan jumlah narasi valid; NC subset end-to-end pada 5 job/model (gagal=0). NC 15 job/model jika tersedia dilaporkan terpisah dan status validasinya dinyatakan.

## 5. Aturan pemilihan yang diusulkan sebelum main

Ambang: ≥12/15 valid, ≥1 valid tiap sampel, structured coverage ≥80%. Tambahan untuk pemilihan berdasarkan audit subset: semua 5 narasi terpilih per model valid dan diperiksa manusia, NC subset ≥80%. Ini operasional dan mengadaptasi ambang NC penuh pada draf metrik karena audit terbatas; tidak menyebut NC subset sebagai NC keseluruhan. Bandingkan HR narasi tervalidasi (micro, terendah), HR terstruktur (terendah), Q (tertinggi), NC subset, success rate, consistency tetap, median latency (terendah), tanpa pembulatan saat mengurutkan. Jika belum ada audit manusia, hanya ranking otomatis sementara (HR terstruktur, Q, success rate, CS, latency; NC dilaporkan terpisah). Tidak mengklaim pemenang definitif jika audit subset tidak lengkap atau semua gagal eligibility. Hasil deskriptif lima sampel, repeat bukan sampel independen.

## 6. Syarat pembukaan main

1. Terima protokol dan batasan snapshot sementara untuk komparasi LLM; konfirmasi sesi/RF dengan Noval sebelum klaim final paper.
2. Script main dan evaluator main masih dikunci pada versi pilot. Siapkan versi main terpisah, validasi hash/protokol, first-attempt policy, test jadwal, resume, kegagalan dan scoring offline sebelum menjalankan API. Jangan membuka lock dengan edit manual.
3. Pastikan reviewer untuk audit dan izin data eksternal. Paper Erben belum teridentifikasi; jangan mengklaim metrik berasal dari paper tersebut sebelum verifikasi. Dasar metrik lainnya mengikuti draf sebelumnya.
4. Jalankan dry run 75 jobs tanpa API. Bekukan versi dan catat persetujuan. Bila ada perubahan material sebelum main, revisi protokol; setelah main, catat sebagai perubahan pasca-eksperimen, bukan aturan awal.
