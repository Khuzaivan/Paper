# Results and Discussion — LLM comparison on aggregated e-nose data

**Working draft, 21 December 2026. Exploratory, post hoc, provisional input and AI-assisted narrative assessment. Not a final validated result.**

This English draft and its tables are based on the uploaded `exploratory_comparison_five.csv`, the frozen `Narrative_Audit_HY4_Draft.zip`, and `audit_key_private.csv`. The CSV values were preserved at full precision; presentation tables round to two decimals. The audit labels were not changed after unblinding. No raw response files were independently re-scored. The metrics and ranking rules follow the local `Evaluation_Metrics_Aggregated.md` and `Main_Protocol_Aggregated_V2_Draft.md`, as amended by `HY4_Supplement_Protocol_V2.md`. No new literature claim is made in this results section.

## IV. Results and Discussion (draft)

### A. Experimental coverage

The evaluation compared five free model configurations on the task of generating structured and natural-language explanations of a Random Forest (RF) prediction and its SHAP contributions. Each configuration was evaluated using five representative samples (PEONY, GM 657, GM 664, GM+TR 650, and GM 672), one per represented category (A, C, D, E, and F), with three repeated generations per sample. The input was a provisional mean-before-RF snapshot formed by averaging 60 sensor readings per measurement session. All configurations received the same input representation and fixed curated sensor-reference context. This experiment evaluated agreement with supplied RF predictions and SHAP values, rather than classification accuracy, chemical composition, or performance with versus without SHAP or retrieval context.

The initial 75-job main run yielded 59 valid outputs, 15 provider errors for the Nemotron configuration, and one prohibited tool event for MiMo. After an unsuccessful attempt to complete a Flint supplement (two valid outputs, two truncated outputs, one interrupted job, and ten unattempted jobs, as reported in the run log), HY4 Flash was evaluated as a separate 15-job supplement and completed all 15 jobs successfully. Thus, the post hoc five-configuration comparison below contains 74 valid outputs out of 75 scheduled first-attempt jobs (98.67%), with the MiMo violation retained as a failure. The initial Nemotron failures and discontinued Flint runs were not overwritten or counted in the five-configuration quality denominators. The original main plus the HY4 supplement totals 90 scheduled and attempted jobs with 74 accepted outputs; Flint is documented separately. All five compared configurations were served through OpenCode. Results describe the model-provider configurations actually tested, not independently controlled model architectures.

### B. Structured explanation faithfulness

**Table I. Structured factual and numerical agreement (%, except valid count).**

| Model | Valid/15 | JSON validity | FA | RA | SA | VA | SVA |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| HY4 Flash | 15/15 | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 |
| Big Pickle | 15/15 | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 |
| Iceman | 15/15 | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 |
| MiMo V2.6 Flash | 14/15 | 93.33 | 93.33 | 93.33 | 93.33 | 93.33 | 93.33 |
| DeepSeek V4.1 Flash | 15/15 | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 |

FA evaluates the agreement of four supplied facts (sample identifier, predicted category, probability, and aroma-verification status). RA, SA, VA, and SVA respectively evaluate rank, direction, sensor mean, and SHAP value agreement. The numerical tolerances were fixed at 10⁻⁹ for sensor means and 10⁻¹⁰ for SHAP values and the probability. Fixed-denominator metrics count failed outputs as zero; each configuration has 15 scheduled jobs.

Four configurations achieved 100% end-to-end agreement on all five core metrics (FA, RA, SA, VA, and SVA). MiMo achieved 93.33% on each, attributable to one rejected job rather than an incorrect field among its 14 accepted outputs: conditional agreement was 100% for all five metrics for that configuration. These findings indicate faithful reproduction of supplied values, not independent recovery of sensor importance or the true class of a tea sample.

**Table II. Structured coverage, completeness, and consistency (%).**

| Model | Top-3 | Negative set | Negative recall | Coverage | Q | CS |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| HY4 Flash | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 |
| Big Pickle | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 |
| Iceman | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 |
| MiMo V2.6 Flash | 93.33 | 93.33 | 100.00 | 93.33 | 93.33 | 86.67 |
| DeepSeek V4.1 Flash | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 | 100.00 |

Top-3 measures positional agreement; negative set is exact list accuracy, while negative recall measures recovered negative directions relative to the negative sensor slots. Q is the equally weighted mean of FA, RA, SA, VA, SVA and the mean of top-3 and negative-set accuracy. CS measures agreement across the three planned repeat pairs per sample on category, sensor rank, direction, and SHAP value; pairs involving a failed output do not earn end-to-end credit. MiMo's conditional CS was 100%; its end-to-end CS was 86.67% because two of 15 planned sample-repeat pairs involved a rejected output. Negative recall remained 100% across the configurations: the failed MiMo job was GM 664, which had no negative sensor in this frozen snapshot (negative slots occurred for PEONY and GM 672).

