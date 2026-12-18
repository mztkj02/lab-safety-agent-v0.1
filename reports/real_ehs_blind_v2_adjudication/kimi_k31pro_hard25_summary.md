# Kimi Code k3.1-pro 25 hard disputes review (adjudication aid only)

- Input: `kimi_hard_disagreements.csv` 25 samples where first, second and `kimi-for-coding` third pass were three-way different.
- Model: Kimi Code `k3.1-pro` via direct API, image-only prompt.
- Result: yes 15 / partial 7 / no 3.
- Agreement with prior `kimi-for-coding` third pass: 9/25 (36%); with first: 13/25; with second: 3/25.
- Prior `kimi-for-coding` on these 25: partial 19 / no 4 / yes 2.
- Conclusion: strong model-to-model variance on the hardest cases. These labels are third-party model aids, **not human gold**; do not freeze/replace provisional labels. Need human adjudication.
