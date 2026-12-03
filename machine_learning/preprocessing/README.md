# Preprocessing Decisions & Split Documentation

## 1. Missing and Malformed Text Handling
- `None`, `NaN`, non-string values, empty strings, and strings lacking any alphanumeric tokens (`[a-zA-Z0-9]`) are filtered out prior to deduplication and splitting via `is_valid_text()`.
- URLs (`http://`, `https://`, `www.`) and email addresses are stripped before tokenization so domain artifacts do not act as spurious features.

## 2. Contraction Expansion & Negation Preservation
- Smart apostrophes (`’`, `‘`) are normalized to ASCII `'`.
- Negation contractions (`can't`, `won't`, `don't`, `isn't`, `haven't`, etc.) are expanded **before** punctuation removal (`don't -> do not`, `can't -> cannot`) so negation cues survive tokenization.
- `STOPWORDS_NON_NEGATION` excludes all negation terms (`no`, `not`, `nor`, `never`, `none`, `nothing`, `neither`, `nowhere`, `cannot`, `without`, `hardly`, `barely`, `scarcely`, `zero`, `lack`, `lacking`).
- **Negation scope tagging**: Within each punctuation-delimited clause, the two content tokens immediately following a negation cue are emitted both as bare tokens and with a `neg_` prefix (e.g., `"not reliable"` → `["not", "reliable", "neg_reliable"]`). Combined with TF-IDF unigrams + bigrams (`ngram_range=(1, 2)`), polarity inversions are preserved cleanly.

## 3. Deduplication & Leakage Prevention
- `deduplicate_dataframe()` removes exact normalized duplicates **before** any train/validation/test split.
- For the real-world OSF reviews dataset (`4,594` unique cleaned reviews), `split_stratified_dataset()` creates a stratified **70% train / 15% validation / 15% test** split.
- For the clearly labeled synthetic dataset, `split_grouped_dataset()` uses `StratifiedGroupKFold(n_splits=6)` grouped by `template_group` (~66.7% train / ~16.7% validation / ~16.7% test) so no phrasing skeleton appears in more than one split.
- `verify_no_leakage()` asserts zero normalized-text overlap and zero `template_group` overlap across all splits before training begins.
