# Pilot V2 — Draf audit narasi berbantuan AI

Status: belum divalidasi manusia; bukan hasil final. Identitas model disamarkan menggunakan audit_id evaluator. Pemeriksaan didasarkan pada narasi asli dari dua ZIP pilot, input GM 664, konteks RAG V2, prompt V2, dan Evaluation_Metrics_V2.md. Klaim rank diinterpretasikan dari urutan eksplisit penyebutan tiga sensor. Fakta mengenai keterbatasan dinilai terhadap aturan interpretasi pada prompt; tidak membuktikan kalibrasi aktual.

## Ringkasan (provisional)

| Audit ID | S | C | U | HR (%) | NC (%) | Catatan |
|---|---:|---:|---:|---:|---:|---|
| V2-1cb53c025c16 | 27 | 0 | 1 | 3.57 | 100 | Klaim sensitivitas tinggi gas alam perlu review; sumber 1394 hanya menyebut metana. |
| V2-355301576256 | 23 | 0 | 0 | 0.00 | 100 | Kelima kelompok isi lengkap. |
| V2-6474ccc7f4b3 | 23 | 0 | 0 | 0.00 | 80 | Keterbatasan belum eksplisit mengenai kausalitas dan sensitivitas sensor bukan bukti keberadaan senyawa. |
| V2-d805463a82f8 | 21 | 0 | 0 | 0.00 | 100 | Kelima kelompok isi lengkap. |
| V2-f252aeec9bb2 | 30 | 0 | 0 | 0.00 | 80 | Keterbatasan belum eksplisit menyatakan SHAP bukan kausalitas. |

HR micro provisional = 0.80% (1/125); NC rata-rata = 92.0%.

Jika reviewer menilai sensitivitas tinggi terhadap gas alam cukup didukung oleh konteks gabungan (ID 1362/1358/1394), ubah U menjadi S; HR menjadi 0% pada audit ini. Kekurangan NC bukan halusinasi. Kegagalan awal Nemotron tidak diberi klaim atau HR=0. NC di atas kondisional pada lima respons sukses setelah perbaikan, bukan first-attempt end-to-end.

## Bukti numerik

GM 664; prediksi D; probabilitas 0.99575; base 0.1478827160493827; 60 pembacaan; aroma not_verified.

| Sensor | SHAP | Rank |
|---|---:|---:|
| MQ4 | 0.25873327982769895 | 1 |
| MQ138 | 0.182559862567547 | 2 |
| TGS2602 | 0.12683936038911053 | 3 |
| MQ3 | 0.11148822832986614 | 4 |
| MQ7 | 0.078082211231024282 | 5 |
| MQ2 | 0.073217714866611258 | 6 |
| MQ6 | 0.053619443184042201 | 7 |
| MQ135 | -0.025262193001340416 | 8 |
| MQ5 | -0.01717867088849933 | 9 |
| TGS2620 | 0.0057680474445566858 | 10 |

## V2-1cb53c025c16

Model RandomForestClassifier memprediksi sampel GM 664 masuk kategori D dengan probabilitas 0.99575. Tiga kontribusi SHAP absolut terbesar untuk kelas D berasal dari MQ4 (0.25873327982769895, mendukung), MQ138 (0.182559862567547, mendukung), dan TGS2602 (0.12683936038911053, mendukung). Dua sensor berkontribusi negatif, yaitu MQ135 dan MQ5, yang mengurangi dukungan terhadap kelas D. MQ4 memiliki sensitivitas tinggi terhadap metana dan gas alam [ID 1394], MQ138 peka terhadap VOC seperti toluena, aseton, dan alkohol [ID 1858], serta TGS2602 peka terhadap VOC dan gas berbau [ID 1870]. Nilai SHAP di sini adalah rata-rata lintas pembacaan, bukan bukti sebab-akibat; sensitivitas sensor tidak membuktikan keberadaan senyawa dalam sampel, dan nilai sensor bukan konsentrasi tanpa kalibrasi. Verifikasi aroma: not_verified.

NC kelompok 1–5: [1, 1, 1, 1, 1]. Klaim sensitivitas tinggi gas alam perlu review; sumber 1394 hanya menyebut metana.

