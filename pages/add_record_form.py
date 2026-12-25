import time

from helpers.locators import LocatorHelpers
from pages.dashboard_page import DashboardPage
from pages.dynamic_form import DynamicFormFiller


class AddRecordForm(LocatorHelpers):
    def __init__(self):
        self.dashboard = DashboardPage()
        self.dynamic_form = DynamicFormFiller()

    def type_kendo_date(self, page, el, value):
        inp = el
        tag = el.evaluate("e => e.tagName").lower()
        if "k-dateinput" in (el.get_attribute("class") or "") or tag != "input":
            found = self.child_visible(el, "input.k-input-inner, input", timeout=2000)
            if found is not None:
                inp = found
        inp.scroll_into_view_if_needed()
        inp.click()
        page.keyboard.press("Control+A")
        page.keyboard.press("Backspace")
        page.keyboard.type(value, delay=80)
        time.sleep(0.5)
        page.keyboard.press("Tab")
        time.sleep(0.8)
        print(f"Kendo date send_keys: {value}")

    def type_into(self, page, el, value):
        el.scroll_into_view_if_needed()
        el.click()
        time.sleep(0.4)
        page.keyboard.press("Control+A")
        page.keyboard.press("Backspace")
        time.sleep(0.2)
        page.keyboard.type(value, delay=120)
        time.sleep(0.5)
        page.keyboard.press("Tab")
        time.sleep(0.8)

    def control_for_label(self, label_el):
        found = self.child_visible(
            label_el,
            "xpath=./ancestor::mat-form-field[1]//input | ./ancestor::mat-form-field[1]//textarea",
            timeout=500,
        )
        if found is not None:
            return found
        sib = self.child_visible(label_el, "xpath=./following-sibling::*[1]", timeout=500)
        if sib is not None:
            inp = self.child_visible(sib, "input, textarea", timeout=500)
            return inp if inp is not None else sib
        parent_sib = self.child_visible(label_el, "xpath=./../following-sibling::*[1]", timeout=500)
        if parent_sib is not None:
            inp = self.child_visible(parent_sib, "input, textarea", timeout=500)
            return inp if inp is not None else parent_sib
        return None

    def fill_by_exact_label(self, page, root, label_names, value, is_date=False):
        label_el = self.find_exact_label(root, label_names)
        if label_el is None:
            return False
        print(f"Found label '{self.own_text(label_el)}'")
        if is_date:
            kendo = self.child_visible(
                label_el,
                "xpath=./ancestor::*[contains(@class,'field') or contains(@class,'row') or self::mat-form-field][1]//*[contains(@class,'k-dateinput')]",
                timeout=500,
            ) or self.first_visible(root.locator(".k-dateinput"), timeout=2000)
            if kendo is None:
                return False
            self.type_kendo_date(page, kendo, value)
            return True
        control = self.control_for_label(label_el)
        if control is None:
            return False
        self.type_into(page, control, value)
        return True

    def fill_add_record_form(self, page, root, rec):
        overrides = {
            "First Name": rec["first_name"],
            "Last Name": rec["last_name"],
            "Surname": rec["last_name"],
            "Date of Birth": rec["date_of_birth"],
            "Date Of Birth": rec["date_of_birth"],
        }
        filled_entries = self.dynamic_form.fill_form(
            page,
            root,
            overrides=overrides,
            context=rec,
            fill_optional=False,
            skip_prefilled=True,
        )
        filled_labels = {entry[0].lower() for entry in filled_entries}

        # Fallback to exact-label matcher if dynamic scan missed First/Last/DOB
        for names, value, is_date in (
            (("First Name",), rec["first_name"], False),
            (("Last Name", "Surname"), rec["last_name"], False),
            (("Date of Birth", "Date Of Birth"), rec["date_of_birth"], True),
        ):
            if any(n.lower() in filled_labels for n in names):
                continue
            if self.fill_by_exact_label(page, root, names, value, is_date=is_date):
                filled_labels.add(names[0].lower())
                print(f"Filled {names[0]} (fallback): {value}")
                time.sleep(1.0)

        if "first name" not in filled_labels or (
            "last name" not in filled_labels and "surname" not in filled_labels
        ):
            raise RuntimeError(f"First Name / Last Name were not filled. Filled: {sorted(filled_labels)}")
        return rec["display_name"]

    def save_and_close_form(self, page):
        time.sleep(1.5)
        root = page.locator("mat-dialog-container").last
        self.dynamic_form.save_form(page, root, prefer_close=True, max_retries=2)
        time.sleep(3)
        self.dashboard.wait_for_grid(page, "Referrals PI after save")
