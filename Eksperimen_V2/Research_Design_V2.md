# Research Design V2 — LLM Comparison

Status: rancangan awal, 17 Desember 2026. Khusus paper, bukan pengembangan aplikasi.

## Judul sementara
Comparative Evaluation of Large Language Models for SHAP-Based Explanation of Tea Aroma Classification Using Electronic Nose

## Tujuan dan pertanyaan penelitian
Menentukan model LLM yang paling mampu menghasilkan penjelasan hasil klasifikasi teh yang lengkap, akurat, dan konsisten dengan bukti sensor serta SHAP, dengan halusinasi serendah mungkin.

1. Bagaimana perbedaan hallucination rate, factual accuracy, dan SHAP faithfulness antar-LLM pada input identik?
2. Bagaimana perbedaan kelengkapan, konsistensi, keberhasilan keluaran JSON, dan latency antar-konfigurasi model-provider?
3. Model mana yang paling memenuhi kriteria pemilihan yang ditetapkan sebelum eksperimen?

## Rancangan eksperimen (usulan)
- Lima model LLM, berbeda dari daftar model teman satu proyek; akses gratis lintas provider melalui API resmi. ID model, provider, versi dan batas akses difinalisasi setelah smoke test.
- Lima kode sampel, satu per kategori aktual A, C, D, E, F (verifikasi ulang terhadap dataset sebelum seleksi). Aturan seleksi ditetapkan sebelum melihat keluaran LLM.
- Satu kondisi: with SHAP dan konteks referensi RAG tetap; tiga pengulangan independen. Total 5 x 5 x 3 = 75 job utama, di luar smoke test dan pilot.
- Input identik: nilai sensor, prediksi dan probabilitas model klasifikasi, kontribusi SHAP bertanda, serta konteks referensi. Ground truth tidak boleh membocorkan informasi tambahan di luar kondisi input.
- Keluaran: JSON terstruktur dan penjelasan naratif. Catat konfigurasi sampling, batas token, waktu, model/provider, respons mentah, kegagalan dan retry; gunakan parameter yang setara sejauh didukung. Latency mencakup efek provider dan jaringan, bukan murni kecepatan model.

## Evaluasi dan pemilihan model
- Hallucination Rate: klaim yang bertentangan atau tidak didukung dibagi jumlah klaim faktual yang dapat dinilai. Laporkan terpisah untuk keluaran terstruktur dan narasi; anotasi narasi berbantuan AI harus dinyatakan sementara sampai divalidasi.
- Factual Accuracy, SHAP rank/sign/value agreement, coverage, consistency, JSON validity, success rate dan response latency sebagai metrik pendukung. Tetapkan definisi, toleransi numerik, ambang kelengkapan dan aturan pemeringkatan sebelum main experiment. Hindari memberi keuntungan pada respons kosong atau job gagal.
- Usulan seleksi: prioritaskan kelengkapan dan keberhasilan yang memadai, kemudian halusinasi terendah, faithfulness dan akurasi tertinggi; latency sebagai pembeda jika kualitas setara. Ambang dan urutan final perlu difinalisasi sebelum pengujian.
- Bandingkan pada sampel yang sama, laporkan kegagalan provider terpisah, dan batasi kesimpulan pada lima sampel yang diuji. Tiga pengulangan bukan tiga sampel independen. Nol halusinasi teramati bukan jaminan bebas halusinasi secara umum.

## Batasan dan dependensi
- Random Forest dan SHAP lama dapat dipakai untuk pengembangan/pilot sementara. Jika metode agregasi atau model klasifikasi berubah, hasil prediksi, SHAP, ground truth dan input final dibuat ulang; main experiment menggunakan versi yang dibekukan.
- SHAP menjelaskan kontribusi pada prediksi model, bukan identifikasi senyawa atau bukti kausal aroma. Tidak menyimpulkan pengaruh SHAP/RAG karena tidak ada kondisi kontrol.
- Paper Erben dan Bagas perlu ditelaah sebelum definisi evaluasi final. Research gap dan novelty belum dianggap tervalidasi.
- Komparasi model klasifikasi dan pengembangan aplikasi dikesampingkan untuk tahap LLM saat ini.

## Langkah berikutnya
Pilih satu sampel per kategori dari ground truth dan catat metode seleksinya; validasi data terhadap dataset dan keluaran model klasifikasi sebelum membekukan input final.