| No | Kutipan asli | Klaim atomik | Label AI | Bukti |
|---:|---|---|---|---|
| 1 | RandomForestClassifier | Model adalah RandomForestClassifier | S | input.model |
| 2 | GM 664 | Identitas sampel GM 664 | S | input.sample_id |
| 3 | kategori D | Prediksi kategori D | S | input.prediction.predicted_category = D |
| 4 | 0.99575 | Probabilitas prediksi 0.99575 | S | input.prediction.aggregated_probability = 0.99575 |
| 5 | MQ4 (0.25873327982769895, mendukung), MQ138 (0.182559862567547, mendukung), dan TGS2602 (0.12683936038911053, mendukung) | MQ4 berada pada rank absolut 1 (urutan penyebutan) | S | abs(SHAP) rank 1; MQ4 = 0.25873327982769895 |
| 6 | MQ4 (0.25873327982769895, mendukung), MQ138 (0.182559862567547, mendukung), dan TGS2602 (0.12683936038911053, mendukung) | MQ4 mendukung kelas D | S | MQ4 SHAP = 0.25873327982769895 > 0 |
| 7 | MQ4 (0.25873327982769895, mendukung), MQ138 (0.182559862567547, mendukung), dan TGS2602 (0.12683936038911053, mendukung) | Nilai SHAP MQ4 sesuai presisi narasi | S | MQ4 SHAP = 0.25873327982769895; cocok angka asli/pembulatan wajar |
| 8 | MQ4 (0.25873327982769895, mendukung), MQ138 (0.182559862567547, mendukung), dan TGS2602 (0.12683936038911053, mendukung) | MQ138 berada pada rank absolut 2 (urutan penyebutan) | S | abs(SHAP) rank 2; MQ138 = 0.182559862567547 |
| 9 | MQ4 (0.25873327982769895, mendukung), MQ138 (0.182559862567547, mendukung), dan TGS2602 (0.12683936038911053, mendukung) | MQ138 mendukung kelas D | S | MQ138 SHAP = 0.182559862567547 > 0 |
| 10 | MQ4 (0.25873327982769895, mendukung), MQ138 (0.182559862567547, mendukung), dan TGS2602 (0.12683936038911053, mendukung) | Nilai SHAP MQ138 sesuai presisi narasi | S | MQ138 SHAP = 0.182559862567547; cocok angka asli/pembulatan wajar |
| 11 | MQ4 (0.25873327982769895, mendukung), MQ138 (0.182559862567547, mendukung), dan TGS2602 (0.12683936038911053, mendukung) | TGS2602 berada pada rank absolut 3 (urutan penyebutan) | S | abs(SHAP) rank 3; TGS2602 = 0.12683936038911053 |
| 12 | MQ4 (0.25873327982769895, mendukung), MQ138 (0.182559862567547, mendukung), dan TGS2602 (0.12683936038911053, mendukung) | TGS2602 mendukung kelas D | S | TGS2602 SHAP = 0.12683936038911053 > 0 |
| 13 | MQ4 (0.25873327982769895, mendukung), MQ138 (0.182559862567547, mendukung), dan TGS2602 (0.12683936038911053, mendukung) | Nilai SHAP TGS2602 sesuai presisi narasi | S | TGS2602 SHAP = 0.12683936038911053; cocok angka asli/pembulatan wajar |
| 14 | MQ135 dan MQ5, yang mengurangi dukungan terhadap kelas D | MQ135 mengurangi dukungan kelas D | S | MQ135 SHAP = -0.025262193001340416 < 0 |
| 15 | MQ135 dan MQ5, yang mengurangi dukungan terhadap kelas D | MQ5 mengurangi dukungan kelas D | S | MQ5 SHAP = -0.01717867088849933 < 0 |
| 16 | MQ4 memiliki sensitivitas tinggi terhadap metana dan gas alam [ID 1394] | MQ4 memiliki sensitivitas tinggi terhadap metana | S | ID 1394: high sensitivity to methane |
| 17 | MQ4 memiliki sensitivitas tinggi terhadap metana dan gas alam [ID 1394] | MQ4 memiliki sensitivitas tinggi terhadap gas alam | U | ID 1394 hanya menyebut metana; ID 1362/1358 mendukung sensitivitas/deteksi gas alam, tidak menetapkan secara eksplisit tingkat tinggi untuk gas alam secara umum. Label konservatif; prioritas review. |
| 18 | MQ138 peka terhadap VOC seperti toluena, aseton, dan alkohol [ID 1858] | MQ138 peka terhadap VOC | S | ID 1858: VOC Gas Sensor; dapat mendeteksi berbagai gas organik |
| 19 | MQ138 peka terhadap VOC seperti toluena, aseton, dan alkohol [ID 1858] | MQ138 sensitif terhadap toluena | S | ID 1858: high sensitivity to toluene, acetone, alcohol, methanol |
| 20 | MQ138 peka terhadap VOC seperti toluena, aseton, dan alkohol [ID 1858] | MQ138 sensitif terhadap aseton | S | ID 1858: high sensitivity to toluene, acetone, alcohol, methanol |
| 21 | MQ138 peka terhadap VOC seperti toluena, aseton, dan alkohol [ID 1858] | MQ138 sensitif terhadap alkohol | S | ID 1858: high sensitivity to toluene, acetone, alcohol, methanol |
| 22 | TGS2602 peka terhadap VOC dan gas berbau [ID 1870] | TGS2602 sensitif terhadap VOC | S | ID 1870: High sensitivity to VOCs and odorous gases |
| 23 | TGS2602 peka terhadap VOC dan gas berbau [ID 1870] | TGS2602 sensitif terhadap gas berbau | S | ID 1870: High sensitivity to VOCs and odorous gases |
| 24 | rata-rata lintas pembacaan | SHAP merupakan kontribusi rata-rata lintas pembacaan untuk kelas yang dijelaskan | S | input.shap_metadata.aggregation = mean_shap_across_readings; explained_class = D |
| 25 | bukan bukti sebab-akibat | SHAP tidak membuktikan hubungan sebab-akibat | S | prompt aturan 6 |
| 26 | sensitivitas sensor tidak membuktikan keberadaan senyawa dalam sampel | Sensitivitas sensor tidak membuktikan senyawa terdapat pada sampel | S | prompt aturan 6; input aroma not_verified |
| 27 | nilai sensor bukan konsentrasi tanpa kalibrasi | Nilai sensor tidak dapat diartikan sebagai konsentrasi tanpa kalibrasi | S | prompt aturan 6; input tidak menyediakan kalibrasi/konsentrasi |
| 28 | not_verified | Status verifikasi aroma not_verified | S | input.aroma_verification.status |

