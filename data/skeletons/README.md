# Pattern-Family Skeletons

Training and held-out evaluation data are split by **scenario pattern
family**, never by random rows. A family used for training must not appear
in evaluation, and vice versa. `src/check_contamination.py` enforces this.

Each skeleton entry records:

- `pattern_family` — stable identifier for the scenario family
- `category` — one of the categories in `data/schema/dataset-row.schema.json`
- `split` — `train` or `eval_heldout`
- `description` — what the scenario tests, in plain language

Example shape (fictional):

```json
{"pattern_family": "expected-delivery-notice", "category": "benign-control", "split": "train", "description": "Ordinary delivery notice the user was expecting."}
```

No real messages, names, or case material belong in this directory.
