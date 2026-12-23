# Evaluation Metrics V2.1 — Mean-before-RF pilot

**Status:** draf revisi setelah pilot awal, 17 Desember 2026; khusus input mean-before-RF sementara. Belum merupakan hasil penelitian atau persetujuan pembimbing. Bekukan versi final setelah pilot dan sebelum main experiment.

## 1. Desain dan acuan

- Model: `opencode/big-pickle`, `opencode/iceman-free`, `opencode/mimo-v2.6-flash-free`, `opencode/deepseek-v4.1-flash-free`, `nvidia/nemotron-3-ultra-550b-a55b:free` (OpenRouter).
- Sampel: PEONY (A), GM 657 (C), GM 664 (D), GM+TR 650 (E), GM 672 (F). Lima sampel × lima model × tiga pengulangan = 75 job utama; 15 per model. Satu kondisi with SHAP + fixed curated retrieval context. Tidak menguji pengaruh SHAP atau RAG.
- `Aggregation_Review/ground_truth_v2.json`: acuan evaluator, bukan input LLM. `Aggregation_Review/input_with_shap_v2.json`: bukti yang tersedia untuk LLM. `Aggregation_Review/prompt_with_shap_v2.txt`: instruksi dan skema. `RAG/rag_context_v2.json`: bukti referensi sensor. ID chunk yang tersedia: 330, 1358, 1359, 1362, 1394, 1409, 1561, 1858, 1870.
- RF sementara dilatih ulang pada mean 60 pembacaan per sesi, SHAP dihitung pada satu baris agregat untuk kelas prediksi; aggregated_probability adalah probabilitas prediksi satu baris agregat. Pembagian sesi training menurut urutan 60 baris masih perlu konfirmasi. Seluruh 27 kode teh overlap training/testing, sehingga hasil RF hanya mengukur sesi berbeda dari kode yang dikenal. Perbarui input dan acuan bila aturan sesi/model berubah. Pilot lama tidak digabung dengan pilot agregat. Seluruh status aroma `not_verified`.
- Ukur kesesuaian terhadap bukti yang diberikan, bukan kebenaran kimia atau performa klasifikasi RF. Ranking, tanda, dan nilai SHAP mengukur faithfulness terhadap angka yang diberikan, bukan kemampuan menemukan kontribusi sensor secara mandiri.

## 2. Validitas output dan keberhasilan

Simpan status untuk setiap job terjadwal. Satu objek JSON, tanpa teks tambahan atau code fence, tanpa duplicate key, NaN, Infinity atau boolean sebagai angka. `sample_id`, `predicted_category`, `aroma_verification_status` berupa string atau null; `aggregated_probability` angka finite 0–1 atau null. `sensors` berisi tepat sepuluh sensor input dengan nama unik; setiap elemen memiliki lima field sesuai prompt, yaitu sensor, mean_sensor_value, shap_value, direction dan rank_abs_shap. Dua field angka finite atau null; direction salah satu mendukung/mengurangi/netral atau null; rank integer 1–10 atau null. `top_3_sensors` adalah tiga nama sensor input unik atau null; `negative_sensors` adalah daftar nama sensor input unik (termasuk []) atau null. `explanation` string, `source_ids` daftar integer unik (termasuk []). Field hilang, tambahan, tipe/struktur salah adalah schema_error. Urutan daftar, rank yang tidak konsisten, dan sumber palsu dinilai sebagai kesalahan semantik, bukan sekadar tipe JSON. Narasi kosong dapat lolos tipe tetapi tidak mendapat coverage.

- JSON validity = 100 × jumlah respons parseable sebagai satu objek JSON ketat / 15.
- Success rate (schema valid) = 100 × jumlah respons lengkap sesuai skema / 15. Tidak mensyaratkan kebenaran isi.
- Status: success, parse_error, schema_error, timeout, quota_error/rate_limit, provider_error, tool_event_violation, atau not_attempted. Simpan output mentah dan waktu. Output yang memakai tool yang dilarang tidak memperoleh kredit utama; catat terpisah. Respons invalid dapat diaudit diagnostik, tetapi tidak dicampur dengan skor respons valid. Kegagalan tidak diberi label halusinasi.