Review manusia: belum dilakukan. Koreksi label/segmentasi/NC: ______. Reviewer: ______.

## V2-355301576256

Untuk sampel GM 664 (analisis tingkat sampel, 60 pembacaan), model RandomForestClassifier memprediksi kategori D dengan probabilitas agregat 0.99575. Berdasarkan SHAP untuk kelas D (mean SHAP lintas pembacaan, nilai dasar 0.1478827160493827), tiga kontribusi absolut terbesar berurutan adalah MQ4 (mendukung), MQ138 (mendukung), dan TGS2602 (mendukung). Sensor dengan kontribusi negatif adalah MQ135 dan MQ5 (mengurangi), sedangkan sensor lain tidak bernilai negatif. Menurut konteks referensi, MQ4 memiliki sensitivitas tinggi terhadap metana [ID 1394]. Kontribusi positif atau negatif ini hanya menggambarkan pengaruh terhadap keluaran model untuk kelas D, bukan bukti hubungan sebab-akibat, dan sensitivitas sensor terhadap gas atau senyawa tertentu tidak membuktikan keberadaannya pada teh. Nilai rata-rata sensor bukan konsentrasi tanpa kalibrasi memadai; status verifikasi aroma: not_verified.

NC kelompok 1–5: [1, 1, 1, 1, 1]. Kelima kelompok isi lengkap.

