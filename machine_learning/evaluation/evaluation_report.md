# EnergyPulse Intelligence — Phase 3 NLP & ML Evaluation Report

> [!WARNING]
> **Critical Provenance & Generalization Warning**
> - The **8-class Issue Classifier (`issue-v1.0.0`)** was trained and evaluated **exclusively on clearly labeled SYNTHETIC data** (`synthetic_energy_feedback.csv`), because no public dataset with verified 8-class power-grid issue labels was available. Metrics measured on synthetic data **do not** reflect real-world production performance.
> - The **Sentiment Classifier (`sentiment-v1.0.0`)** combines real-world **CC BY 4.0** household energy app reviews (*Household Energy App Reviews*, OSF DOI `10.17605/OSF.IO/36YFP`, mapped via a noisy 1–5 star rating proxy) with clearly labeled synthetic grid feedback. Star ratings are a weak proxy and not human-verified sentiment annotations.
> - Sentiment analysis reflects what people write in feedback and **does not** confirm physical power outages or grid faults.

---

## 1. Dataset & Leakage Audit Summary

| Dataset | Raw Rows | Dropped (Spam / Short / Dupes) | Clean Rows | Split Strategy | Text Overlap | Group Overlap |
|---|---:|---:|---:|---|---:|---:|
| Real-world OSF (CC BY 4.0) | 7,999 | 22 spam, 1,135 short/empty, 2,248 dupes | 4,594 | Stratified 70 / 15 / 15 (`3,214 / 690 / 690`) | `0` | N/A |
| Synthetic Grid Feedback (`is_synthetic=True`) | 370 | 0 | 370 | Group-disjoint by `template_group` (`246 / 62 / 62`) | `0` | `0` |

Deduplication was performed **before** splitting (`deduplicate_records()`), and `verify_no_leakage()` confirmed zero normalized-text overlap and zero `template_group` overlap across train, validation, and test splits.

---

## 2. Sentiment Classification Results (`negative`, `neutral`, `positive`)

Models were trained on combined `train` (`3,461` rows: `3,215` real-world + `246` synthetic — exact counts in `sentiment_metrics.json`) and selected on **validation macro-F1** (`751` rows) rather than overall accuracy so minority classes (`neutral`) are not ignored.

### 2.1 Validation & Held-Out Test Comparison

| Model | Val Accuracy | Val Macro-F1 | Real-World Test Acc (`n=690`) | Real-World Test Macro-F1 | Synthetic Test Acc (`n=62`) | Combined Test Acc (`n=752`) | Combined Test Macro-F1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Multinomial NB (`alpha=0.5`) | 0.8375 | 0.5767 | **0.8913** | 0.5974 | 0.5161 | **0.8604** | 0.5949 |
| **Logistic Regression** (`balanced`) *(Selected)* | 0.8389 | **0.6681** | 0.8667 | 0.6149 | 0.5000 | 0.8364 | 0.6620 |
| Linear SVM (`balanced`, Platt prob.) | **0.8482** | 0.6449 | 0.8739 | **0.6207** | **0.5645** | 0.8484 | **0.6627** |

**Why Logistic Regression (`sentiment-v1.0.0`) was selected over Multinomial NB:**
Multinomial NB achieved the highest raw accuracy (`0.8913` on real-world test), but completely collapsed on the minority `neutral` class (`precision=0.0`, `recall=0.0`, `F1=0.0` on real-world test; `F1=0.0417` combined). Logistic Regression achieved the highest validation macro-F1 (`0.6681`) while maintaining balanced `negative` (`F1=0.8147` combined) and `positive` (`F1=0.9113` combined) performance and non-zero `neutral` recall (`0.2766` combined).

### 2.2 Selected Model (`logistic_regression`) Class-Wise Held-Out Test Performance

**Combined Held-Out Test (`n=752`):**
| Class | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| `negative` | 0.7782 | 0.8547 | 0.8147 | 234 |
| `neutral` | 0.2453 | 0.2766 | 0.2600 | 47 |
| `positive` | 0.9412 | 0.8832 | 0.9113 | 471 |

**Combined Test Confusion Matrix** (rows = true `[negative, neutral, positive]`, cols = predicted):
```text
[[200,  19,  15],
 [ 23,  13,  11],
 [ 34,  21, 416]]
```

**Real-World OSF Only Held-Out Test (`n=690`, weak star-rating proxy):**
- `negative` (`n=208`): P=`0.8017`, R=`0.8942`, F1=`0.8455`
- `neutral` (`n=30`): P=`0.0800`, R=`0.0667`, F1=`0.0727` *(3-star app reviews mix praise and complaints)*
- `positive` (`n=452`): P=`0.9469`, R=`0.9071`, F1=`0.9266`

