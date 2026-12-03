# EnergyPulse Intelligence — Dataset Strategy & Provenance

## 1. Dataset Sourcing Options & Licensing

| Option | Description | Suitability & Governance |
|---|---|---|
| **1. Licensed Public Datasets** | Openly licensed real-world energy/utility customer feedback (e.g., *Household Energy App Reviews*, Paneru, Toșa & Tarigan, *Data in Brief*, OSF DOI `10.17605/OSF.IO/36YFP`, **CC BY 4.0**, 7,999 anonymized reviews for Tibber, True Energy, Fjordkraft, Elvia, Lyse). | High real-world linguistic diversity. Requires attribution (CC BY 4.0), spam filtering (referral codes), and **must not** be assumed to carry verified gold sentiment or 8-class power-grid issue labels. |
| **2. Consent-Based Customer Survey / Portal Data** | Direct opt-in feedback submitted through the EnergyPulse web portal or utility customer surveys with explicit consent and retention policy. | Best long-term ground truth once manually annotated by utility analysts. Not available in cold-start MVP development. |
| **3. Clearly Labeled Synthetic Data** | Programmatically authored utility/grid feedback covering all 8 domain issue categories (`power interruption`, `billing`, `voltage fluctuation`, `supply quality`, `customer service`, `renewable energy`, `electricity pricing`, `other`) and 3 sentiment classes (`positive`, `negative`, `neutral`), explicitly tagged `is_synthetic=True` and `dataset_origin=synthetic_energypulse`. | Essential for cold-start development, balanced class coverage, negation edge cases, and 8-class issue taxonomy bootstrapping. **Cannot** be treated as real customer feedback or used to claim production accuracy. |

## 2. Labeling Caveats (Do Not Assume Any Dataset Is Labeled)

- **`household_energy_app_reviews.xlsx` (CC BY 4.0, real-world)**:
  - Provides **1–5 star ratings**, not human-verified sentiment labels. Mapping `rating <= 2 -> negative`, `rating == 3 -> neutral`, `rating >= 4 -> positive` is a **noisy weak-supervision proxy** (e.g., some 4-star reviews contain complaints; some 5-star reviews are referral-code ads).
  - Contains **no ground-truth labels** for the 8 EnergyPulse power-grid `issue_category` classes, and primarily covers Nordic smart-energy apps rather than distribution-grid outage/voltage reports.
  - Therefore, we use cleaned OSF reviews for **sentiment modeling and real-world held-out evaluation**, while explicitly separating real-world test metrics from synthetic metrics.
- **`synthetic_energy_feedback.csv` (clearly labeled synthetic)**:
  - Each row is tagged `is_synthetic=True` and `dataset_origin=synthetic_energypulse`.
  - Each phrasing has a `template_group` ID so train/validation/test splits can be performed **by group** (`StratifiedGroupKFold` / group-disjoint split), preventing template leakage between training and evaluation.

## 3. Honest Limitations

1. **Domain & Geographic Shift**: Real-world OSF reviews reflect Nordic electricity-app users (Tibber, Fjordkraft, etc.), whereas distribution-grid complaints in other regions use different terminology and complaint channels.
2. **Class Imbalance**: Real-world ratings are heavily skewed positive (`rating=5`: 5,449 vs `rating=3`: 259 out of 7,999). Without class weighting and balanced neutral coverage, models under-predict `neutral`.
3. **Synthetic Coverage Ceiling**: Synthetic issue-classification metrics reflect generalization across authored phrasing groups, **not** real-world accuracy on noisy user submissions.