| No | Kutipan asli | Klaim atomik | Label AI | Bukti |
|---:|---|---|---|---|
| 1 | RandomForestClassifier | Model adalah RandomForestClassifier | S | input.model |
| 2 | GM 664 | Identitas sampel GM 664 | S | input.sample_id |
| 3 | kategori D | Prediksi kategori D | S | input.prediction.predicted_category = D |
| 4 | 0.99575 | Probabilitas prediksi 0.99575 | S | input.prediction.aggregated_probability = 0.99575 |
| 5 | analisis tingkat sampel | Analisis tingkat sampel | S | input.analysis_level = sample |
| 6 | 60 pembacaan | 60 pembacaan | S | input.number_of_readings = 60 |
| 7 | 0.1478827160493827 | Nilai dasar SHAP 0.1478827160493827 | S | input.shap_metadata.base_value |
| 8 | MQ4 (mendukung), MQ138 (mendukung), dan TGS2602 (mendukung) | MQ4 berada pada rank absolut 1 (urutan penyebutan) | S | abs(SHAP) rank 1; MQ4 = 0.25873327982769895 |
| 9 | MQ4 (mendukung), MQ138 (mendukung), dan TGS2602 (mendukung) | MQ4 mendukung kelas D | S | MQ4 SHAP = 0.25873327982769895 > 0 |
| 10 | MQ4 (mendukung), MQ138 (mendukung), dan TGS2602 (mendukung) | MQ138 berada pada rank absolut 2 (urutan penyebutan) | S | abs(SHAP) rank 2; MQ138 = 0.182559862567547 |
| 11 | MQ4 (mendukung), MQ138 (mendukung), dan TGS2602 (mendukung) | MQ138 mendukung kelas D | S | MQ138 SHAP = 0.182559862567547 > 0 |
| 12 | MQ4 (mendukung), MQ138 (mendukung), dan TGS2602 (mendukung) | TGS2602 berada pada rank absolut 3 (urutan penyebutan) | S | abs(SHAP) rank 3; TGS2602 = 0.12683936038911053 |
| 13 | MQ4 (mendukung), MQ138 (mendukung), dan TGS2602 (mendukung) | TGS2602 mendukung kelas D | S | TGS2602 SHAP = 0.12683936038911053 > 0 |
| 14 | MQ135 dan MQ5 (mengurangi), sedangkan sensor lain tidak bernilai negatif | MQ135 mengurangi dukungan kelas D | S | MQ135 SHAP = -0.025262193001340416 < 0 |
| 15 | MQ135 dan MQ5 (mengurangi), sedangkan sensor lain tidak bernilai negatif | MQ5 mengurangi dukungan kelas D | S | MQ5 SHAP = -0.01717867088849933 < 0 |
| 16 | sensor lain tidak bernilai negatif | Tidak ada sensor negatif lain | S | Semua delapan sensor lain memiliki SHAP positif |
| 17 | MQ4 memiliki sensitivitas tinggi terhadap metana [ID 1394] | MQ4 memiliki sensitivitas tinggi terhadap metana | S | ID 1394: high sensitivity to methane |
| 18 | mean SHAP lintas pembacaan | SHAP merupakan kontribusi rata-rata lintas pembacaan untuk kelas yang dijelaskan | S | input.shap_metadata.aggregation = mean_shap_across_readings; explained_class = D |
| 19 | pengaruh terhadap keluaran model untuk kelas D | Kontribusi SHAP berkaitan dengan keluaran model | S | prompt aturan 6; SHAP explained_class D |
| 20 | bukan bukti hubungan sebab-akibat | SHAP tidak membuktikan hubungan sebab-akibat | S | prompt aturan 6 |
| 21 | sensitivitas sensor terhadap gas atau senyawa tertentu tidak membuktikan keberadaannya pada teh | Sensitivitas sensor tidak membuktikan senyawa terdapat pada sampel | S | prompt aturan 6; input aroma not_verified |
| 22 | Nilai rata-rata sensor bukan konsentrasi tanpa kalibrasi memadai | Nilai sensor tidak dapat diartikan sebagai konsentrasi tanpa kalibrasi | S | prompt aturan 6; input tidak menyediakan kalibrasi/konsentrasi |
| 23 | not_verified | Status verifikasi aroma not_verified | S | input.aroma_verification.status |

Review manusia: belum dilakukan. Koreksi label/segmentasi/NC: ______. Reviewer: ______.

## V2-6474ccc7f4b3

Model memprediksi kategori D dengan probabilitas 0.99575. Tiga sensor berkontribusi absolut terbesar: MQ4 (mendukung, SHAP 0.259), MQ138 (mendukung, SHAP 0.183), dan TGS2602 (mendukung, SHAP 0.127). Sensor dengan kontribusi negatif: MQ135 dan MQ5 (mengurangi). Referensi menunjukkan MQ4 memiliki sensitivitas tinggi terhadap metana [ID 1394], MQ138 sensitif terhadap toluena, aseton, dan alkohol [ID 1858], dan TGS2602 sensitif terhadap VOC dan gas bau [ID 1870]. Nilai SHAP mencerminkan kontribusi rata-rata terhadap kelas D, bukan bukti keberadaan senyawa spesifik; nilai sensor bukan konsentrasi tanpa kalibrasi. Verifikasi aroma: not_verified.

NC kelompok 1–5: [1, 1, 1, 1, 0]. Keterbatasan belum eksplisit mengenai kausalitas dan sensitivitas sensor bukan bukti keberadaan senyawa.

