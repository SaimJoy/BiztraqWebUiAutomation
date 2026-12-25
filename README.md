# Biztraq Web UI Automation

Playwright UI automation suite for **Biztraq Online** (`https://biztraqonline.com/Auth/Login`), covering the **MCC** and **BizDRIVE** automation flows.

---

## Requirements & Setup

- **Python 3.11+**
- **Playwright + Chromium**

```powershell
git clone https://github.com/SaimJoy/BiztraqWebUiAutomation.git
cd BiztraqWebUiAutomation
python -m pip install -r requirements.txt
python -m playwright install chromium
```

> `config.py` automatically sets `PLAYWRIGHT_BROWSERS_PATH` to `%USERPROFILE%\AppData\Local\ms-playwright` on Windows if not already defined.

---

## Configuration

Edit `config.py` (or override BizDRIVE settings via environment variables):

| Setting | Default | Purpose |
|---|---|---|
| `BASE_URL` | `https://biztraqonline.com/Auth/Login` | Target Biztraq login URL |
| `ACCOUNTS` | `mcc`, `joy` | Credentials for MCC and BizDRIVE accounts |
| `ACTIVE_ACCOUNT` | `mcc` | Default login account for MCC flow |
| `DATE_OF_BIRTH` | `11111990` | Digits typed into Kendo Date of Birth fields |
| `DEFAULT_TIMEOUT_MS` | `20000` | Default Playwright action timeout (ms) |
| `NAVIGATION_TIMEOUT_MS` | `90000` | Default Playwright navigation timeout (ms) |
| `BIZDRIVE_LOCAL_ROOT` | `D:\BizdriveLoadTest` | Local root folder generated & uploaded to BizDRIVE |
| `BIZDRIVE_FOLDER_COUNT` | `500` | Parent folders to generate |
| `BIZDRIVE_NESTED_PER_FOLDER` | `5` | Nested folders per parent |
| `BIZDRIVE_TOTAL_FILES` | `5000` | Total PDF files to generate |
| `BIZDRIVE_SLOW_MS` | `5000` | Slow-operation threshold for `HealthMonitor` |

---

## Running Flows

```powershell
# MCC flow
python run_mcc.py

# BizDRIVE flow (build local tree first, then upload)
python run_build_tree.py
python run_bizdrive.py
```

---

## Test Cases Reference

All test cases, detailed execution steps, expected results, and latest run statuses are maintained in **[TEST_CASES.md](TEST_CASES.md)** (auto-updated on execution via `helpers/test_case_tracker.py`).

---

## Self-Healing Dynamic Form Engine

`pages/dynamic_form.py` (`DynamicFormFiller`) and `helpers/field_data.py` adapt automatically across Biztraq sub-module forms regardless of field order or layout:

- **Widget Auto-Detection:** Supports text/numeric/rich-text/autocomplete inputs, Kendo & native date/datetime/time pickers, Material/Kendo/native single & multi-select dropdowns, Material & native radio groups, checkboxes/toggles, and image/file uploads (`.png`, `.pdf`, `.csv`, `.txt`).
- **Prefill Protection:** Checks live field state before input and preserves prefilled defaults, existing files/images, and auto-computed values untouched.
- **Mandatory-Only & Validation Self-Healing:** Detects required fields via `<app-required-field>` visibility/opacity, Angular Material required markers, and `ng-invalid`, retrying submission if conditional validation errors appear.

---

## Project Layout

```
BiztraqWebUiAutomation/
  README.md                       Project setup, commands, and resource index
  TEST_CASES.md                   Test case registry (steps, expected results, and statuses)
  requirements.txt                Python package dependencies (playwright)
  config.py                       URLs, accounts, timeouts, and BizDRIVE counts
  .gitignore                      Excludes venvs, caches, testdata/, and probe/run artifacts
  run_mcc.py                      MCC entry point
  run_bizdrive.py                 BizDRIVE upload entry point
  run_build_tree.py               Local BizDRIVE folder/PDF generator
  flows/
    mcc_flow.py                   MCC orchestration + test tracking
    module_grids_flow.py          Case Management module grids navigation
    bizdrive_flow.py              BizDRIVE upload orchestration
  pages/
    login_page.py                 Biztraq login page object
    dashboard_page.py             Case Management & solution tile navigation
    referrals_grid.py             Referrals-PI grid actions
    add_record_form.py            Referrals-PI form wrapper backed by DynamicFormFiller
    active_cases_page.py          Active Cases search, record window, and sub-module navigation
    dynamic_form.py               Self-healing multi-widget dynamic form engine
    bizdrive_page.py              BizDRIVE BETA folder/file upload controls
  helpers/
    locators.py                   Shared Playwright visibility/label helpers
    record.py                     Random patient record generator
    field_data.py                 Semantic test data & sample upload file generator
    test_case_tracker.py          TEST_CASES.md auto-updater (TestCaseRun)
    health.py                     BizDRIVE UI/network health monitor
    local_tree.py                 Local BizDRIVE folder/PDF tree builder
    test_pdfs.py                  Sample PDF generator
```

Generated files under `testdata/`, `.venv/`, and `D:\BizdriveLoadTest` are excluded from git via `.gitignore`.

---

## Git & Resource Maintenance Policy

With every push to `main`, keep all repository resource files synchronized and committed together (`README.md`, `TEST_CASES.md`, `requirements.txt`, `.gitignore`, and source modules).
