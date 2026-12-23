FLINT 1.1 — POST-MAIN SUPPLEMENT
Extract into D:\Telyu\Paper\Eksperimen_V2 (keep Scripts and Evaluation folders).
Requires all previous V2.1 files, including completed Results/main_aggregated
(75 first-attempt records: 59 success, 15 provider_error, 1 tool_event_violation).
Original main is read-only. No API keys are included.
Read Evaluation/Flint_Supplement_Protocol_V2.md before accepting the extension.
From D:\Telyu\Paper, activate the existing .venv and run:
  python Eksperimen_V2\Scripts\benchmark_v2_aggregated_flint.py --self-test
  python Eksperimen_V2\Scripts\benchmark_v2_aggregated_flint.py
Both are offline. After confirming external data permissions and the protocol amendment:
  python Eksperimen_V2\Scripts\benchmark_v2_aggregated_flint.py --run --ack-data-and-audit --ack-posthoc-supplement --timeout 300
On pause, inspect error; resume with identical command after recovery.
Never delete, retry or overwrite a completed attempt.
Output: Results/main_aggregated_flint_supplement
Offline evaluation after supplement:
  python Eksperimen_V2\Scripts\benchmark_v2_aggregated_flint.py --evaluate
Output: Evaluation/main_aggregated_flint_supplement
All six configurations retained (90 scheduled); separate posthoc comparison of
4 original + Flint (75 scheduled). No final narrative HR or winner.
Do not share private audit keys with reviewers.
