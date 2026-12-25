# Biztraq Web UI Automation — Test Cases

Central test case registry for Biztraq Web UI automation. Each test case lists its step-by-step actions, expected results, and execution status. Automated runs update the corresponding test case status and execution notes automatically.

## Test Case Summary

| Test Case ID | Module / Sub-Module | Test Case Name | Entry Point | Status | Last Executed | Execution Notes |
|---|---|---|---|---|---|---|
<!-- TC:TC-MCC-001:SUMMARY -->
| `TC-MCC-001` | Case Management → Referrals-PI → Active Cases → Visits | Create & Approve Referral-PI, Open Active Case, Add & Save Visit Record | `run_mcc.py` | **PASSED** | 2026-12-26 01:01 | Record `Ugmkhe Nelzkyn` (`CASE35095`); Visit saved (2 mandatory fields) in 2m 27s |
<!-- /TC:TC-MCC-001:SUMMARY -->
<!-- TC:TC-MCC-002:SUMMARY -->
| `TC-MCC-002` | Case Management → Module Grids | Smoke Navigate Referrals-PI, Visits, and Active Cases Grids | `flows/module_grids_flow.py` | **PASSED** | 2026-12-25 23:39 | All 3 module grids loaded and returned to Case Management home |
<!-- /TC:TC-MCC-002:SUMMARY -->
<!-- TC:TC-BIZDRIVE-001:SUMMARY -->
| `TC-BIZDRIVE-001` | BizDRIVE (Local Prep) | Build Local Folder & PDF Upload Tree (`D:\BizdriveLoadTest`) | `run_build_tree.py` | **PASSED** | 2026-12-25 23:07 | Created 3,000 folders (500 parent × 5 nested) and 5,000 PDFs |
<!-- /TC:TC-BIZDRIVE-001:SUMMARY -->
<!-- TC:TC-BIZDRIVE-002:SUMMARY -->
| `TC-BIZDRIVE-002` | BizDRIVE BETA | Upload Local Folder Tree and Verify Upload Complete Toaster | `run_bizdrive.py` | **NOT RUN** | — | Skipped per user instruction |
<!-- /TC:TC-BIZDRIVE-002:SUMMARY -->

---

<!-- TC:TC-MCC-001:DETAILS:START -->
## TC-MCC-001: Create & Approve Referral-PI, Open Active Case, Add & Save Visit Record

- **Module:** Case Management → Referrals-PI → Active Cases → Visits
- **Script:** `run_mcc.py` (`flows/mcc_flow.py`)
- **Account:** `mcc` (`mcc.support`)
- **Status:** **PASSED**
- **Last Executed:** 2026-12-26 01:01
- **Duration:** 2m 27s
- **Summary:** Created Referral `Ugmkhe Nelzkyn`, approved status, opened `CASE35095` in Active Cases, and saved a new Visit record (mandatory fields: `Date & Time of Service`, `Case Type`).

| Step # | Test Step | Expected Result | Status | Actual / Notes |
|---|---|---|---|---|
| 1 | Navigate to `https://biztraqonline.com/Auth/Login` and log in with `mcc.support` credentials | Main navigation layout and solution dashboard load | **PASSED** | Login succeeded (`1. Login success`) |
| 2 | Open **Case Management** tile and click **Referrals - PI** | Referrals-PI SlickGrid loads | **PASSED** | `personal_injury Referrals - PI` grid loaded |
| 3 | Click **Add Record** (`+`) in Referrals-PI | Add Record modal dialog (`mat-dialog-container`) opens | **PASSED** | Modal opened; 27 visible fields discovered |
| 4 | Dynamically fill mandatory fields (`First Name`, `Last Name`, `Date Of Birth`) while preserving auto-populated `Display Name` | Mandatory fields filled; auto-populated `Display Name` not overwritten | **PASSED** | `First Name='Ugmkhe'`, `Last Name='Nelzkyn'`, kept `Display Name='Ugmkhe Nelzkyn'`, `DOB='11/11/1990'` |
| 5 | Click **Save & Close** | Dialog closes cleanly and Referrals-PI grid reloads | **PASSED** | Saved & closed on attempt 1 |
| 6 | Search created `Display Name` in Referrals-PI grid | Matching record appears in the grid | **PASSED** | Found `Ugmkhe Nelzkyn` via Search (Enter) |
| 7 | Update **Referral Status** from `New` to `Approved` | Status dropdown updates cell value to `Approved` | **PASSED** | Referral Status set to `Approved` |
| 8 | Return to **Case Management** home and open **Active Cases** | Active Cases SlickGrid loads | **PASSED** | `monitor_heart Active Cases` grid loaded |
| 9 | Locate **Patient Name** column dynamically and search created record name | Matching Active Case row appears in grid | **PASSED** | Found `Ugmkhe Nelzkyn-1990-11-11` (`CASE35095`) on attempt 1 |
| 10 | Open the matched Active Case record | Active Case `kendo-window` opens for the patient | **PASSED** | Opened `Case Management - Active Cases - Ugmkhe Nelzkyn-1990-11-11` |
| 11 | Navigate to **Visits** sub-module inside the opened Active Case | Visits sub-module view loads | **PASSED** | Navigated to `Visits` |
| 12 | Click **Add New Record** (`Add Linked Record`) inside Visits | Dynamic Visit Add Record form opens | **PASSED** | Modal opened; 39 visible fields discovered |
| 13 | Inspect widget types, preserve prefilled fields, and fill/select only mandatory required fields | All mandatory fields filled with widget-appropriate values; prefilled defaults kept | **PASSED** | `Date & Time of Service='12/26/2026 10:30 am'`, `Case Type='Personal Injury'` |
| 14 | Click **Save & Close** (with self-healing validation retry) and close Active Case window | Visit record saves cleanly, form closes, and Active Case window closes | **PASSED** | Saved & closed on attempt 1; window closed |
<!-- TC:TC-MCC-001:DETAILS:END -->

