"""Page object for Active Cases grid, opened record window, and sub-module navigation."""

import re
import time

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from helpers.locators import LocatorHelpers


class ActiveCasesPage(LocatorHelpers):
    def _find_column_index(self, page, column_names=("Patient Name", "Display Name"), id_hints=("RF_Record_Name",)):
        """Locate a SlickGrid column index by header text or column id (resilient to reordering)."""
        headers = page.locator("documents .slick-header-column")
        count = headers.count()
        wanted = [c.strip().lower() for c in column_names]

        for i in range(count):
            el = headers.nth(i)
            try:
                text = " ".join((el.inner_text() or "").split()).lower()
                title = (el.get_attribute("title") or "").strip().lower()
                if text in wanted or title in wanted:
                    return i, (el.inner_text() or title).strip()
            except Exception:
                continue

        for i in range(count):
            el = headers.nth(i)
            try:
                col_id = el.get_attribute("id") or ""
                if any(hint.lower() in col_id.lower() for hint in id_hints):
                    return i, (el.inner_text() or col_id).strip()
            except Exception:
                continue

        return None, ""

    def _filter_input_for_column(self, page, col_idx):
        """Return the SlickGrid filter input aligned with `col_idx`."""
        if col_idx is not None:
            col = page.locator("documents .slick-headerrow-column").nth(col_idx)
            if col.count() > 0:
                inp = col.locator("input[type='text'], input:not([type='hidden']):not([type='checkbox'])").first
                if inp.count() > 0:
                    return inp

        # Fallback: first visible search-filter input inside documents
        return self.first_visible(page.locator("documents input.search-filter, documents .slick-headerrow input"), timeout=5000)

    def _trigger_search(self, page, search_box):
        """Click 'Search (Enter)' if visible, otherwise press Enter in the filter input."""
        for loc in (
            page.get_by_role("button", name="Search (Enter)"),
            page.get_by_title("Search (Enter)"),
            page.locator("xpath=//*[@title='Search (Enter)' or @aria-label='Search (Enter)' or contains(@mattooltip, 'Search (Enter)')]"),
        ):
            btn = self.first_visible(loc, timeout=600)
            if btn is not None:
                try:
                    btn.click()
                    return
                except Exception:
                    try:
                        btn.click(force=True)
                        return
                    except Exception:
                        pass
        search_box.press("Enter")

    def _wait_loading_hidden(self, page, timeout=20000):
        try:
            page.locator("xpath=//*[contains(normalize-space(.), 'Loading records')]").first.wait_for(
                state="hidden", timeout=timeout
            )
        except PlaywrightTimeoutError:
            pass

    def search_patient_name(self, page, record_name, retries=4):
        """Search the Patient Name column in Active Cases for `record_name`."""
        col_idx, col_label = self._find_column_index(
            page,
            column_names=("Patient Name", "Display Name"),
            id_hints=("RF_Record_Name",),
        )
        print(f"Active Cases search column: idx={col_idx}, label={col_label!r}")

        search_box = self._filter_input_for_column(page, col_idx)
        if search_box is None:
            raise RuntimeError("Active Cases Patient Name search input not found")

        for attempt in range(1, retries + 1):
            search_box.scroll_into_view_if_needed()
            search_box.click()
            search_box.fill("")
            search_box.fill(record_name)
            time.sleep(0.4)
            self._trigger_search(page, search_box)
            print(f"Searched Active Cases Patient Name for '{record_name}' (attempt {attempt}/{retries})")

            time.sleep(4)
            self._wait_loading_hidden(page, timeout=20000)
            time.sleep(1.5)

            rows = page.locator("documents .slick-row")
            for i in range(rows.count()):
                row = rows.nth(i)
                try:
                    row_text = " ".join((row.inner_text() or "").split())
                    if record_name.lower() in row_text.lower():
                        m = re.search(r"\b(CASE\d+)\b", row_text, re.IGNORECASE)
                        case_id = m.group(1) if m else ""
                        print(f"Active Case record found: {row_text[:140]}")
                        return {"row": row, "row_text": row_text, "case_id": case_id}
                except Exception:
                    continue

            if attempt < retries:
                print(f"Record '{record_name}' not yet visible in Active Cases; waiting before retry...")
                time.sleep(5)

        raise RuntimeError(f"Active Case record '{record_name}' not found in Patient Name column")

    def open_record(self, page, record_name):
        """Open the matched Active Case record and return its window/dialog root."""
        rows = page.locator("documents .slick-row")
        target_row = None
        for i in range(rows.count()):
            row = rows.nth(i)
            try:
                if record_name.lower() in (row.inner_text() or "").lower():
                    target_row = row
                    break
            except Exception:
                continue
        if target_row is None:
            raise RuntimeError(f"Could not locate row for '{record_name}' to open")

        windows_before = page.locator("kendo-window").count()
        dialogs_before = page.locator("mat-dialog-container").count()

        # Primary: click the clickable record link inside the Patient Name cell
        link = target_row.locator("a.clickable").first
        if link.count() > 0 and link.is_visible():
            print(f"Opening Active Case record link: {link.inner_text().strip()}")
            link.click()
        else:
            name_cell = target_row.locator(".slick-cell").filter(has_text=record_name).first
            if name_cell.count() > 0:
                print(f"Opening Active Case via double-click on cell '{record_name}'")
                name_cell.dblclick()
            else:
                print("Opening Active Case via double-click on row")
                target_row.dblclick()

        deadline = time.time() + 30.0
        while time.time() < deadline:
            if page.locator("kendo-window").count() > windows_before:
                win = page.locator("kendo-window").last
                if win.is_visible():
                    time.sleep(3)
                    title = ""
                    if win.locator(".k-window-title").count() > 0:
                        title = (win.locator(".k-window-title").first.inner_text() or "").strip()
                    print(f"Opened Active Case kendo-window: {title!r}")
                    return win
            if page.locator("mat-dialog-container").count() > dialogs_before:
                dlg = page.locator("mat-dialog-container").last
                if dlg.is_visible():
                    time.sleep(3)
                    print("Opened Active Case mat-dialog-container")
                    return dlg
            time.sleep(0.5)

        raise RuntimeError(f"Active Case record window did not open for '{record_name}'")

    def open_sub_module(self, page, record_root, sub_module_name="Visits"):
        """Navigate to a sub-module (e.g., Visits) inside an opened Active Case record."""
        wanted = sub_module_name.strip().lower()
        singular = wanted[:-1] if wanted.endswith("s") else wanted

        # Primary: exact title match on ribbon button (excludes 'Open ... in popup' badges)
        ribbon_btns = record_root.locator("button.rib-item")
        best = None
        best_score = -1

        for i in range(ribbon_btns.count()):
            btn = ribbon_btns.nth(i)
            try:
                if not btn.is_visible():
                    continue
                title = (btn.get_attribute("title") or "").strip().lower()
                text = " ".join((btn.inner_text() or "").split()).lower()
                # Strip leading material icon tokens (e.g. 'contact_emergency visits')
                words = [w for w in text.split() if "_" not in w]
                clean_text = " ".join(words).strip()

                if title == wanted or clean_text == wanted:
                    score = 100
                elif title == singular or clean_text == singular:
                    score = 90
                elif (wanted in clean_text or singular in clean_text) and "-" not in clean_text and "popup" not in title:
                    score = 60
                else:
                    continue

                if score > best_score:
                    best = btn
                    best_score = score
            except Exception:
                continue

        # Fallback: any visible tab/nav button inside record_root matching sub_module_name
        if best is None:
            fallback = record_root.locator(
                "xpath=.//*[self::button or self::a or @role='tab'][not(contains(@class,'rib-popup-badge'))]"
            )
            for i in range(fallback.count()):
                el = fallback.nth(i)
                try:
                    if not el.is_visible():
                        continue
                    title = (el.get_attribute("title") or "").strip().lower()
                    text = " ".join((el.inner_text() or "").split()).lower()
                    if "popup" in title or "open " in title:
                        continue
                    if wanted in title or wanted in text or singular == title:
                        best = el
                        break
                except Exception:
                    continue

        if best is None:
            raise RuntimeError(f"Sub-module '{sub_module_name}' not found inside opened Active Case")

        chosen_label = (best.get_attribute("title") or best.inner_text() or sub_module_name).strip()
        best.scroll_into_view_if_needed()
        try:
            best.click()
        except Exception:
            best.click(force=True)
        print(f"Navigated to sub-module: {chosen_label!r}")
        time.sleep(5)
        self._wait_loading_hidden(page, timeout=20000)

    def click_add_sub_record(self, page, record_root):
        """Click Add New Record inside the active sub-module and return the form dialog root."""
        dialogs_before = page.locator("mat-dialog-container").count()
        windows_before = page.locator("kendo-window").count()

        add_btn = None
        for sel in (
            "button[title='Add Linked Record']",
            "button.tab-title-add-btn",
            "button[title*='Add Record' i]",
            "button[title*='Add New' i]",
            "button:has(mat-icon:text-is('add_circle_outline'))",
            "button:has(mat-icon:text-is('add_circle'))",
            "button:has(mat-icon:text-is('add'))",
        ):
            loc = record_root.locator(sel)
            for i in range(loc.count()):
                candidate = loc.nth(i)
                try:
                    if candidate.is_visible() and not candidate.is_disabled():
                        add_btn = candidate
                        break
                except Exception:
                    continue
            if add_btn is not None:
                break

        if add_btn is None:
            raise RuntimeError("Add New Record button not found inside sub-module")

        btn_desc = add_btn.get_attribute("title") or (add_btn.inner_text() or "").strip()
        add_btn.scroll_into_view_if_needed()
        try:
            add_btn.click()
        except Exception:
            add_btn.click(force=True)
        print(f"Clicked sub-module Add Record button: {btn_desc!r}")

        deadline = time.time() + 30.0
        while time.time() < deadline:
            if page.locator("mat-dialog-container").count() > dialogs_before:
                dlg = page.locator("mat-dialog-container").last
                if dlg.is_visible():
                    time.sleep(4)
                    print("Sub-module Add Record form dialog opened (mat-dialog-container)")
                    return dlg
            if page.locator("kendo-window").count() > windows_before:
                win = page.locator("kendo-window").last
                if win.is_visible():
                    time.sleep(4)
                    print("Sub-module Add Record form dialog opened (kendo-window)")
                    return win
            time.sleep(0.5)

        raise RuntimeError("Sub-module Add Record form did not open after clicking Add button")

    def close_record_window(self, page, record_root):
        """Close the opened Active Case kendo-window cleanly if still open."""
        try:
            if not record_root.is_visible():
                return
            close_btn = record_root.locator("button[title='Close'], button[aria-label='Close']").first
            if close_btn.count() > 0 and close_btn.is_visible():
                close_btn.click()
                time.sleep(1.5)
                print("Closed Active Case window")
        except Exception:
            pass