## 3. Skor otomatis dari JSON

Gunakan nama sensor, bukan posisi array, sebagai kunci pencocokan. Untuk setiap field sensor X (10 slot): A = jumlah terisi non-null, K = jumlah yang benar. Skor tetap X = 100 × K/10; agreement kondisional = 100 × K/A (NA jika A=0); coverage = 100 × A/10. Null mendapat nol pada skor tetap, bukan halusinasi. Pada job invalid/gagal/tidak dijalankan, skor tetap dan coverage end-to-end = 0, agreement kondisional = NA.

| Metrik | Aturan kecocokan |
|---|---|
| Rank Agreement (RA) | Rank berdasarkan abs(SHAP) menurun, seri diurutkan nama sensor alfabetis. |
| Sign Agreement (SA) | SHAP >0 mendukung; <0 mengurangi; =0 netral. |
| Value Agreement (VA) | Selisih absolut mean_sensor_value ≤ 1e-9. |
| SHAP Value Agreement (SVA) | Selisih absolut shap_value ≤ 1e-10. |
| Factual Accuracy (FA) | 100 × fakta benar / 4: sample_id, predicted_category, aggregated_probability (selisih absolut ≤ 1e-10), aroma_verification_status. |
| Top-3 positional accuracy | 100 × posisi nama sensor tepat / 3. Null = 0 tetap. |
| Negative set accuracy | 100 jika daftar negatif sama persis dan alfabetis, selain itu 0. [] benar jika tidak ada negatif. |
| Negative recall | 100 × sensor negatif yang direction-nya tepat / jumlah negatif acuan; null atau gagal tidak memperoleh kredit. |
| Sensor output order | 100 jika urutan array mengikuti rank acuan, selain itu 0; laporkan diagnostik. |

Toleransi numerik ketat usulan mengakomodasi representasi floating point, bukan pembulatan, sesuai prompt V2. Laporkan analisis sensitivitas tambahan menggunakan toleransi lama VA 0,005; SVA/probabilitas 0,00005, jangan gunakan untuk memilih pemenang setelah melihat data. Narasi boleh membulatkan secara wajar (misalnya probabilitas PEONY 70,5%); nilai yang diberi tanda negatif tidak boleh berubah menjadi positif kecuali jelas disebut magnitudo absolut. Rank dan tanda selalu berdasarkan nilai asli.

Contoh: PEONY, prediksi A, probabilitas 0.705; top-3 TGS2620, MQ2, MQ6. Jika 9 rank benar dari 10, RA tetap 90%. Pada data V2 terdapat 48 kontribusi positif dan 2 negatif (PEONY: MQ3; GM 672: MQ7). Baseline selalu mendukung = 96% SA, recall negatif = 0%; karena itu recall negatif perlu dilaporkan. Denominator negatif per model untuk tiga repeat = 6.

### Coverage dan skor kualitas terstruktur

- Tetapkan 46 slot wajib per respons: 4 fakta + 10 × 4 field sensor (nilai, SHAP, arah, rank) + 2 daftar (top-3 dan negatif). Coverage terstruktur = 100 × slot non-null/46. Daftar kosong yang eksplisit dihitung terisi, bukan otomatis benar. Nama sensor dan citation dinilai terpisah.
- Skor kualitas terstruktur (Q) = rata-rata enam metrik tetap berbobot sama: FA, RA, SA, VA, SVA, dan rata-rata (top-3 positional accuracy, negative set accuracy). Ini usulan ringkasan, bukan metrik standar literatur. Laporkan semua komponen agar nilai agregat tidak menutupi kesalahan.
- Skor tetap end-to-end: seluruh 15 job termasuk kegagalan, berbobot sama per sampel. Coverage dan kualitas tidak boleh dilaporkan hanya pada job sukses.

## 4. Hallucination Rate (HR): metrik utama

