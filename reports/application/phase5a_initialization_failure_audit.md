# Phase 5A — Dashboard Initialization Failure Investigation Audit

## 1. Root Cause Summary

The CycloneAI dashboard initialization failure (`Failed to initialize dashboard data: JSON.parse: unexpected character at line 1 column 874 of the JSON data`) is caused by **invalid non-RFC-8259 `NaN` tokens emitted in the JSON response of `GET /api/explainability`**.

- **Origin:** `reports/model/phase3d_feature_importance_stability.csv` leaves the four linear-model coefficient columns (`coef_D_mean`, `coef_ESCS+_mean`, `coef_D_sign_consistent_3folds`, `coef_ESCS+_sign_consistent_3folds`) empty for `RandomForestClassifier` rows (lines 39–75).
- **Serialization Defect:** `pd.read_csv()` parses those empty cells as IEEE `float('nan')`, which `CycloneAIAppContext.build_explainability_payload()` serializes directly via `.to_dict("records")`. `CycloneHandler._send_json()` then calls `json.dumps(payload)` with Python's default `allow_nan=True`, emitting bare `NaN` literals instead of `null`.
- **Browser Impact:** Python `json.loads()` accepts `NaN` by default (masking the bug in prior unit tests), whereas Chrome's strict RFC 8259 `res.json()` / `JSON.parse()` rejects the first bare `NaN` token at **line 1, column 874**, causing `Promise.all(...)` in `dashboard/app.js` `init()` to reject and replace `#contentRoot` with the error banner while the static sidebar remains visible.

**Classification:** Backend serialization defect (`src/dashboard/server.py`), exposed during strict browser JSON parsing in `dashboard/app.js`.

---

## 2. Exact Failing Endpoint, File & Line Trace

- **Failing Endpoint:** `GET /api/explainability`
- **HTTP Status & Headers:** `HTTP 200`, `Content-Type: application/json; charset=utf-8`, body length = `24706` bytes.
- **Malformation Location:** First non-standard `NaN` token at **line 1, offset 873 (1-based column 874)**; `60` total `NaN` occurrences (`4` coefficient columns × `15` `RandomForestClassifier` feature rows; 1-based columns `[874, 898, 936, 978, 1547, 1571, 1609, 1651, ...]`).
- **Actual Malformed Response Excerpt (columns 780–1010):**
  ```text
  "rank_max": 3, "rank_range": 2, "stability_classification": "HIGHLY_STABLE", "coef_D_mean": NaN, "coef_ESCS+_mean": NaN, "coef_D_sign_consistent_3folds": NaN, "coef_ESCS+_sign_consistent_3folds": NaN}, {"model_name": "RandomFores
  ```
- **Precise Responsible Code:**
  - [server.py](file:///c:/vscode/projects/Supervised/src/dashboard/server.py#L296-L308) — `CycloneAIAppContext.build_explainability_payload()` lines `297–302` (`rf_stab` `.to_dict("records")` retains pandas `NaN` floats).
  - [server.py](file:///c:/vscode/projects/Supervised/src/dashboard/server.py#L457-L459) — `CycloneHandler._send_json()` line `458` (`json.dumps(payload)` defaults to `allow_nan=True`).
- **Frontend Call Site:**
  - [app.js](file:///c:/vscode/projects/Supervised/dashboard/app.js#L15-L20) — `apiGet(url)` calls `await res.json()`.
  - [app.js](file:///c:/vscode/projects/Supervised/dashboard/app.js#L853-L878) — `init()` awaits `Promise.all([...])` on `/api/overview`, `/api/samples`, `/api/model-comparison`, `/api/explainability`, `/api/dataset-explorer`; any rejection triggers `catch (err)` at lines `875–877`.

---

## 3. Scope Across All Dashboard Endpoints

Strict RFC 8259 parsing checks (`json.loads(raw, parse_constant=reject_nan)`) against the live server (`http://127.0.0.1:8501`, recorded in [phase5a_api_response_diagnostics.txt](file:///c:/vscode/projects/Supervised/reports/application/phase5a_api_response_diagnostics.txt)) confirm the defect is isolated to `/api/explainability`:

| Method & Endpoint | HTTP Status | Content-Type | Length (bytes) | Strict RFC 8259 JSON |
| :--- | :---: | :--- | ---: | :--- |
| `GET /api/overview` | 200 | `application/json; charset=utf-8` | 1,716 | PASS |
| `GET /api/samples` | 200 | `application/json; charset=utf-8` | 38,281 | PASS |
| `GET /api/model-comparison` | 200 | `application/json; charset=utf-8` | 30,186 | PASS |
| **`GET /api/explainability`** | **200** | `application/json; charset=utf-8` | **24,706** | **FAIL (`NaN` at col 874; 60 `NaN`s total)** |
| `GET /api/dataset-explorer` | 200 | `application/json; charset=utf-8` | 7,434 | PASS |
| `POST /api/predict/sample` (`ACAD_21`) | 200 | `application/json; charset=utf-8` | 7,230 | PASS |
| `POST /api/predict/upload` (valid `.npz`) | 200 | `application/json; charset=utf-8` | 198,457 | PASS |

No HTML error pages, Python tracebacks, stdout logging artifacts, encoding mismatches, `Infinity` tokens, or invalid string escapes were found in any endpoint response.

---

## 4. Recommended Minimal Correction (Pending Review Authorization)

1. **Sanitize non-finite values in `src/dashboard/server.py`:** Convert pandas `NaN` / non-finite floats to Python `None` (`null` in JSON) before serialization (e.g., normalizing records in `build_explainability_payload()` and/or via a small sanitizer helper invoked in `_send_json()`).
2. **Enforce strict JSON in `_send_json()` (`line 458`):** Call `json.dumps(sanitized_payload, allow_nan=False)` so any future `NaN`/`Infinity` value raises immediately server-side instead of sending malformed JSON to browsers.
3. **Add strict JSON regression test:** Assert `json.loads(raw, parse_constant=...)` succeeds with zero `NaN`/`Infinity` tokens across every `GET` and `POST` endpoint.

---

## 5. Reproducible Test Case (Read-Only Diagnostic Script)

```python
import json
import urllib.request

def reject_non_rfc_json(token: str) -> None:
    raise ValueError(f"Non-standard JSON token {token!r}")

with urllib.request.urlopen("http://127.0.0.1:8501/api/explainability") as resp:
    raw = resp.read().decode("utf-8")

# Fails with ValueError on 'NaN' at 1-based column 874 (offset 873)
json.loads(raw, parse_constant=reject_non_rfc_json)
```

*(Note: No source files, datasets, model artifacts, or frozen metrics were modified during Phase 5A investigation.)*
