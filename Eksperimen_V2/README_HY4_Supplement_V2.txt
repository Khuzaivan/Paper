HY4 FLASH FREE — POST-MAIN SUPPLEMENT
Extract into D:\Telyu\Paper\Eksperimen_V2.
No original file is replaced; requires completed original main and Results/hy4_screening/PEONY.json (schema-valid screening).
Read Evaluation/HY4_Supplement_Protocol_V2.md.
From D:\Telyu\Paper, with existing .venv active:
  python Eksperimen_V2\Scripts\benchmark_v2_aggregated_hy4.py --self-test
  python Eksperimen_V2\Scripts\benchmark_v2_aggregated_hy4.py
After accepting posthoc design and external data permission (tool event audit is NOT sandbox):
  python Eksperimen_V2\Scripts\benchmark_v2_aggregated_hy4.py --run --ack-data-and-audit --ack-posthoc-supplement --timeout 300
Resume identical command after a pause, only for unattempted jobs. Never delete failed/attempted jobs.
Results/main_aggregated_hy4_supplement
Offline evaluation:
  python Eksperimen_V2\Scripts\benchmark_v2_aggregated_hy4.py --evaluate
Evaluation/main_aggregated_hy4_supplement.
The 75 original attempts, 15 HY4 slots and archived abandoned Flint remain separate.
No definitive winner without validated data and narrative audit.