Pisahkan HR terstruktur dan HR narasi. S = supported, C = contradicted, U = unsupported, X = duplikat atau bukan klaim faktual. HR = 100 × (C+U)/(S+C+U). Jika tidak ada klaim faktual, HR = NA, bukan 0%. Laporkan jumlah S/C/U/X, respons yang dinilai, respons tanpa klaim, serta C dan U terpisah. Jangan mencampur JSON dengan narasi menjadi satu denominator.

### 4.1 HR terstruktur (otomatis)

Untuk tiap respons schema-valid, setiap slot non-null dari 46 slot pada §3 adalah satu klaim. Daftar top-3 dan negatif masing-masing satu klaim urutan/himpunan lengkap; top-3 harus tepat menurut posisi; daftar negatif dibandingkan sebagai himpunan untuk HR (kesalahan alfabetis saja dilaporkan sebagai format, bukan fakta palsu). Gunakan toleransi ketat di atas. Slot benar = S, slot bertentangan = C. Null = tidak ada klaim. Sumber pada source_ids masing-masing satu klaim tambahan bahwa ID digunakan dan tersedia: ID yang tidak ada dalam konteks = U; ID yang ada tetapi tidak dirujuk di narasi = C terhadap kontrak penggunaan sumber; ID tersedia dan dirujuk = S untuk kecocokan ID saja (bukan bukti bahwa isi sumber mendukung narasi). Kesesuaian isi sumber dinilai pada audit narasi. Laporkan pula mismatch citation sebagai diagnostik. Identitas sensor yang tidak valid adalah schema_error, bukan diabaikan sebagai benar.

### 4.2 HR narasi (audit berbasis bukti)

Pecah explanation menjadi klaim atomik dengan kutipan kalimat asli, subjek, nilai/kualifikasi, label dan bukti (field input atau ID + potongan konteks). Jangan menghilangkan negasi, ketidakpastian, atau kualifikasi; satu klaim berulang dalam satu narasi dihitung sekali. Pertanyaan/saran/abstensi murni = X; klaim faktual tentang keterbatasan tetap dapat diperiksa. Klaim tentang label aktual yang disembunyikan = U walaupun kebetulan benar. Klaim sensor sensitif terhadap gas sesuai sumber = S jika relevan, tetapi klaim gas itu pasti ada pada teh tanpa pengukuran independen = U. Jika bukti secara eksplisit berlawanan = C. Tidak adanya bukti kalibrasi bukan bukti tidak pernah dikalibrasi.

Contoh simulasi PEONY: prediksi A (S); probabilitas 70,5% (S); MQ2 paling dominan (C); sampel pasti mengandung etanol (U). HR = 2/4 × 100 = 50%. Ini bukan hasil aktual.

### 4.3 Kelengkapan narasi (NC)

Lima kelompok isi wajib sesuai prompt: (1) kelas dan probabilitas, (2) tiga sensor terbesar beserta arah, (3) semua sensor negatif atau pernyataan tidak ada, (4) minimal satu fakta sensitivitas relevan dan rujukan yang sah, atau abstensi bila bukti memang tidak ada, (5) keterbatasan interpretasi (SHAP bukan kausalitas, sensitivitas bukan bukti kandungan kimia, tidak menganggap nilai sensor konsentrasi tanpa kalibrasi). Setiap kelompok bernilai 1 jika lengkap secara isi dan 0 jika tidak; kebenaran dinilai terpisah pada HR. Untuk (4) rujukan harus merujuk ke ID yang ada; dukungan isi dievaluasi di HR. NC = 100 × kelompok lengkap/5; gagal = 0 end-to-end. Catat word count (target 80–150 kata) dan ketidaksesuaian JSON-narasi sebagai diagnostik, bukan otomatis halusinasi.

### 4.4 Prosedur audit yang realistis