---

<!-- TC:TC-MCC-002:DETAILS:START -->
## TC-MCC-002: Smoke Navigate Referrals-PI, Visits, and Active Cases Grids

- **Module:** Case Management → Module Grids
- **Script:** `flows/module_grids_flow.py`
- **Account:** `mcc` (`mcc.support`)
- **Status:** **PASSED**
- **Last Executed:** 2026-12-25 23:39

| Step # | Test Step | Expected Result | Status | Actual / Notes |
|---|---|---|---|---|
| 1 | Return to Case Management home | Solution tiles are visible | **PASSED** | Verified in previous MCC grid run |
| 2 | Open **Referrals - PI** grid and wait for load, then return home | Referrals-PI grid loads cleanly | **PASSED** | `Referrals PI grid loaded` |
| 3 | Open **Visits** grid and wait for load, then return home | Visits grid loads cleanly | **PASSED** | `Visits grid loaded` |
| 4 | Open **Active Cases** grid and wait for load, then return home | Active Cases grid loads cleanly | **PASSED** | `Active Cases grid loaded` |
<!-- TC:TC-MCC-002:DETAILS:END -->

---

<!-- TC:TC-BIZDRIVE-001:DETAILS:START -->
## TC-BIZDRIVE-001: Build Local Folder & PDF Upload Tree

- **Module:** BizDRIVE (Local Prep)
- **Script:** `run_build_tree.py` (`helpers/local_tree.py`)
- **Account:** N/A (local filesystem only)
- **Status:** **PASSED**
- **Last Executed:** 2026-12-25 23:07

| Step # | Test Step | Expected Result | Status | Actual / Notes |
|---|---|---|---|---|
| 1 | Execute `run_build_tree.py` with default config (`500` parents, `5` nested, `5000` PDFs) | Creates `D:\BizdriveLoadTest` cleanly | **PASSED** | `Local tree ready at D:\BizdriveLoadTest` |
| 2 | Verify folder and PDF counts | 3,000 total folders and 5,000 PDF files generated | **PASSED** | `Created 3000 folders and 5000 PDF files` |
<!-- TC:TC-BIZDRIVE-001:DETAILS:END -->

---

<!-- TC:TC-BIZDRIVE-002:DETAILS:START -->
## TC-BIZDRIVE-002: Upload Local Folder Tree to BizDRIVE BETA

- **Module:** BizDRIVE BETA
- **Script:** `run_bizdrive.py` (`flows/bizdrive_flow.py`)
- **Account:** `joy` (`joy.triulta`)
- **Status:** **NOT RUN**
- **Last Executed:** —

| Step # | Test Step | Expected Result | Status | Actual / Notes |
|---|---|---|---|---|
| 1 | Verify local tree exists at `D:\BizdriveLoadTest` | 500 parent folders and 5,000 PDFs verified | **NOT RUN** | — |
| 2 | Log in as `joy.triulta` and open **BizDRIVE BETA** | BizDRIVE window opens | **NOT RUN** | — |
| 3 | Click **Upload Folder**, select `D:\BizdriveLoadTest`, confirm **Upload** | Upload starts and completes without UI/console errors | **NOT RUN** | — |
| 4 | Wait for upload confirmation toaster | Toaster confirms `Upload complete 5000 files uploaded.` | **NOT RUN** | — |
<!-- TC:TC-BIZDRIVE-002:DETAILS:END -->