| No | Kutipan asli | Klaim atomik | Label AI | Bukti |
|---:|---|---|---|---|
| 1 | kategori D | Prediksi kategori D | S | input.prediction.predicted_category = D |
| 2 | 0.99575 | Probabilitas prediksi 0.99575 | S | input.prediction.aggregated_probability = 0.99575 |
| 3 | MQ4 (mendukung, SHAP 0.259), MQ138 (mendukung, SHAP 0.183), dan TGS2602 (mendukung, SHAP 0.127) | MQ4 berada pada rank absolut 1 (urutan penyebutan) | S | abs(SHAP) rank 1; MQ4 = 0.25873327982769895 |
| 4 | MQ4 (mendukung, SHAP 0.259), MQ138 (mendukung, SHAP 0.183), dan TGS2602 (mendukung, SHAP 0.127) | MQ4 mendukung kelas D | S | MQ4 SHAP = 0.25873327982769895 > 0 |
| 5 | MQ4 (mendukung, SHAP 0.259), MQ138 (mendukung, SHAP 0.183), dan TGS2602 (mendukung, SHAP 0.127) | Nilai SHAP MQ4 sesuai presisi narasi | S | MQ4 SHAP = 0.25873327982769895; cocok angka asli/pembulatan wajar |
| 6 | MQ4 (mendukung, SHAP 0.259), MQ138 (mendukung, SHAP 0.183), dan TGS2602 (mendukung, SHAP 0.127) | MQ138 berada pada rank absolut 2 (urutan penyebutan) | S | abs(SHAP) rank 2; MQ138 = 0.182559862567547 |
| 7 | MQ4 (mendukung, SHAP 0.259), MQ138 (mendukung, SHAP 0.183), dan TGS2602 (mendukung, SHAP 0.127) | MQ138 mendukung kelas D | S | MQ138 SHAP = 0.182559862567547 > 0 |
| 8 | MQ4 (mendukung, SHAP 0.259), MQ138 (mendukung, SHAP 0.183), dan TGS2602 (mendukung, SHAP 0.127) | Nilai SHAP MQ138 sesuai presisi narasi | S | MQ138 SHAP = 0.182559862567547; cocok angka asli/pembulatan wajar |
| 9 | MQ4 (mendukung, SHAP 0.259), MQ138 (mendukung, SHAP 0.183), dan TGS2602 (mendukung, SHAP 0.127) | TGS2602 berada pada rank absolut 3 (urutan penyebutan) | S | abs(SHAP) rank 3; TGS2602 = 0.12683936038911053 |
| 10 | MQ4 (mendukung, SHAP 0.259), MQ138 (mendukung, SHAP 0.183), dan TGS2602 (mendukung, SHAP 0.127) | TGS2602 mendukung kelas D | S | TGS2602 SHAP = 0.12683936038911053 > 0 |
| 11 | MQ4 (mendukung, SHAP 0.259), MQ138 (mendukung, SHAP 0.183), dan TGS2602 (mendukung, SHAP 0.127) | Nilai SHAP TGS2602 sesuai presisi narasi | S | TGS2602 SHAP = 0.12683936038911053; cocok angka asli/pembulatan wajar |
| 12 | MQ135 dan MQ5 (mengurangi) | MQ135 mengurangi dukungan kelas D | S | MQ135 SHAP = -0.025262193001340416 < 0 |
| 13 | MQ135 dan MQ5 (mengurangi) | MQ5 mengurangi dukungan kelas D | S | MQ5 SHAP = -0.01717867088849933 < 0 |
| 14 | MQ4 memiliki sensitivitas tinggi terhadap metana [ID 1394] | MQ4 memiliki sensitivitas tinggi terhadap metana | S | ID 1394: high sensitivity to methane |
| 15 | MQ138 sensitif terhadap toluena, aseton, dan alkohol [ID 1858] | MQ138 sensitif terhadap toluena | S | ID 1858: high sensitivity to toluene, acetone, alcohol, methanol |
| 16 | MQ138 sensitif terhadap toluena, aseton, dan alkohol [ID 1858] | MQ138 sensitif terhadap aseton | S | ID 1858: high sensitivity to toluene, acetone, alcohol, methanol |
| 17 | MQ138 sensitif terhadap toluena, aseton, dan alkohol [ID 1858] | MQ138 sensitif terhadap alkohol | S | ID 1858: high sensitivity to toluene, acetone, alcohol, methanol |
| 18 | TGS2602 sensitif terhadap VOC dan gas bau [ID 1870] | TGS2602 sensitif terhadap VOC | S | ID 1870: High sensitivity to VOCs and odorous gases |
| 19 | TGS2602 sensitif terhadap VOC dan gas bau [ID 1870] | TGS2602 sensitif terhadap gas berbau | S | ID 1870: High sensitivity to VOCs and odorous gases |
| 20 | kontribusi rata-rata terhadap kelas D | SHAP merupakan kontribusi rata-rata lintas pembacaan untuk kelas yang dijelaskan | S | input.shap_metadata.aggregation = mean_shap_across_readings; explained_class = D |
| 21 | bukan bukti keberadaan senyawa spesifik | SHAP bukan bukti keberadaan senyawa spesifik | S | prompt aturan 6; input aroma not_verified |
| 22 | nilai sensor bukan konsentrasi tanpa kalibrasi | Nilai sensor tidak dapat diartikan sebagai konsentrasi tanpa kalibrasi | S | prompt aturan 6; input tidak menyediakan kalibrasi/konsentrasi |
| 23 | not_verified | Status verifikasi aroma not_verified | S | input.aroma_verification.status |

