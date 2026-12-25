# Biztraq Web UI Automation

End-to-end Playwright UI automation suite for **Biztraq Online** (`https://biztraqonline.com/Auth/Login`):

- **MCC End-to-End Flow (`run_mcc.py`)** — logs in as `mcc.support`, creates a **Referrals - PI** record, searches it, approves its Referral Status (`New` → `Approved`), navigates to **Active Cases**, searches the created record in the **Patient Name** column, opens the Active Case, navigates to **Visits**, clicks **Add Linked Record**, dynamically detects and fills only the empty mandatory fields, saves the record, and updates [TEST_CASES.md](TEST_CASES.md) automatically.
- **BizDRIVE Flow (`run_build_tree.py` + `run_bizdrive.py`)** — generates a local folder/PDF load-test tree, logs in as `joy.triulta`, opens **BizDRIVE BETA**, uploads the local folder tree, and waits for the upload confirmation toaster.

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

BizDRIVE always logs in with `joy`; MCC uses `ACTIVE_ACCOUNT`.

---

## MCC Flow (`TC-MCC-001`)

Run the MCC end-to-end test case:

```powershell
python run_mcc.py
```

What it executes:
1. Logs in as `mcc.support` and opens **Case Management → Referrals - PI**.
2. Clicks **Add Record**, dynamically fills mandatory fields (`First Name`, `Last Name`, `Date Of Birth`) while preserving auto-populated `Display Name`, and clicks **Save & Close**.
3. Searches the created `Display Name` in the Referrals-PI grid and updates **Referral Status** from **New** to **Approved**.
4. Navigates back to **Case Management** home and opens **Active Cases**.
5. Dynamically locates the **Patient Name** column (resilient to column reordering), searches the created record name, and opens the Active Case `kendo-window`.
6. Navigates to the **Visits** sub-module and clicks **Add Linked Record**.
7. Inspects every field in the dynamic Visit form, skips prefilled fields, fills/selects only empty **mandatory required fields**, saves with self-healing validation retries, closes the window, and updates [TEST_CASES.md](TEST_CASES.md).

---

## Self-Healing Dynamic Form Engine

Because each Biztraq sub-module (`Referrals - PI`, `Visits`, `Active Case Tickets`, `Service Checklist`, `Coding`, etc.) has different fields, ordering, and widgets, `pages/dynamic_form.py` (`DynamicFormFiller`) and `helpers/field_data.py` adapt automatically at runtime:

- **Widget Auto-Detection:**
  - **Text / Numeric / Rich Text:** `input` (text, email, tel, url, number), `textarea`, `kendo-numerictextbox`, `[contenteditable="true"]` rich-text editors, and `mat-autocomplete` inputs.
  - **Date / Date-Time / Time:** `kendo-datepicker`, `kendo-dateinput`, `kendo-datetimepicker`, `kendo-timepicker`, and native `date` / `datetime-local` / `time` inputs (with Kendo calendar/Now+Set popup fallback).
  - **Dropdowns:** `mat-select` (single & multi-select, async lookup overlays), `kendo-dropdownlist`, `kendo-combobox`, `kendo-multiselect`, `kendo-dropdowntree`, `ng-select`, and native `<select>`.
  - **Radio Buttons:** `mat-radio-group` and standalone native `input[type="radio"]` groups.
  - **Checkboxes & Toggles:** `mat-checkbox`, `mat-slide-toggle`, `kendo-switch`, `mat-button-toggle-group`, and native checkboxes.
  - **Image & File Uploads:** `input[type="file"]` (including visually hidden inputs inside upload buttons/dropzones), `kendo-upload`, and `kendo-fileselect` — automatically generates and uploads a matching `.png`, `.pdf`, `.csv`, or `.txt` file under `testdata/uploads/`.
- **Prefilled & Auto-Populated Protection:** Before filling any field, live DOM state is re-checked (`_current_live_state`); any prefilled default, existing attachment/image, or auto-computed value (such as `Display Name`) is preserved untouched.
- **Mandatory Field Filtering & Self-Healing Save:** Detects required fields via Biztraq `<app-required-field>` visibility/opacity, Angular Material required markers, `required`/`aria-required`, and `ng-invalid`. If clicking **Save & Close** surfaces validation errors or newly revealed conditional required fields, the engine heals them and retries saving automatically.
- **Reusable for New Sub-Modules:** Call `rec_creation().add_sub_module_record(page, record_root, "<SubModuleName>", fill_optional=False)` to automate any other sub-module with the same engine.

---

## Test Case Registry & Auto-Tracking (`TEST_CASES.md`)

All test cases, step-by-step actions, expected results, and execution statuses are maintained in [TEST_CASES.md](TEST_CASES.md).

- Automated flows use `helpers/test_case_tracker.py` (`TestCaseRun`) to record per-step `PASSED` / `FAILED` / `SKIPPED` outcomes, timestamps, durations, and execution notes back into [TEST_CASES.md](TEST_CASES.md) after each run.
- Adding a new test case with a new ID (e.g., `TC-MCC-003`) automatically inserts its Summary row and Detailed step table into [TEST_CASES.md](TEST_CASES.md) without affecting existing test cases.

---

## BizDRIVE Flow (`TC-BIZDRIVE-001` & `TC-BIZDRIVE-002`)

Folder generation and upload are separated into two scripts:

**1. Build the local tree (no browser):**
```powershell
python run_build_tree.py
```
Creates `D:\BizdriveLoadTest` with 500 parent folders, 5 nested folders each (3,000 total folders), and 5,000 PDFs.

**2. Upload to BizDRIVE:**
```powershell
python run_bizdrive.py
```
Logs in as `joy`, opens **BizDRIVE BETA**, uses **Upload Folder**, confirms **Upload**, and waits for the `Upload complete 5000 files uploaded.` toaster.

---

## Project Layout

```
BiztraqWebUiAutomation/
  README.md                       Project setup, architecture, and maintenance guide
  TEST_CASES.md                   Central test case registry with steps and auto-updated statuses
  requirements.txt                Python package dependencies (playwright)
  config.py                       URLs, accounts, timeouts, and BizDRIVE counts
  .gitignore                      Excludes venvs, caches, testdata/, and probe/run artifacts
  run_mcc.py                      MCC end-to-end entry point
  run_bizdrive.py                 BizDRIVE upload entry point
  run_build_tree.py               Local BizDRIVE folder/PDF generator
  flows/
    mcc_flow.py                   MCC Referral → Active Cases → Visits orchestration + test tracking
    module_grids_flow.py          Case Management module grids smoke navigation
    bizdrive_flow.py              BizDRIVE upload orchestration
  pages/
    login_page.py                 Biztraq login page object
    dashboard_page.py             Case Management & solution tile navigation
    referrals_grid.py             Referrals-PI grid search, add trigger, and status approval
    add_record_form.py            Referrals-PI form wrapper backed by DynamicFormFiller
    active_cases_page.py          Active Cases Patient Name search, record window, and sub-module navigation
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

With every change pushed to `main`, keep all repository resource files synchronized and committed together:
- **`README.md`** — Update flows, configuration, setup commands, and project layout whenever features or files change.
- **`TEST_CASES.md`** — Record new test cases, updated steps, and latest verified execution statuses.
- **`requirements.txt`** — Keep dependencies in sync with any newly added Python packages.
- **`.gitignore`** — Ensure local environments, generated test files, screenshots, and temporary probe scripts remain excluded.
