import time

from playwright.sync_api import sync_playwright

from config import ACTIVE_ACCOUNT, DEFAULT_TIMEOUT_MS, NAVIGATION_TIMEOUT_MS, USERNAME
from helpers.record import make_random_record
from helpers.test_case_tracker import TestCaseRun
from pages.active_cases_page import ActiveCasesPage
from pages.add_record_form import AddRecordForm
from pages.dashboard_page import DashboardPage
from pages.dynamic_form import DynamicFormFiller
from pages.login_page import LoginPage
from pages.referrals_grid import ReferralsGrid

MCC_FLOW_STEPS = [
    (
        "Navigate to `https://biztraqonline.com/Auth/Login` and log in with `mcc.support` credentials",
        "Main navigation layout and solution dashboard load",
    ),
    (
        "Open **Case Management** tile and click **Referrals - PI**",
        "Referrals-PI SlickGrid loads",
    ),
    (
        "Click **Add Record** (`+`) in Referrals-PI",
        "Add Record modal dialog (`mat-dialog-container`) opens",
    ),
    (
        "Dynamically fill mandatory fields (`First Name`, `Last Name`, `Date Of Birth`) while preserving auto-populated `Display Name`",
        "Mandatory fields filled; auto-populated `Display Name` not overwritten",
    ),
    (
        "Click **Save & Close**",
        "Dialog closes cleanly and Referrals-PI grid reloads",
    ),
    (
        "Search created `Display Name` in Referrals-PI grid",
        "Matching record appears in the grid",
    ),
    (
        "Update **Referral Status** from `New` to `Approved`",
        "Status dropdown updates cell value to `Approved`",
    ),
    (
        "Return to **Case Management** home and open **Active Cases**",
        "Active Cases SlickGrid loads",
    ),
    (
        "Locate **Patient Name** column dynamically and search created record name",
        "Matching Active Case row appears in grid",
    ),
    (
        "Open the matched Active Case record",
        "Active Case `kendo-window` opens for the patient",
    ),
    (
        "Navigate to **Visits** sub-module inside the opened Active Case",
        "Visits sub-module view loads",
    ),
    (
        "Click **Add New Record** (`Add Linked Record`) inside Visits",
        "Dynamic Visit Add Record form opens",
    ),
    (
        "Inspect widget types, preserve prefilled fields, and fill/select only mandatory required fields",
        "All mandatory fields filled with widget-appropriate values; prefilled defaults kept",
    ),
    (
        "Click **Save & Close** (with self-healing validation retry) and close Active Case window",
        "Visit record saves cleanly, form closes, and Active Case window closes",
    ),
]