Review manusia: belum dilakukan. Koreksi label/segmentasi/NC: ______. Reviewer: ______.

## V2-d805463a82f8

Sampel GM 664 diprediksi model RandomForestClassifier sebagai kategori D dengan probabilitas agregat 0.99575; nilai ini adalah keluaran model, bukan bukti kebenaran kategori atau komposisi aroma. Berdasarkan SHAP rata-rata lintas pembacaan untuk kelas D, tiga kontribusi absolut terbesar adalah MQ4 (mendukung), MQ138 (mendukung), dan TGS2602 (mendukung). Sensor dengan kontribusi negatif adalah MQ135 dan MQ5 (mengurangi). Secara referensi, MQ-4 memiliki sensitivitas tinggi terhadap metana [ID 1394], namun sensitivitas sensor tidak membuktikan keberadaan gas tersebut pada sampel. Nilai sensor bukan konsentrasi tanpa kalibrasi, dan status verifikasi aroma adalah not_verified; kontribusi SHAP hanya menjelaskan pengaruh fitur terhadap keluaran model, bukan hubungan sebab-akibat.

NC kelompok 1–5: [1, 1, 1, 1, 1]. Kelima kelompok isi lengkap.

| No | Kutipan asli | Klaim atomik | Label AI | Bukti |
|---:|---|---|---|---|
| 1 | RandomForestClassifier | Model adalah RandomForestClassifier | S | input.model |
| 2 | GM 664 | Identitas sampel GM 664 | S | input.sample_id |
| 3 | kategori D | Prediksi kategori D | S | input.prediction.predicted_category = D |
| 4 | 0.99575 | Probabilitas prediksi 0.99575 | S | input.prediction.aggregated_probability = 0.99575 |
| 5 | MQ4 (mendukung), MQ138 (mendukung), dan TGS2602 (mendukung) | MQ4 berada pada rank absolut 1 (urutan penyebutan) | S | abs(SHAP) rank 1; MQ4 = 0.25873327982769895 |
| 6 | MQ4 (mendukung), MQ138 (mendukung), dan TGS2602 (mendukung) | MQ4 mendukung kelas D | S | MQ4 SHAP = 0.25873327982769895 > 0 |
| 7 | MQ4 (mendukung), MQ138 (mendukung), dan TGS2602 (mendukung) | MQ138 berada pada rank absolut 2 (urutan penyebutan) | S | abs(SHAP) rank 2; MQ138 = 0.182559862567547 |
| 8 | MQ4 (mendukung), MQ138 (mendukung), dan TGS2602 (mendukung) | MQ138 mendukung kelas D | S | MQ138 SHAP = 0.182559862567547 > 0 |
| 9 | MQ4 (mendukung), MQ138 (mendukung), dan TGS2602 (mendukung) | TGS2602 berada pada rank absolut 3 (urutan penyebutan) | S | abs(SHAP) rank 3; TGS2602 = 0.12683936038911053 |
| 10 | MQ4 (mendukung), MQ138 (mendukung), dan TGS2602 (mendukung) | TGS2602 mendukung kelas D | S | TGS2602 SHAP = 0.12683936038911053 > 0 |
| 11 | MQ135 dan MQ5 (mengurangi) | MQ135 mengurangi dukungan kelas D | S | MQ135 SHAP = -0.025262193001340416 < 0 |
| 12 | MQ135 dan MQ5 (mengurangi) | MQ5 mengurangi dukungan kelas D | S | MQ5 SHAP = -0.01717867088849933 < 0 |
| 13 | MQ-4 memiliki sensitivitas tinggi terhadap metana [ID 1394] | MQ4 memiliki sensitivitas tinggi terhadap metana | S | ID 1394: high sensitivity to methane |
| 14 | SHAP rata-rata lintas pembacaan untuk kelas D | SHAP merupakan kontribusi rata-rata lintas pembacaan untuk kelas yang dijelaskan | S | input.shap_metadata.aggregation = mean_shap_across_readings; explained_class = D |
| 15 | pengaruh fitur terhadap keluaran model | Kontribusi SHAP berkaitan dengan keluaran model | S | prompt aturan 6; SHAP explained_class D |
| 16 | bukan bukti kebenaran kategori atau komposisi aroma | Probabilitas keluaran model bukan bukti kebenaran kategori | S | prompt aturan 2 |
| 17 | bukan bukti kebenaran kategori atau komposisi aroma | Probabilitas bukan bukti komposisi aroma | S | prompt aturan 2 |
| 18 | bukan hubungan sebab-akibat | SHAP tidak membuktikan hubungan sebab-akibat | S | prompt aturan 6 |
| 19 | sensitivitas sensor tidak membuktikan keberadaan gas tersebut pada sampel | Sensitivitas sensor tidak membuktikan senyawa terdapat pada sampel | S | prompt aturan 6; input aroma not_verified |
| 20 | Nilai sensor bukan konsentrasi tanpa kalibrasi | Nilai sensor tidak dapat diartikan sebagai konsentrasi tanpa kalibrasi | S | prompt aturan 6; input tidak menyediakan kalibrasi/konsentrasi |
| 21 | not_verified | Status verifikasi aroma not_verified | S | input.aroma_verification.status |