---

## 3. Issue Classification Results (8 Classes, Independent Model)

Trained and evaluated **independently** on `synthetic_energy_feedback.csv` using group-disjoint splits (`246` train / `62` val / `62` test, zero `template_group` overlap).

### 3.1 Model Comparison (`n_val=62`, `n_test=62`)

| Model | Val Accuracy | Val Macro-F1 | Held-Out Test Accuracy | Held-Out Test Macro-F1 |
|---|---:|---:|---:|---:|
| Multinomial NB | 0.6613 | 0.6684 | 0.5323 | 0.4908 |
| Logistic Regression (`balanced`) | **0.7097** | 0.7164 | 0.5968 | 0.6015 |
| **Linear SVM** (`balanced`, Platt prob.) *(Selected)* | **0.7097** | **0.7179** | **0.6129** | **0.6156** |

### 3.2 Selected Issue Model (`linear_svm`, `issue-v1.0.0`) Held-Out Test Metrics (`n=62`)

| Issue Category | Precision | Recall | F1 | Support |
|---|---:|---:|---:|---:|
| `billing` | 0.7500 | 0.4286 | 0.5455 | 7 |
| `customer service` | 0.5556 | 0.7143 | 0.6250 | 7 |
| `electricity pricing` | 0.8000 | 0.5714 | 0.6667 | 7 |
| `other` | 0.4000 | 0.5714 | 0.4706 | 7 |
| `power interruption` | 0.5000 | 0.4545 | 0.4762 | 11 |
| `renewable energy` | 0.8889 | 1.0000 | 0.9412 | 8 |
| `supply quality` | 0.5714 | 0.5000 | 0.5333 | 8 |
| `voltage fluctuation` | 0.6250 | 0.7143 | 0.6667 | 7 |

---

## 4. Unseen Sentence & Negation Verification (`predictor.py`)

Observed outputs from `python machine_learning/models/predictor.py` using real `predict_proba` scores:

| Unseen Sentence | Sentiment (Confidence) | Issue Category (Confidence) |
|---|---|---|
| `"There have been frequent power cuts in our area for three days."` | `negative` (`0.634840`) | `power interruption` (`0.533612`) |
| `"The electricity service has been reliable this month."` | `positive` (`0.564076`) | `supply quality` (`0.530674`) |
| `"The scheduled maintenance is tomorrow."` | `neutral` (`0.945046`) | `power interruption` (`0.828853`) |
| `"The electricity service has NOT been reliable this month."` *(Negation stress test)* | `negative` (`0.434812`) | `billing` (`0.827497`) |
| `"My bill was double the usual amount and no one fixed it."` | `negative` (`0.629768`) | `billing` (`0.624071`) |
| `"Voltage spikes damaged our refrigerator last night."` | `negative` (`0.454853`) | `voltage fluctuation` (`0.892559`) |
| `"Solar net metering credits showed up accurately on my bill."` | `positive` (`0.441645`) | `renewable energy` (`0.956283`) |

---

## 5. Limitations, Biases & Future Improvements

1. **Weak Proxy Labels in Real-World Data**: 3-star OSF reviews (`n=197` total) often mix positive and negative feedback, causing low `neutral` F1 (`0.0727`) on real-world app reviews.
2. **Geographic & Domain Bias**: Real-world OSF reviews come from Nordic smart-energy app users (`Tibber`, `True Energy`, `Fjordkraft`, `Elvia`, `Lyse`), whereas distribution-grid complaints about voltage or outages depend heavily on the synthetic corpus.
3. **Exploratory Real-World Issue Check**: Running `issue-v1.0.0` on unlabeled OSF app reviews shows sensible topic matches on pricing/billing reviews (`"power costs per kWh"` → `electricity pricing`) but false triggers on words like `"power ups"` (`→ power interruption`) and negation-scoped words (`"not reliable ... month"` → `billing`), confirming why human-labeled domain data is essential before production deployment.
4. **Small Sample Size for 8-Class Issue Classifier**: With `246` group-disjoint training rows across 8 classes (~30/class), rare vocabulary outside training phrasings limits recall on overlapping categories like `power interruption` vs `supply quality` vs `other`.
5. **Next Steps**: Collect consent-based, analyst-annotated utility feedback via the EnergyPulse portal, expand domain training data, and benchmark a fine-tuned transformer (e.g., DistilBERT) only after collecting real labeled ground truth.
