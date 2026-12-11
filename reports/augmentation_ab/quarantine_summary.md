# Augmentation accept quarantine

- Original accept: **356**
- Quarantined accept: **25** across **11** source/class groups
- Accept after quarantine: **331**
- Rule: an accepted candidate is quarantined when the same source image SHA256 and class also has a rejected `label_mismatch` variant.
- Source review.csv and manifest.json were not modified.

See `quarantine.csv` for candidate-level exclusions and `source_class_conflicts.csv` for group evidence.
