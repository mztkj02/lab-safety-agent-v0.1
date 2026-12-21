# Holdout r785 provenance / license audit (r788)

**Scope:** all **71/71** items; offline, read-only evidence; no web requests. Every row was matched to an upstream manifest by `sample_id` or SHA-256. This is a release-risk audit, not legal advice.

## Decision

- **Whole-set external acceptance / public redistribution: NO.** The manifest remains `candidate_holdout_labels_complete_NOT_acceptance_ready`; license clearance also does not resolve annotation/blind-test limitations.
- **Internal research:** may continue under existing internal-only controls; this is not a new legal authorization.
- **56 confirmed-open-license records** may enter external release-packaging review after attribution, ShareAlike/Apache and PD-basis checks. **15 remain pending/excluded**: 10 EPA + 3 CDC/ATSDR federal-PD presumptions, plus 2 `No restrictions` labels.

## Classification counts

| Classification | Count | External position |
|---|---:|---|
| confirmed-open-license (CC/Apache/Commons PD) | 56 | Conditional release review; not automatic publication |
| epa-federal-PD-presumed-no-explicit-reuse | 10 | Internal only pending confirmation |
| cdc-federal-PD-presumed-no-explicit-reuse | 3 | Internal only pending confirmation |
| source-page-no-restriction | 2 | Reverify terms/basis before external use |
| unknown/missing->not-external | 0 | None missing after lineage match |

## Per-source and batch counts

| Source | Total | Confirmed open | Federal-PD presumed | No-restriction label |
|---|---:|---:|---:|---:|
| Wikimedia Commons | 55 | 53 | 0 | 2 |
| US EPA OSC / OSC Response | 10 | 0 | 10 | 0 |
| CDC/ATSDR | 3 | 0 | 3 | 0 |
| Hugging Face / LabShield | 3 | 3 | 0 | 0 |

| Source batch | Count | Note |
|---|---:|---|
| r766 legacy Commons pool (old holdout 47) | 47 | 45 confirmed open; commons_099/100 only `No restrictions` |
| r775 heat / Commons | 8 | 7 CC + 1 PD; per-item API metadata |
| r776 missing_kimi | 6 | 3 EPA + 3 CDC/ATSDR; r777 found no explicit item-level reuse statement |
| r783 new_lab | 10 | 7 EPA provisional + 3 LabShield Apache-2.0 |

## License counts

| Recorded license | Count |
|---|---:|
| Apache-2.0 (dataset README and repository metadata) | 3 |
| CC BY 2.0 | 6 |
| CC BY 4.0 | 9 |
| CC BY-SA 2.0 | 1 |
| CC BY-SA 3.0 | 5 |
| CC BY-SA 3.0 de | 1 |
| CC BY-SA 4.0 | 16 |
| CC0 | 3 |
| No restrictions | 2 |
| Public domain | 12 |
| Public domain (CDC/ATSDR) | 3 |
| Public domain (provisional US EPA source; verify per item) | 3 |
| US EPA public domain unless otherwise specified (17 USC 105), provisional; no page-specific restriction observed | 4 |
| US EPA public domain unless otherwise specified (17 USC 105); no separate restriction shown on the photo page | 3 |

## Group cross-check

| Group | Count | Classification |
|---|---:|---|
| heat_r775 | 8 | confirmed-open-license: 8 |
| lab_general | 30 | confirmed-open-license: 28; source-page-no-restriction: 2 |
| missing_kimi_r776 | 6 | cdc-federal-PD-presumed-no-explicit-reuse: 3; epa-federal-PD-presumed-no-explicit-reuse: 3 |
| r783_new_lab | 10 | confirmed-open-license: 3; epa-federal-PD-presumed-no-explicit-reuse: 7 |
| risk_topic | 17 | confirmed-open-license: 17 |

## External-release risks and actions

1. **13 federal-source items (high):** EPA `extkimi_001/009/010`, `epa_chemicals_above_utensils`, `epa_mercury_jars_above_sink`, `epaextra_002/004/007/011`, `epa_big_piney_mercury_spill`; CDC `extkimi_003/004/005`. Federal-PD presumption is not an item-level grant. Keep originals out of public packages; obtain written EPA/CDC-ATSDR confirmation, including third-party/contractor authorship and video-frame reuse.
2. **2 `No restrictions` items (medium-high):** `commons_099`, `commons_100`. Recheck source pages/PD basis and ask the Commons uploaders if unclear; internal-only meanwhile.
3. **41 CC/Apache items (release blocker if notices omitted):** 38 CC BY/BY-SA require attribution/license links/change marking; 23 are ShareAlike. Three LabShield items require Apache-2.0 license/notice handling and an upstream NOTICE check. CC0 and PD are separate.
4. **12 generic Commons `Public domain` items:** capture per-page PD rationale before release; do not assume a bare label covers every jurisdiction.
5. **All 71:** separately review privacy/publicity, implied endorsement and incident/training context. Do not imply agency or dataset-maintainer endorsement.

## Recommendations / contacts

- Do **not** externally accept or publish the full set now. Build any external candidate only from the 56 confirmed-open-license rows after the stated checks; exclude the 15 pending rows.
- **EPA (10):** contact EPA OSC Response/site support or EPA public-affairs/legal with each file page, site/counter, intended redistribution and attribution.
- **CDC/ATSDR (3):** contact CDC/ATSDR web support/communications with the archived video URL and frame times 15:10/15:30/16:10.
- **Commons:** contact uploaders of `commons_099/100` first; for generic-PD rows, contact uploaders only when the page rationale is unclear.
- **LabShield:** repository README/metadata supports Apache-2.0; contact maintainers only if NOTICE or third-party asset rights remain unclear.
- **Project release owner/data steward + institutional legal/compliance:** approve the final attribution manifest and non-copyright review.

## Evidence and output notes

- Main evidence: r785 manifest; r766 manifest + Commons metadata; r775 heat manifest; r776 manifest + r777 provenance audit; r783 dataset/EPA manifests and scout reports; r784 LabShield report/summary.
- The JSON contains the full **71-row table** with `sample_id`, `group`, `source`, `license`, `license_url`, `source_url`, classification, release position, attribution, hash and provenance basis.
- For old Commons CC rows, `license_url` is a canonical URL normalized from the recorded label, explicitly marked as such; bare PD/`No restrictions` rows retain `null` rather than inventing evidence.
- No files other than this report and its JSON companion were written; no commit was made.