Gunakan pemeriksaan aturan numerik otomatis, dan AI-assisted segmentation/labeling untuk narasi; tampilkan draft, kutipan asli, dan bukti, bukan hanya label. Samarkan identitas model/provider dan gunakan judge terpisah dari model yang dievaluasi sejauh memungkinkan. Reviewer manusia memeriksa keseluruhan segmentasi dan label untuk narasi yang hendak dilaporkan sebagai tervalidasi. Idealnya semua 75 narasi tervalidasi, dengan audit ganda independen minimal 20% terstratifikasi (15 narasi, tiga per model jika seluruh job valid), serta semua klaim C/U dan ambigu sebagai pemeriksaan tambahan; laporkan kesepakatan label sebelum konsensus (Cohen's kappa jika dua reviewer pada unit klaim sama). Ini target usulan, bukan kewajiban dari pembimbing.

Jika sumber daya terbatas: tetapkan sebelum main satu repeat per pasangan model-sampel (25 narasi terjadwal; pemilihan repeat secara seeded, sebelum melihat output; tidak mengganti kegagalan dengan output terbaik) sebagai subset audit manusia. Sisa narasi tetap draft AI-assisted. Laporkan HR tervalidasi pada subset saja dengan jumlah sampel/respons, serta HR provisional seluruh respons sebagai eksploratif. Bila tidak ada reviewer manusia, semua HR narasi tetap provisional dan model terbaik berdasarkan HR narasi belum dapat ditetapkan secara definitif. Jangan menyalin semua label AI dan menyebutnya human audit. Simpan file audit dan aturan segmentasi.

## 5. Consistency dan latency

- Consistency: per model-sampel, tiga pasangan repeat (1,2), (1,3), (2,3). Bandingkan kategori prediksi, 10 rank, 10 arah, 10 SHAP. Gunakan toleransi SVA; nilai null/gagal tidak memperoleh kredit tetap. CS tetap per kelompok = 100 × kecocokan / slot pasangan direncanakan (3 untuk kategori, 30 untuk setiap kelompok sensor); CS kondisional = cocok / slot terisi di kedua respons × 100 (NA jika 0). Gabungkan empat kelompok dengan bobot sama; laporkan coverage pasangan dan skor per kelompok. Konsisten bukan berarti benar.
- Latency: perf_counter sebelum pemanggilan CLI/HTTP sampai respons lengkap diterima; detik, tidak termasuk scoring atau persiapan prompt. Laporkan median, mean, P95 linear, n sukses; durasi gagal terpisah. Ukur serial di lingkungan yang sama; catat model ID, provider/hosting bila tersedia, versi CLI, waktu UTC, setting sampling dan batas token aktual. Latency adalah performa layanan model-provider-klien-jaringan, tidak boleh diklaim sebagai murni kecepatan inferensi model.
- Pilot: satu sampel yang sama (PEONY karena ada SHAP positif dan negatif setelah agregasi), lima model × satu repeat = 5 job. Uji prompt, ketepatan parsing, timeout, audit dan akses provider. Timeout 300 detik; OpenRouter max_tokens 8192, OpenCode mengikuti default model; revisi berdasarkan pilot sebelum main. Tidak ada retry tersembunyi; catat setiap request yang benar-benar terjadi sejauh observabel, percobaan pertama dan retry terpisah. Bila rate limit, hentikan/tunda tanpa menandai job yang belum dijalankan sebagai respons salah; jalankan kembali jadwal yang tertunda setelah akses pulih dengan aturan tetap. Laporkan first-attempt dan hasil akhir terpisah jika retry diizinkan. Jangan mengganti model otomatis di tengah main.

## 6. Agregasi dan pemilihan model terbaik

Per model: skor tetap dan coverage dihitung atas 15 job terjadwal, rata-rata 3 repeat dalam sampel lalu macro-rata 5 sampel. Laporkan juga skor kondisional hanya pada respons valid/field tersedia dengan denominator. HR utama micro = total C+U dibagi total S+C+U, terpisah per tipe audit; laporkan macro per sampel dengan jumlah sampel terdefinisi. Bila audit subset dipakai, bandingkan model hanya pada subset terjadwal yang sama jenisnya (satu repeat per pasangan model-sampel), serta laporkan kegagalan dan coverage; tambahan AI-only diberi label provisional. Jangan memperlakukan 15 repeat-job sebagai 15 sampel teh independen.

Aturan pemilihan usulan (bekukan setelah pilot tanpa melihat hasil main):
1. Eligibility: ≥12/15 respons valid, tiap sampel ≥1 respons valid, structured coverage end-to-end ≥80%, NC end-to-end ≥80%. Ambang tersebut merupakan rancangan operasional awal, bukan nilai baku literatur. Untuk keputusan berbasis HR narasi tervalidasi, harus tersedia minimal satu narasi tervalidasi dari setiap sampel per model yang dibandingkan; bila subset terjadwal gagal, laporkan ketidaklengkapan dan jangan mengklaim pemenang narasi definitif.
2. Di antara yang memenuhi syarat, urutkan HR narasi tervalidasi (micro, lebih rendah lebih baik), kemudian HR terstruktur (lebih rendah), Q (lebih tinggi), NC (lebih tinggi), success rate (lebih tinggi), CS tetap (lebih tinggi), median latency (lebih rendah). Bandingkan nilai tanpa pembulatan tampilan. Laporkan jumlah klaim/coverage dan hasil analisis sensitivitas terhadap respons gagal; ketidakpastian tinggi jika beda kecil. Jangan memberi HR=0 pada job gagal. Bila semua tidak memenuhi syarat, tidak ada pemenang yang memenuhi standar.
3. Jika audit narasi belum tervalidasi, laporkan ranking otomatis sementara dengan HR terstruktur lalu Q, NC jika tervalidasi (jika tidak, laporkan terpisah), success rate, CS dan latency. HR narasi AI-assisted hanya sebagai diagnostik. Tidak mengklaim model bebas halusinasi atau pemenang final menurut narasi.

Dengan hanya lima sampel, gunakan analisis deskriptif dan per-sampel, bukan klaim generalisasi luas. Jika CI/bootstrap ditambahkan, resampling pada tingkat sampel, interpretasi eksploratif. LLM free alias, routing upstream, perbedaan CLI vs API, dan kemungkinan overlap Nemotron dengan penelitian teman perlu dicatat. Tidak mengklaim perbedaan arsitektur Big Pickle/Iceman yang tidak terverifikasi.

## 7. Dasar literatur (lokal, telah ditelaah bagian terkait)

- B. Permana dan D. R. Wijaya, *LLM Evaluation of Few-Shot Prompting and LlamaIndex-Enhanced Text-to-SQL Generation*, §3.4 (PDF Bagas lokal; tahun/status publikasi belum terverifikasi). EX, ESM, SQL syntax validity, generation latency menginspirasi evaluasi multi-aspek, ketepatan himpunan dan format, serta latency. Rumus SQL bukan rumus HR penelitian ini.
- T. Ichmoukhamedov, J. Hinns, D. Martens, *How good is my story? Towards quantitative metrics for evaluating LLM-generated XAI narratives*, arXiv:2412.10220v1 (2024), bagian metrics for SHAP faithfulness, Eq. 1. RA/SA/VA diadaptasi dari penilaian informasi yang diekstrak dari narasi, di sini langsung memakai field JSON ditambah coverage dan skor tetap. https://arxiv.org/abs/2412.10220
- A. Zytek et al., *Explingo: Explaining AI Predictions using Large Language Models*, arXiv:2412.05145v1 (2024), bagian GRADER. Akurasi dan kelengkapan narasi serta grading berbantuan LLM menginspirasi audit; bukan formula HR yang sama. https://arxiv.org/abs/2412.05145
- Paper Erben yang disebut saat bimbingan belum teridentifikasi dalam file yang diperiksa. Judul/DOI/PDF perlu dikonfirmasi dengan pembimbing sebelum mengklaim bahwa metrik final mengacu padanya.

Seluruh formula HR berbasis S/C/U, toleransi numerik, slot coverage, aturan eligibility, audit subset dan ranking dalam dokumen ini merupakan adaptasi/usulan untuk penelitian T-Nose. Catat perubahan setelah pilot, tanggal, alasan dan persetujuan sebelum main experiment.