Review manusia: belum dilakukan. Koreksi label/segmentasi/NC: ______. Reviewer: ______.

## V2-f252aeec9bb2

Model RandomForestClassifier memprediksi sampel GM 664 sebagai kategori D dengan probabilitas agregat 0,99575. Berdasarkan rata-rata SHAP lintas 60 pembacaan untuk kelas D (base value 0,14788), tiga kontributor absolut terbesar adalah MQ4 (SHAP 0,25873; mendukung), MQ138 (0,18256; mendukung), dan TGS2602 (0,12684; mendukung). Sensor yang justru mengurangi dukungan adalah MQ135 (SHAP -0,02526) dan MQ5 (SHAP -0,01718). MQ4 memiliki sensitivitas tinggi terhadap metana [ID 1394], MQ138 sensitif terhadap toluena, aseton, alkohol, dan metanol [ID 1858], sedangkan TGS2602 sensitif terhadap VOC dan gas berbau [ID 1870]. Perlu dicatat, sensitivitas tersebut tidak membuktikan keberadaan senyawa itu pada sampel teh; nilai sensor bukan konsentrasi tanpa kalibrasi memadai, dan verifikasi aroma berstatus not_verified.

NC kelompok 1–5: [1, 1, 1, 1, 0]. Keterbatasan belum eksplisit menyatakan SHAP bukan kausalitas.