### C. Structured hallucination and narrative audit

**Table III. Claim-level hallucination and narrative completeness.**

| Model | S | C | U | Structured HR (%) | Valid audit/5 | Sᵃ | Cᵃ | Uᵃ | Draft narrative HR (%) | Draft NC (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| HY4 Flash | 737 | 0 | 0 | 0.00 | 5/5 | 139 | 0 | 0 | 0.00 | 100.00 |
| Big Pickle | 730 | 0 | 0 | 0.00 | 5/5 | 130 | 0 | 2 | 1.52 | 96.00 |
| Iceman | 721 | 0 | 0 | 0.00 | 5/5 | 110 | 0 | 1 | 0.90 | 100.00 |
| MiMo V2.6 Flash | 685 | 3 | 0 | 0.44 | 4/5 | 98 | 0 | 0 | 0.00 | 72.00 |
| DeepSeek V4.1 Flash | 729 | 6 | 0 | 0.82 | 5/5 | 134 | 0 | 0 | 0.00 | 92.00 |

S = supported; C = contradicted under the evaluation contract; U = unsupported. Superscript a identifies counts from the provisional narrative subset, not counts from the structured JSON evaluation. HR = 100 × (C + U) / (S + C + U). Duplicates and non-claims (X) are excluded. A failed response contributes no factual claim to HR (not a zero-HR response). NC averages the completion of five required narrative components over the five scheduled subset slots per configuration; a failed slot scores zero.

HY4 Flash, Big Pickle, and Iceman had zero structured HR in the observed accepted outputs. MiMo recorded three C claims out of 688 structured claims (0.44%), while DeepSeek recorded six out of 735 (0.82%). The five structured agreement metrics, top-3, negative set and slot coverage were perfect on each configuration's accepted outputs. Under the evaluator, the remaining C labels therefore arise from the source-ID contract: a listed available source identifier is not matched to a citation in the required [ID n] format in the explanation. This is a citation-consistency/format discrepancy, not evidence of incorrect SHAP values or necessarily false chemical statements. The aggregate table and evaluator logic establish this distinction; individual raw responses would be needed to describe each mismatch precisely. Across configurations, structured HR was 9/(3602+9) = 0.2492% (3,611 factual claims).

A separately selected, balanced subset scheduled one repeat per model–sample combination (25 slots). Twenty-four narratives were available and 614 factual claims were identified by an AI-assisted audit, including 611 supported claims, three unsupported claims, and no contradicted claims; four non-claim/duplicate units were excluded. The aggregate provisional narrative HR was 0.49% and the end-to-end NC was 92.00% (95.83% on the 24 available narratives). The audit was partially blinded, but no human reviewer has validated the claim boundaries, labels or completeness judgments.

HY4 Flash had no unsupported or contradicted claims in its 139 assessed factual claims, with all five scheduled narratives available and NC of 100%. DeepSeek had no unsupported or contradicted narrative claims among 134 assessed claims, but NC was 92% because two narratives omitted a required interpretive limitation. MiMo had no such claims among its 98 observable factual claims, but one scheduled narrative was unavailable and two incomplete, reducing end-to-end NC to 72% (90% among available narratives). Big Pickle had two unsupported claims out of 132 (1.52%): sensitivity statements attached to TGS2620 were not supported by the cited chunk ID 1870, which instead discusses TGS2602. This identifies a contextual grounding error, not proof that those chemical properties are intrinsically false. Iceman had one provisionally unsupported claim out of 111 (0.90%); the statement about verification having not been performed is ambiguous given that the input only establishes not_verified status. Independent adjudication could change that label. The observed zero HR for some configurations does not establish general absence of hallucination.

### D. Generation latency and provisional model selection

**Table IV. Accepted-output latency and automatic ranking.**

| Automatic rank | Model | Success (%) | Median (s) | Mean (s) | P95 (s) | Successful n |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | HY4 Flash | 100.00 | 20.33 | 21.44 | 27.39 | 15 |
| 2 | Big Pickle | 100.00 | 54.43 | 56.16 | 68.16 | 15 |
| 3 | Iceman | 100.00 | 55.87 | 53.69 | 58.53 | 15 |
| 4 | MiMo V2.6 Flash | 93.33 | 38.01 | 42.73 | 68.14 | 14 |
| 5 | DeepSeek V4.1 Flash | 100.00 | 12.01 | 12.50 | 17.27 | 15 |

Latency denotes end-to-end generation time in seconds for successful responses only, including service and client overhead, not pure model inference. Mean and median and linearly interpolated P95 are from the original evaluator. Network, service load, and potentially changing model aliases can influence these measurements. Failure duration is excluded (MiMo's failed attempt took approximately 20.37 s).

DeepSeek was the fastest configuration (median 12.01 s), followed by HY4 Flash (20.33 s). Big Pickle and Iceman had median times of 54.43 s and 55.87 s, respectively. All five met the automatic eligibility threshold (at least 12/15 valid responses, at least one valid response per sample, and at least 80% structured coverage). The automatic ranking used ascending structured HR, descending Q, success rate and CS, then ascending median latency, with no rounding in the sort. HY4 Flash was ranked first, followed by Big Pickle, Iceman, MiMo, and DeepSeek. These ranks were retained exactly as output by the original evaluation script: the AI-assisted narrative results were not used to reorder the models.

HY4 Flash therefore represents the leading provisional candidate for the tested task. It combined 15/15 accepted outputs, complete structured coverage, perfect observed structured agreement and consistency, zero observed structured HR, complete provisional sampled narratives, and lower median latency than the other two configurations with zero structured HR. DeepSeek is a plausible alternative for latency-prioritized use, subject to addressing citation-format compliance and completeness. The comparison does not establish a universally superior or hallucination-free model; the final selection requires independent narrative review and confirmation of the aggregation and RF reference snapshot.

### E. Limitations and validation requirements

The unit of data in the current benchmark is a provisional aggregate of 60 readings; session groupings and the reference classifier remain to be confirmed. Only five samples and repeated generations were assessed, so the results are descriptive rather than statistically representative of new tea codes or model generalizability. All 27 original tea codes overlap between the provisional classifier's train and test sets; therefore, the classifier snapshot cannot establish generalization to unseen codes. The model replacement was post hoc, and the five-configuration cohort is neither the initially planned model set nor a preregistered design. All primary structured measures are agreements with supplied evidence. The narrative HR/NC scores are not independently validated: review must confirm the segment boundaries, labels, citations, and the five completeness components. The failed MiMo audit slot is retained and must not be replaced by a favorable response. If inputs, grouping, or the reference classifier change materially, freeze a new version and rerun the comparable benchmark rather than merging incompatible results. No inferential test or confidence claim is made from five samples.

The paper should present these results as exploratory until reviewer confirmation. The literature attribution of the adapted metrics and the paper Erben requested by the supervisor should be confirmed before final manuscript submission.

---

## Supplementary diagnostic table (not a new rank)

| Model | HR micro (%) | HR macro (%) | Defined samples | NC scheduled (%) | NC valid-only (%) | NC strict citation (%) | X excluded |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| HY4 Flash | 0.00 | 0.00 | 5 | 100.00 | 100.00 | 100.00 | 1 |
| Big Pickle | 1.52 | 1.60 | 5 | 96.00 | 96.00 | 96.00 | 1 |
| Iceman | 0.90 | 1.00 | 5 | 100.00 | 100.00 | 100.00 | 0 |
| MiMo V2.6 Flash | 0.00 | 0.00 | 4 | 72.00 | 90.00 | 72.00 | 0 |
| DeepSeek V4.1 Flash | 0.00 | 0.00 | 5 | 92.00 | 92.00 | 84.00 | 2 |

NC strict-citation requires the explicit [ID n] form; the primary draft NC accepts semantically matching numeric bracket citations. Two DeepSeek narratives used bare numeric brackets: under this diagnostic, DeepSeek NC falls from 92% to 84%, and pooled end-to-end NC falls from 92% to 90.4%. The primary labels and ranking have not been changed. Macro HR is the mean of defined sample-level HRs; it is not a substitute for the prespecified micro HR. A failed slot lacks an HR denominator.

## Next checks before final reporting (internal)

1. Ask Noval/the data owner to confirm how a measurement session is identified and whether a 60-reading arithmetic mean per sensor is the intended aggregation. Confirm the input and classifier snapshot with the supervisor. RF is currently a provisional explanation source; comparing RF against other classifiers is a distinct experiment.
2. An independent reviewer should audit the original blind claim sheet using the input evidence, including the Big Pickle sensor citation, ambiguous Iceman wording, and all other claim boundaries, labels and completeness components. Use the seeded second-reviewer slots for overlapping review where valid; do not share this unblinded report or the private key beforehand. Report disagreements and resolution; do not call AI labels human-validated.
3. Preserve all failed or discontinued runs and the exact first-attempt results. If the supervisor requires a new confirmatory comparison, freeze models and protocol before it begins.
4. Keep the merged CSV, source audit ZIP, private key, original summary CSV and manifests. Do not overwrite the primary structured CSV or populate its blank validated narrative fields with draft results. The merged output appends clearly marked draft columns.

## Data provenance

The machine-readable companion retains all original structured columns, appends 14 draft narrative fields, and maintains full precision. `merge_provenance.json` records input and output hashes and integrity checks. Reproduction requires the three source files and may be performed without any API requests, using `merge_results_offline.py`. This is an unblinded reporting package, not material for a blinded reviewer.