class rec_creation:
    def __init__(self):
        self.login_page = LoginPage()
        self.dashboard = DashboardPage()
        self.form = AddRecordForm()
        self.grid = ReferralsGrid()
        self.active_cases = ActiveCasesPage()
        self.dynamic_form = DynamicFormFiller()

    def add_sub_module_record(
        self,
        page,
        record_root,
        sub_module_name,
        overrides=None,
        context=None,
        fill_optional=False,
    ):
        """Navigate to any sub-module in an open record, auto-fill its dynamic form, and save."""
        self.active_cases.open_sub_module(page, record_root, sub_module_name)
        form_root = self.active_cases.click_add_sub_record(page, record_root)
        filled = self.dynamic_form.fill_form(
            page,
            form_root,
            overrides=overrides,
            context=context,
            fill_optional=fill_optional,
            skip_prefilled=True,
        )
        self.dynamic_form.save_form(
            page,
            form_root,
            overrides=overrides,
            context=context,
            prefer_close=True,
            max_retries=2,
        )
        print(f"Saved new '{sub_module_name}' record ({len(filled)} field(s) filled)")
        return filled

    def mcc_flow(self):
        tracker = TestCaseRun(
            tc_id="TC-MCC-001",
            module="Case Management → Referrals-PI → Active Cases → Visits",
            name="Create & Approve Referral-PI, Open Active Case, Add & Save Visit Record",
            entry_point="run_mcc.py",
            account=f"`{ACTIVE_ACCOUNT}` (`{USERNAME}`)",
            step_specs=MCC_FLOW_STEPS,
        )
        current_step = 1
        display_name = ""
        case_id = ""
        filled_visit = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=False, args=["--start-maximized"])
            context = browser.new_context(no_viewport=True)
            page = context.new_page()
            page.set_default_timeout(DEFAULT_TIMEOUT_MS)
            page.set_default_navigation_timeout(NAVIGATION_TIMEOUT_MS)
            try:
                current_step = 1
                self.login_page.login(page)
                time.sleep(5)
                tracker.pass_step(1, f"Logged in as `{USERNAME}`")

                current_step = 2
                self.dashboard.open_case_management(page)
                self.dashboard.click_solution_tile(page, "Referral")
                self.dashboard.wait_for_grid(page, "Referrals PI")
                tracker.pass_step(2, "Referrals-PI grid loaded")

                # 1. Add a new record in Referrals - PI and approve its status
                current_step = 3
                self.grid.click_add_record(page)
                root = self.grid.dialog_root(page)
                tracker.pass_step(3, "Referrals-PI Add Record modal opened")

                current_step = 4
                rec = make_random_record()
                display_name = self.form.fill_add_record_form(page, root, rec)
                tracker.pass_step(
                    4,
                    f"First Name='{rec['first_name']}', Last Name='{rec['last_name']}', "
                    f"Display Name='{display_name}', DOB='{rec['date_of_birth']}'",
                )

                current_step = 5
                self.form.save_and_close_form(page)
                tracker.pass_step(5, "Referral saved & dialog closed")

                current_step = 6
                self.grid.search_display_name(page, display_name)
                tracker.pass_step(6, f"Found `{display_name}` in grid")

                current_step = 7
                self.grid.approve_referral_status(page, display_name)
                tracker.pass_step(7, "Referral Status updated to `Approved`")

                # 2. Navigate to Active Cases, search Patient Name, and open the record
                current_step = 8
                self.dashboard.back_to_solution_home(page)
                self.dashboard.click_solution_tile(page, "Active")
                self.dashboard.wait_for_grid(page, "Active Cases")
                tracker.pass_step(8, "Active Cases grid loaded")

                current_step = 9
                match = self.active_cases.search_patient_name(page, display_name)
                case_id = match.get("case_id", "")
                tracker.pass_step(
                    9,
                    f"Found `{display_name}`" + (f" (`{case_id}`)" if case_id else ""),
                )

                current_step = 10
                record_root = self.active_cases.open_record(page, display_name)
                tracker.pass_step(10, f"Opened Active Case window for `{display_name}`")

                # 3. Navigate to Visits inside the Active Case, fill mandatory fields, and save
                current_step = 11
                self.active_cases.open_sub_module(page, record_root, "Visits")
                tracker.pass_step(11, "Navigated to `Visits` sub-module")

                current_step = 12
                form_root = self.active_cases.click_add_sub_record(page, record_root)
                tracker.pass_step(12, "Opened Visit Add Linked Record dialog")

                current_step = 13
                form_context = {**rec, "case_id": case_id}
                filled_visit = self.dynamic_form.fill_form(
                    page,
                    form_root,
                    context=form_context,
                    fill_optional=False,
                    skip_prefilled=True,
                )
                visit_notes = ", ".join(f"{lbl}={val!r}" for lbl, _, _, val in filled_visit) or "Defaults kept"
                tracker.pass_step(13, visit_notes)

                current_step = 14
                self.dynamic_form.save_form(
                    page,
                    form_root,
                    context=form_context,
                    prefer_close=True,
                    max_retries=2,
                )
                print(f"Saved new 'Visits' record ({len(filled_visit)} field(s) filled)")
                time.sleep(3)
                self.active_cases.close_record_window(page, record_root)
                tracker.pass_step(14, "Visit saved & closed; Active Case window closed")

                print(f"MCC flow completed successfully for '{display_name}'")
                time.sleep(2)
            except Exception as e:
                print(f"{type(e).__name__}: {e}")
                tracker.fail_step(current_step, f"{type(e).__name__}: {e}")
                tracker.skip_remaining()
                raise
            finally:
                summary_note = (
                    f"Record `{display_name}`"
                    + (f" (`{case_id}`)" if case_id else "")
                    + f"; Visit saved ({len(filled_visit)} mandatory field(s))"
                    if tracker.overall_status() == "PASSED"
                    else f"Failed at Step {current_step}"
                )
                detail_summary = (
                    f"Created Referral `{display_name}`, approved status, opened `{case_id or display_name}` "
                    f"in Active Cases, and saved a new Visit record ({len(filled_visit)} mandatory field(s))."
                    if tracker.overall_status() == "PASSED"
                    else f"Execution stopped at Step {current_step}."
                )
                try:
                    tracker.save(summary_note=summary_note, detail_summary=detail_summary)
                except Exception as track_err:
                    print(f"Warning: could not update TEST_CASES.md: {track_err}")
                browser.close()