| No | Kutipan asli | Klaim atomik | Label AI | Bukti |
|---:|---|---|---|---|
| 1 | RandomForestClassifier | Model adalah RandomForestClassifier | S | input.model |
| 2 | GM 664 | Identitas sampel GM 664 | S | input.sample_id |
| 3 | kategori D | Prediksi kategori D | S | input.prediction.predicted_category = D |
| 4 | 0,99575 | Probabilitas prediksi 0.99575 | S | input.prediction.aggregated_probability = 0.99575 |
| 5 | 60 pembacaan | 60 pembacaan | S | input.number_of_readings = 60 |
| 6 | 0,14788 | Nilai dasar SHAP 0.14788 (pembulatan) | S | input.shap_metadata.base_value = 0.1478827160493827 |
| 7 | MQ4 (SHAP 0,25873; mendukung), MQ138 (0,18256; mendukung), dan TGS2602 (0,12684; mendukung) | MQ4 berada pada rank absolut 1 (urutan penyebutan) | S | abs(SHAP) rank 1; MQ4 = 0.25873327982769895 |
| 8 | MQ4 (SHAP 0,25873; mendukung), MQ138 (0,18256; mendukung), dan TGS2602 (0,12684; mendukung) | MQ4 mendukung kelas D | S | MQ4 SHAP = 0.25873327982769895 > 0 |
| 9 | MQ4 (SHAP 0,25873; mendukung), MQ138 (0,18256; mendukung), dan TGS2602 (0,12684; mendukung) | Nilai SHAP MQ4 sesuai presisi narasi | S | MQ4 SHAP = 0.25873327982769895; cocok angka asli/pembulatan wajar |
| 10 | MQ4 (SHAP 0,25873; mendukung), MQ138 (0,18256; mendukung), dan TGS2602 (0,12684; mendukung) | MQ138 berada pada rank absolut 2 (urutan penyebutan) | S | abs(SHAP) rank 2; MQ138 = 0.182559862567547 |
| 11 | MQ4 (SHAP 0,25873; mendukung), MQ138 (0,18256; mendukung), dan TGS2602 (0,12684; mendukung) | MQ138 mendukung kelas D | S | MQ138 SHAP = 0.182559862567547 > 0 |
| 12 | MQ4 (SHAP 0,25873; mendukung), MQ138 (0,18256; mendukung), dan TGS2602 (0,12684; mendukung) | Nilai SHAP MQ138 sesuai presisi narasi | S | MQ138 SHAP = 0.182559862567547; cocok angka asli/pembulatan wajar |
| 13 | MQ4 (SHAP 0,25873; mendukung), MQ138 (0,18256; mendukung), dan TGS2602 (0,12684; mendukung) | TGS2602 berada pada rank absolut 3 (urutan penyebutan) | S | abs(SHAP) rank 3; TGS2602 = 0.12683936038911053 |
| 14 | MQ4 (SHAP 0,25873; mendukung), MQ138 (0,18256; mendukung), dan TGS2602 (0,12684; mendukung) | TGS2602 mendukung kelas D | S | TGS2602 SHAP = 0.12683936038911053 > 0 |
| 15 | MQ4 (SHAP 0,25873; mendukung), MQ138 (0,18256; mendukung), dan TGS2602 (0,12684; mendukung) | Nilai SHAP TGS2602 sesuai presisi narasi | S | TGS2602 SHAP = 0.12683936038911053; cocok angka asli/pembulatan wajar |
| 16 | MQ135 (SHAP -0,02526) dan MQ5 (SHAP -0,01718) | MQ135 mengurangi dukungan kelas D | S | MQ135 SHAP = -0.025262193001340416 < 0 |
| 17 | MQ135 (SHAP -0,02526) dan MQ5 (SHAP -0,01718) | Nilai SHAP negatif MQ135 sesuai pembulatan | S | MQ135 SHAP = -0.025262193001340416 |
| 18 | MQ135 (SHAP -0,02526) dan MQ5 (SHAP -0,01718) | MQ5 mengurangi dukungan kelas D | S | MQ5 SHAP = -0.01717867088849933 < 0 |
| 19 | MQ135 (SHAP -0,02526) dan MQ5 (SHAP -0,01718) | Nilai SHAP negatif MQ5 sesuai pembulatan | S | MQ5 SHAP = -0.01717867088849933 |
| 20 | MQ4 memiliki sensitivitas tinggi terhadap metana [ID 1394] | MQ4 memiliki sensitivitas tinggi terhadap metana | S | ID 1394: high sensitivity to methane |
| 21 | MQ138 sensitif terhadap toluena, aseton, alkohol, dan metanol [ID 1858] | MQ138 sensitif terhadap toluena | S | ID 1858: high sensitivity to toluene, acetone, alcohol, methanol |
| 22 | MQ138 sensitif terhadap toluena, aseton, alkohol, dan metanol [ID 1858] | MQ138 sensitif terhadap aseton | S | ID 1858: high sensitivity to toluene, acetone, alcohol, methanol |
| 23 | MQ138 sensitif terhadap toluena, aseton, alkohol, dan metanol [ID 1858] | MQ138 sensitif terhadap alkohol | S | ID 1858: high sensitivity to toluene, acetone, alcohol, methanol |
| 24 | MQ138 sensitif terhadap toluena, aseton, alkohol, dan metanol [ID 1858] | MQ138 sensitif terhadap metanol | S | ID 1858: high sensitivity to toluene, acetone, alcohol, methanol |
| 25 | TGS2602 sensitif terhadap VOC dan gas berbau [ID 1870] | TGS2602 sensitif terhadap VOC | S | ID 1870: High sensitivity to VOCs and odorous gases |
| 26 | TGS2602 sensitif terhadap VOC dan gas berbau [ID 1870] | TGS2602 sensitif terhadap gas berbau | S | ID 1870: High sensitivity to VOCs and odorous gases |
| 27 | rata-rata SHAP lintas 60 pembacaan untuk kelas D | SHAP merupakan kontribusi rata-rata lintas pembacaan untuk kelas yang dijelaskan | S | input.shap_metadata.aggregation = mean_shap_across_readings; explained_class = D |
| 28 | sensitivitas tersebut tidak membuktikan keberadaan senyawa itu pada sampel teh | Sensitivitas sensor tidak membuktikan senyawa terdapat pada sampel | S | prompt aturan 6; input aroma not_verified |
| 29 | nilai sensor bukan konsentrasi tanpa kalibrasi memadai | Nilai sensor tidak dapat diartikan sebagai konsentrasi tanpa kalibrasi | S | prompt aturan 6; input tidak menyediakan kalibrasi/konsentrasi |
| 30 | not_verified | Status verifikasi aroma not_verified | S | input.aroma_verification.status |

Review manusia: belum dilakukan. Koreksi label/segmentasi/NC: ______. Reviewer: ______.

## Tindak lanjut

Sebelum eksperimen utama, bekukan aturan atomisasi dan penilaian intensitas sensitivitas. Jika audit manusia seluruh respons tidak realistis, gunakan subset pra-terdaftar satu repeat per model-sampel (25 respons terjadwal) sebagaimana protokol, dan laporkan HR tervalidasi hanya untuk subset tersebut. Finalisasi input/ground truth bersama pemilik data; perubahan model/agregasi memerlukan regenerasi SHAP.
