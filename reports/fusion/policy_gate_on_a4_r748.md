# Policy gate × A4 real candidates (normal30 28 slots + dev tag counts) — shadow only

- **Status**: post-hoc dev shadow adapter; zero API; not real-image validated; not default; not acceptance/FPR/recall evidence.
- Policy: `config/risk_policy_r746.json` hash `b3a9d448a605129d2bce01e4d7e576893cb5f059e8c70a0daf3e22220009ea3e`; gate: `src/risk_policy_gate.py`; input: `a4_normal_candidate_policy_r743.json` candidate_roster (48 slots across tags).
- Mapping is **heuristic text-cue mapping** from archived bound_evidence/labels/categories; missing/ambiguous fields left unset → gate human_review. Not a trained classifier.

## 1. Gate results by tag (slots)

| tag | baseline slots | risk_candidate | human_review | suppressed | frames |
|---|---:|---:|---:|---:|---:|
| normal30 | 28 | 4 | 8 | 16 | 22 |
| pos_a4 | 7 | 0 | 6 | 1 | 4 |
| norm_a4 | 6 | 0 | 3 | 3 | 4 |
| pos_sh | 3 | 0 | 3 | 0 | 3 |
| norm_sh | 4 | 1 | 1 | 2 | 4 |

### normal30 by risk type

| risk_type | slots | risk_candidate | human_review | suppressed |
|---|---:|---:|---:|---:|
| ppe_missing | 4 | 1 | 0 | 3 |
| reagent_management | 22 | 3 | 8 | 11 |
| spill_or_obstruction | 2 | 0 | 0 | 2 |

## 2. normal30 vs Kimi AI visual review (r747; 22 candidate frames)

- Compared frames: **22**; exact agreement **20/22 = 0.9091** (binary mapping Kimi any_true_risk→risk_candidate, normal_or_false_alarm→suppressed, human_review_unclear→human_review).
- Confusion:

| Kimi reference | Gate | frames |
|---|---|---:|
| human_review | human_review | 6 |
| risk_candidate | risk_candidate | 4 |
| suppressed | human_review | 2 |
| suppressed | suppressed | 10 |

### Mismatch frames

| sample | Kimi verdict | Gate verdict | Gate slot decisions |
|---|---|---|---|
| commons_067 | normal_or_false_alarm | human_review | reagent_management:human_review |
| commons_071 | normal_or_false_alarm | human_review | reagent_management:human_review |

## 3. Interpretation / next preregistered test

- Gate suppresses/marks human_review where archived evidence supports ordinary glassware/teaching display, sealed/false cues, or where PPE hands-on is absent; it keeps genuinely close-label defects as risk_candidate and roots distant/unclear labels to human_review.
- **Notable limitation**: text-cue mapping cannot recover fields the A4 raw output never recorded; mismatches compared to Kimi visual review mark the value of richer object-level evidence (label legibility/visibility, hands-on context, liquid+exit blocking) rather than a confidence threshold.
- Next: (1) use a structured evidence extractor (or Kimi/visual reviewer) to populate gate fields; (2) preregister a fresh independent normal≥60–100 + positive≥20–30 test; (3) never deploy this heuristic adapter as-is; it is a shadow diagnostic only.

## 4. Boundaries

- Text-cue heuristic mapping is not a validated evidence extractor; label visibility/ordinary glassware/PPE hands-on are inferred from archived bound_evidence.
- Fields absent or ambiguous are left unset so the gate can only return human_review; this deliberately biases toward human review rather than risk_candidate.
- Kimi normal30 reference is an AI visual review (not human gold) over the same normal30 dev set; agreement is diagnostic only.
- Only normal30 has a Kimi reference comparison; pos_a4/pos_sh/norm_a4/norm_sh counts are unlabelled-for-comparison dev probes.
- No default pipeline change; no independent test/FPR/recall claim; policy 5A ambiguity remains (single liquid-only/obstruction-only -> human_review).
