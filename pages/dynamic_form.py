"""Self-healing, widget-aware dynamic form filler for Biztraq sub-modules."""

import time

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from helpers.field_data import (
    classify_field_semantics,
    generate_value_for_field,
    lookup_override,
)
from helpers.locators import LocatorHelpers

SKIP_OPTION_TEXTS = {
    "",
    "--",
    "---",
    "none",
    "-- none --",
    "select",
    "select...",
    "select one",
    "select option",
    "select all",
    "choose...",
    "loading...",
    "no data found",
    "no records found",
    "add new",
}

DISCOVER_FIELDS_JS = """(root) => {
  const PLACEHOLDER_TOKENS = new Set([
    '', '--', '---', 'none', '-- none --', 'select', 'select...', 'select one',
    'select option', 'choose...', 'loading...', 'no data found', 'no records found'
  ]);

  const cleanLabelText = (node) => {
    if (!node) return '';
    const clone = node.cloneNode(true);
    for (const req of clone.querySelectorAll('app-required-field')) {
      req.remove();
    }
    return (clone.innerText || clone.textContent || '')
      .replace(/\\*/g, ' ')
      .replace(/\\s+/g, ' ')
      .trim();
  };

  const hasVisibleRequiredStar = (container) => {
    if (!container) return false;
    for (const reqEl of container.querySelectorAll('app-required-field, .mat-placeholder-required, .mat-form-field-required-marker')) {
      const span = reqEl.querySelector('span') || reqEl;
      const style = getComputedStyle(span);
      if (style.display !== 'none' && style.visibility !== 'hidden' && parseFloat(style.opacity || '1') > 0.1) {
        return true;
      }
    }
    return false;
  };

  const isVisibleBox = (node) => {
    if (!node) return false;
    const rect = node.getBoundingClientRect();
    const style = getComputedStyle(node);
    return rect.width > 0 && rect.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
  };

  const extractLabelsAndContainer = (el) => {
    const labels = [];
    const seen = new Set();
    const pushLabel = (txt) => {
      const clean = (txt || '').replace(/\\s+/g, ' ').trim();
      if (clean && clean.length < 100 && !seen.has(clean.toLowerCase())) {
        seen.add(clean.toLowerCase());
        labels.push(clean);
      }
    };

    if (el.id) {
      const explicit = root.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (explicit) pushLabel(cleanLabelText(explicit));
    }

    const mff = el.closest('mat-form-field');
    let prefix = '';
    let suffix = '';
    if (mff) {
      const ml = mff.querySelector('mat-label, label');
      if (ml) pushLabel(cleanLabelText(ml));
      const p = mff.querySelector('[matprefix], .mat-form-field-prefix');
      if (p) prefix = (p.innerText || '').trim();
      const s = mff.querySelector('[matsuffix], .mat-form-field-suffix');
      if (s) suffix = (s.innerText || '').trim();
    }

    let fieldContainer = mff || el.parentElement;
    let cur = el.parentElement;
    for (let depth = 0; depth < 10 && cur && cur !== root; depth++, cur = cur.parentElement) {
      const cls = (cur.className || '').toString();
      if (
        cls.includes('gdColumns') ||
        cls.includes('fields') ||
        cls.includes('radio-button-field') ||
        cls.includes('form-group') ||
        cls.includes('upload') ||
        cur.tagName.toLowerCase() === 'app-library-field-display' ||
        cur.tagName.toLowerCase() === 'fieldset'
      ) {
        fieldContainer = cur;
      }
      const directLabel = cur.querySelector(
        ':scope > .fm-field-label, :scope > label, :scope > legend, :scope > .field-label, :scope > .form-label, :scope > .radio-button-label .fm-field-label'
      );
      if (directLabel && !directLabel.contains(el)) {
        pushLabel(cleanLabelText(directLabel));
      }
      const prev = cur.previousElementSibling;
      if (prev && !prev.querySelector('input, select, textarea, mat-select, kendo-datepicker, kendo-datetimepicker')) {
        const pt = cleanLabelText(prev);
        if (pt && pt.length < 80 && pt !== '$' && pt !== '%') {
          pushLabel(pt);
        }
      }
      if (cls.includes('gdColumns') || cls.includes('radio-button-field') || cur.tagName.toLowerCase() === 'fieldset') {
        break;
      }
    }

    return { labels, prefix, suffix, fieldContainer };
  };

  const inspectLiveValue = (el, widget, container) => {
    const cls = (el.className || '').toString();
    if (widget === 'mat-select') {
      const valEl = el.querySelector('.mat-select-value-text, .mat-mdc-select-value-text');
      const txt = valEl ? (valEl.innerText || '').trim() : '';
      return [!cls.includes('mat-select-empty') && !PLACEHOLDER_TOKENS.has(txt.toLowerCase()), txt];
    }
    if (widget === 'mat-radio-group') {
      const checked = el.querySelector('mat-radio-button.mat-radio-checked, mat-radio-button.mat-mdc-radio-checked, input[type="radio"]:checked');
      const txt = checked ? (checked.innerText || checked.value || '').trim() : '';
      return [!!checked, txt];
    }
    if (widget === 'radio-group') {
      const name = el.getAttribute('name');
      const group = name
        ? Array.from(root.querySelectorAll(`input[type="radio"][name="${CSS.escape(name)}"]`))
        : [el];
      const checked = group.find(r => r.checked);
      return [!!checked, checked ? (checked.value || 'checked') : ''];
    }
    if (widget.startsWith('kendo-date') || widget === 'kendo-timepicker') {
      const inner = el.querySelector('input');
      const val = inner ? (inner.value || '').trim() : '';
      const low = val.toLowerCase();
      const ok = val.length > 0 && !['month', 'day', 'year', 'hour', 'minute'].some(t => low.includes(t));
      return [ok, val];
    }
    if (widget === 'kendo-numerictextbox') {
      const inner = el.querySelector('input');
      const val = inner ? (inner.value || '').trim() : '';
      return [val.length > 0, val];
    }
    if (['kendo-dropdownlist', 'kendo-combobox', 'kendo-multiselect', 'kendo-dropdowntree'].includes(widget)) {
      const chips = Array.from(el.querySelectorAll('.k-chip-label, .k-chip-content'))
        .map(c => (c.innerText || '').trim()).filter(Boolean);
      if (chips.length > 0) return [true, chips.join(', ')];
      const valEl = el.querySelector('.k-input-value-text, input.k-input-inner');
      const val = valEl ? ((valEl.value !== undefined ? valEl.value : valEl.innerText) || '').trim() : '';
      return [val.length > 0 && !PLACEHOLDER_TOKENS.has(val.toLowerCase()), val];
    }
    if (widget === 'ng-select') {
      const vals = Array.from(el.querySelectorAll('.ng-value-label')).map(v => (v.innerText || '').trim()).filter(Boolean);
      return [vals.length > 0, vals.join(', ')];
    }
    if (widget === 'mat-checkbox' || widget === 'mat-slide-toggle') {
      const checked = cls.includes('mat-checkbox-checked') || cls.includes('mat-checked') ||
        !!el.querySelector('input[type="checkbox"]:checked');
      return [checked, checked ? 'true' : 'false'];
    }
    if (widget === 'kendo-switch') {
      const checked = cls.includes('k-switch-on') || el.getAttribute('aria-checked') === 'true';
      return [checked, checked ? 'true' : 'false'];
    }
    if (widget === 'mat-button-toggle-group') {
      const checked = el.querySelector('mat-button-toggle.mat-button-toggle-checked');
      return [!!checked, checked ? (checked.innerText || '').trim() : ''];
    }
    if (widget === 'checkbox') {
      return [!!el.checked, el.checked ? 'true' : 'false'];
    }
    if (widget === 'select') {
      const opt = el.selectedOptions && el.selectedOptions[0];
      const txt = opt ? (opt.text || '').trim() : '';
      const val = (el.value || '').trim();
      return [val.length > 0 && !PLACEHOLDER_TOKENS.has(txt.toLowerCase()), txt || val];
    }
    if (['file', 'kendo-upload', 'kendo-fileselect'].includes(widget)) {
      const fileInput = el.tagName.toLowerCase() === 'input' ? el : el.querySelector('input[type="file"]');
      if (fileInput && fileInput.files && fileInput.files.length > 0) {
        return [true, Array.from(fileInput.files).map(f => f.name).join(', ')];
      }
      const scope = container || el.parentElement || el;
      const existingFile = scope.querySelector(
        '.k-upload-files .k-file, .uploaded-file, .file-item, .file-preview, [class*="uploaded-item"]'
      );
      if (existingFile && isVisibleBox(existingFile)) {
        return [true, (existingFile.innerText || 'uploaded-file').trim().slice(0, 60)];
      }
      const existingImg = scope.querySelector('img[src]:not([src=""])');
      if (existingImg && isVisibleBox(existingImg)) {
        const src = (existingImg.getAttribute('src') || '').toLowerCase();
        if (!src.includes('placeholder') && !src.includes('default-avatar') && !src.includes('no-image')) {
          return [true, src.slice(0, 60)];
        }
      }
      return [false, ''];
    }
    if (widget === 'richtext') {
      const txt = (el.innerText || '').trim();
      return [txt.length > 0, txt];
    }
    const val = (el.value !== undefined ? String(el.value) : (el.innerText || '')).trim();
    return [val.length > 0, val];
  };

  const widgetSelector = [
    'kendo-datetimepicker',
    'kendo-datepicker',
    'kendo-timepicker',
    'kendo-dateinput',
    'kendo-numerictextbox',
    'kendo-dropdownlist',
    'kendo-combobox',
    'kendo-multiselect',
    'kendo-dropdowntree',
    'kendo-switch',
    'kendo-upload',
    'kendo-fileselect',
    'mat-select',
    'mat-radio-group',
    'mat-checkbox',
    'mat-slide-toggle',
    'mat-button-toggle-group',
    'ng-select',
    'select',
    'textarea',
    'input',
    '[contenteditable="true"]',
  ].join(',');

  const wrapperSelector = [
    'kendo-datetimepicker',
    'kendo-datepicker',
    'kendo-timepicker',
    'kendo-dateinput',
    'kendo-numerictextbox',
    'kendo-dropdownlist',
    'kendo-combobox',
    'kendo-multiselect',
    'kendo-dropdowntree',
    'kendo-switch',
    'kendo-upload',
    'kendo-fileselect',
    'mat-select',
    'mat-radio-group',
    'mat-checkbox',
    'mat-slide-toggle',
    'mat-button-toggle-group',
    'ng-select',
  ].join(',');

  const results = [];
  const seenRadioGroups = new Set();
  const nodes = Array.from(root.querySelectorAll(widgetSelector));
  let idx = 0;

  for (const el of nodes) {
    // Skip controls inside SlickGrid headers/filters or open dropdown popups
    if (el.closest('.slick-headerrow, .slick-header, .mat-select-panel, .mat-autocomplete-panel, .k-popup')) continue;

    const tag = el.tagName.toLowerCase();
    const inputType = (el.getAttribute('type') || '').toLowerCase();
    if (tag === 'input' && ['hidden', 'submit', 'button', 'reset', 'image'].includes(inputType)) {
      continue;
    }

    // Skip inner controls owned by a composite widget we already handle
    const parentWidget = el.parentElement ? el.parentElement.closest(wrapperSelector) : null;
    if (parentWidget && root.contains(parentWidget)) continue;

    // Group standalone native radio buttons by `name`
    let widget = tag;
    if (tag === 'input' && inputType === 'radio') {
      const radioName = el.getAttribute('name') || `__anon_radio_${idx}`;
      if (seenRadioGroups.has(radioName)) continue;
      seenRadioGroups.add(radioName);
      widget = 'radio-group';
    } else if (tag === 'input' && ['date', 'datetime-local', 'time', 'checkbox', 'file'].includes(inputType)) {
      widget = inputType;
    } else if (el.getAttribute('contenteditable') === 'true' && tag !== 'input' && tag !== 'textarea') {
      widget = 'richtext';
    }

    // File inputs are frequently styled visually hidden inside a visible upload button/dropzone
    const { labels, prefix, suffix, fieldContainer } = extractLabelsAndContainer(el);
    if (widget === 'file') {
      if (!isVisibleBox(el) && !isVisibleBox(fieldContainer || el.parentElement)) {
        continue;
      }
    } else if (!isVisibleBox(el)) {
      continue;
    }

    const cls = (el.className || '').toString();
    const disabled =
      el.hasAttribute('disabled') ||
      el.getAttribute('aria-disabled') === 'true' ||
      cls.includes('mat-select-disabled') ||
      cls.includes('k-disabled');
    const readonly =
      el.hasAttribute('readonly') ||
      el.getAttribute('aria-readonly') === 'true' ||
      cls.includes('k-readonly');

    const [hasValue, currentValue] = inspectLiveValue(el, widget, fieldContainer);

    const appWrapper = el.closest(
      'app-date-picker, app-datetime-picker, app-lookup-dropdown, app-record-lookup-dropdown, mat-form-field'
    );
    const invalid =
      cls.includes('ng-invalid') ||
      el.getAttribute('aria-invalid') === 'true' ||
      (appWrapper ? (appWrapper.className || '').toString().includes('ng-invalid') : false) ||
      (fieldContainer ? !!fieldContainer.querySelector('mat-error, .mat-error') : false);

    const required =
      el.hasAttribute('required') ||
      el.getAttribute('aria-required') === 'true' ||
      hasVisibleRequiredStar(fieldContainer) ||
      invalid;

    const multiple =
      el.hasAttribute('multiple') ||
      cls.includes('mat-select-multiple') ||
      tag === 'kendo-multiselect';

    const fileInput = tag === 'input' && inputType === 'file' ? el : el.querySelector('input[type="file"]');
    const accept = fileInput ? (fileInput.getAttribute('accept') || '') : '';
    const isAutocomplete =
      el.getAttribute('aria-autocomplete') === 'list' ||
      el.hasAttribute('matautocomplete') ||
      cls.includes('mat-autocomplete-trigger');

    const maxAttr = parseInt(el.getAttribute('maxlength') || '0', 10);
    const fieldId = `biztraq-field-${idx++}`;
    el.setAttribute('data-biztraq-field-id', fieldId);

    const rect = (isVisibleBox(el) ? el : (fieldContainer || el.parentElement)).getBoundingClientRect();
    results.push({
      fieldId,
      widget,
      inputType,
      name: el.getAttribute('name') || el.getAttribute('formcontrolname') || '',
      placeholder: el.getAttribute('placeholder') || el.getAttribute('data-placeholder') || '',
      ariaLabel: el.getAttribute('aria-label') || '',
      accept,
      isAutocomplete,
      labels,
      prefix,
      suffix,
      required,
      invalid,
      disabled,
      readonly,
      multiple,
      hasValue,
      currentValue: String(currentValue || '').slice(0, 80),
      maxlength: Number.isFinite(maxAttr) && maxAttr > 0 ? maxAttr : 0,
      y: Math.round(rect.y),
    });
  }

  return results;
}"""

LIVE_STATE_JS = """(el, args) => {
  const widget = args.widget;
  const PLACEHOLDER_TOKENS = new Set([
    '', '--', '---', 'none', '-- none --', 'select', 'select...', 'select one',
    'select option', 'choose...', 'loading...', 'no data found', 'no records found'
  ]);
  const cls = (el.className || '').toString();
  const appWrapper = el.closest(
    'app-date-picker, app-datetime-picker, app-lookup-dropdown, app-record-lookup-dropdown, mat-form-field'
  );
  const fieldContainer = el.closest('.gdColumns, .fields, .radio-button-field, .form-group, fieldset') || el.parentElement;
  const invalid =
    cls.includes('ng-invalid') ||
    el.getAttribute('aria-invalid') === 'true' ||
    (appWrapper ? (appWrapper.className || '').toString().includes('ng-invalid') : false) ||
    (fieldContainer ? !!fieldContainer.querySelector('mat-error, .mat-error') : false);

  let hasValue = false;
  let value = '';

  if (widget === 'mat-select') {
    const v = el.querySelector('.mat-select-value-text, .mat-mdc-select-value-text');
    value = v ? (v.innerText || '').trim() : '';
    hasValue = !cls.includes('mat-select-empty') && !PLACEHOLDER_TOKENS.has(value.toLowerCase());
  } else if (widget === 'mat-radio-group') {
    const c = el.querySelector('mat-radio-button.mat-radio-checked, mat-radio-button.mat-mdc-radio-checked, input[type="radio"]:checked');
    hasValue = !!c;
    value = c ? (c.innerText || c.value || '').trim() : '';
  } else if (widget === 'radio-group') {
    const name = el.getAttribute('name');
    const scope = el.closest('form, mat-dialog-container, kendo-window') || document;
    const group = name
      ? Array.from(scope.querySelectorAll(`input[type="radio"][name="${CSS.escape(name)}"]`))
      : [el];
    const c = group.find(r => r.checked);
    hasValue = !!c;
    value = c ? (c.value || 'checked') : '';
  } else if (widget.startsWith('kendo-date') || widget === 'kendo-timepicker') {
    const inner = el.querySelector('input');
    value = inner ? (inner.value || '').trim() : '';
    const low = value.toLowerCase();
    hasValue = value.length > 0 && !['month', 'day', 'year', 'hour', 'minute'].some(t => low.includes(t));
  } else if (widget === 'kendo-numerictextbox') {
    const inner = el.querySelector('input');
    value = inner ? (inner.value || '').trim() : '';
    hasValue = value.length > 0;
  } else if (['kendo-dropdownlist', 'kendo-combobox', 'kendo-multiselect', 'kendo-dropdowntree'].includes(widget)) {
    const chips = Array.from(el.querySelectorAll('.k-chip-label, .k-chip-content'))
      .map(c => (c.innerText || '').trim()).filter(Boolean);
    if (chips.length > 0) {
      hasValue = true;
      value = chips.join(', ');
    } else {
      const valEl = el.querySelector('.k-input-value-text, input.k-input-inner');
      value = valEl ? ((valEl.value !== undefined ? valEl.value : valEl.innerText) || '').trim() : '';
      hasValue = value.length > 0 && !PLACEHOLDER_TOKENS.has(value.toLowerCase());
    }
  } else if (widget === 'ng-select') {
    const vals = Array.from(el.querySelectorAll('.ng-value-label')).map(v => (v.innerText || '').trim()).filter(Boolean);
    hasValue = vals.length > 0;
    value = vals.join(', ');
  } else if (widget === 'mat-checkbox' || widget === 'mat-slide-toggle') {
    hasValue = cls.includes('mat-checkbox-checked') || cls.includes('mat-checked') ||
      !!el.querySelector('input[type="checkbox"]:checked');
    value = hasValue ? 'true' : 'false';
  } else if (widget === 'kendo-switch') {
    hasValue = cls.includes('k-switch-on') || el.getAttribute('aria-checked') === 'true';
    value = hasValue ? 'true' : 'false';
  } else if (widget === 'mat-button-toggle-group') {
    const c = el.querySelector('mat-button-toggle.mat-button-toggle-checked');
    hasValue = !!c;
    value = c ? (c.innerText || '').trim() : '';
  } else if (widget === 'checkbox') {
    hasValue = !!el.checked;
    value = hasValue ? 'true' : 'false';
  } else if (widget === 'select') {
    const opt = el.selectedOptions && el.selectedOptions[0];
    const txt = opt ? (opt.text || '').trim() : '';
    const val = (el.value || '').trim();
    hasValue = val.length > 0 && !PLACEHOLDER_TOKENS.has(txt.toLowerCase());
    value = txt || val;
  } else if (['file', 'kendo-upload', 'kendo-fileselect'].includes(widget)) {
    const fileInput = el.tagName.toLowerCase() === 'input' ? el : el.querySelector('input[type="file"]');
    if (fileInput && fileInput.files && fileInput.files.length > 0) {
      hasValue = true;
      value = Array.from(fileInput.files).map(f => f.name).join(', ');
    } else if (fieldContainer) {
      const existingFile = fieldContainer.querySelector(
        '.k-upload-files .k-file, .uploaded-file, .file-item, .file-preview, [class*="uploaded-item"]'
      );
      if (existingFile && existingFile.offsetWidth > 0) {
        hasValue = true;
        value = (existingFile.innerText || 'uploaded-file').trim().slice(0, 60);
      } else {
        const img = fieldContainer.querySelector('img[src]:not([src=""])');
        if (img && img.offsetWidth > 0) {
          const src = (img.getAttribute('src') || '').toLowerCase();
          if (!src.includes('placeholder') && !src.includes('default-avatar') && !src.includes('no-image')) {
            hasValue = true;
            value = src.slice(0, 60);
          }
        }
      }
    }
  } else if (widget === 'richtext') {
    value = (el.innerText || '').trim();
    hasValue = value.length > 0;
  } else {
    value = (el.value !== undefined ? String(el.value) : (el.innerText || '')).trim();
    hasValue = value.length > 0;
  }

  return { hasValue, value: String(value || '').slice(0, 80), invalid };
}"""


class DynamicFormFiller(LocatorHelpers):
    """Self-healing form filler that adapts to varying sub-module schemas and layouts."""

    def discover_fields(self, root):
        """Return metadata for every visible form control inside `root`."""
        return root.evaluate(DISCOVER_FIELDS_JS)

    def _dismiss_open_overlays(self, page):
        """Close any lingering CDK/Kendo dropdown overlays cleanly."""
        for _ in range(3):
            open_panel = page.locator(
                ".cdk-overlay-pane .mat-select-panel, .cdk-overlay-pane .mat-autocomplete-panel, "
                ".cdk-overlay-pane mat-option, .k-animation-container .k-popup"
            )
            if self.first_visible(open_panel, timeout=200) is None:
                return
            page.keyboard.press("Escape")
            time.sleep(0.2)
            backdrop = page.locator(".cdk-overlay-backdrop.cdk-overlay-backdrop-showing")
            if self.first_visible(open_panel, timeout=150) is not None and backdrop.count() > 0:
                try:
                    backdrop.last.click(force=True)
                    time.sleep(0.2)
                except Exception:
                    pass

    def _fill_kendo_datetime(self, page, el, meta, value):
        inner = el.locator("input.k-input-inner, input").first
        try:
            inner.scroll_into_view_if_needed()
            inner.click()
            time.sleep(0.2)
            page.keyboard.press("Control+A")
            page.keyboard.press("Backspace")
            page.keyboard.type(str(value), delay=60)
            time.sleep(0.3)
            page.keyboard.press("Tab")
            time.sleep(0.4)
            cur = (inner.input_value() or "").lower()
            cls = el.get_attribute("class") or ""
            if cur and "month" not in cur and "year" not in cur and "ng-invalid" not in cls:
                return cur
        except Exception:
            pass

        # Self-healing fallback: use the Kendo calendar/time popup (Now/Today + Set)
        toggle = el.locator("button.k-input-button, button.k-select, button").first
        if toggle.count() > 0:
            toggle.scroll_into_view_if_needed()
            toggle.click(force=True)
            time.sleep(0.6)
            popup = page.locator(".k-animation-container .k-popup, kendo-popup").last
            for sel in (
                "button:has-text('NOW')",
                "button:has-text('Now')",
                ".k-calendar-nav-today",
                ".k-today",
                "button:has-text('Today')",
            ):
                btn = self.first_visible(popup.locator(sel), timeout=400)
                if btn is not None:
                    btn.click(force=True)
                    time.sleep(0.3)
                    break
            set_btn = self.first_visible(
                popup.locator("button:has-text('Set'), button.k-time-accept"), timeout=800
            )
            if set_btn is not None:
                set_btn.click(force=True)
                time.sleep(0.4)
            self._dismiss_open_overlays(page)
            try:
                return inner.input_value()
            except Exception:
                return "popup-selected"
        return str(value)

    def _fill_kendo_date(self, page, el, meta, value, allow_popup_fallback=True):
        inner = el.locator("input.k-input-inner, input").first
        if inner.count() == 0:
            inner = el
        inner.scroll_into_view_if_needed()
        inner.click()
        time.sleep(0.2)
        page.keyboard.press("Control+A")
        page.keyboard.press("Backspace")
        page.keyboard.type(str(value), delay=70)
        time.sleep(0.3)
        page.keyboard.press("Tab")
        time.sleep(0.4)

        if allow_popup_fallback:
            try:
                cur = (inner.input_value() or "").lower()
                cls = el.get_attribute("class") or ""
                if not cur or "month" in cur or "year" in cur or "ng-invalid" in cls:
                    toggle = el.locator("button.k-input-button, button.k-select, button").first
                    if toggle.count() > 0:
                        toggle.click(force=True)
                        time.sleep(0.5)
                        popup = page.locator(".k-animation-container .k-popup, kendo-popup").last
                        today = self.first_visible(
                            popup.locator(".k-calendar-nav-today, .k-today, button:has-text('Today')"),
                            timeout=600,
                        )
                        if today is not None:
                            today.click(force=True)
                            time.sleep(0.4)
                        self._dismiss_open_overlays(page)
            except Exception:
                pass
        try:
            return inner.input_value()
        except Exception:
            return str(value)

    def _fill_kendo_time(self, page, el, meta, value):
        inner = el.locator("input.k-input-inner, input").first
        if inner.count() > 0:
            inner.scroll_into_view_if_needed()
            inner.click()
            page.keyboard.press("Control+A")
            page.keyboard.press("Backspace")
            page.keyboard.type(str(value), delay=60)
            page.keyboard.press("Tab")
            time.sleep(0.3)
            return inner.input_value()
        return str(value)

    def _fill_kendo_numeric(self, page, el, meta, value):
        inner = el.locator("input.k-input-inner, input").first
        target = inner if inner.count() > 0 else el
        target.scroll_into_view_if_needed()
        target.click()
        page.keyboard.press("Control+A")
        page.keyboard.press("Backspace")
        page.keyboard.type(str(value), delay=50)
        page.keyboard.press("Tab")
        time.sleep(0.3)
        return str(value)

    def _fill_mat_select(self, page, el, meta, override_value=None):
        self._dismiss_open_overlays(page)
        el.scroll_into_view_if_needed()
        time.sleep(0.15)
        try:
            el.click()
        except Exception:
            el.click(force=True)

        options = page.locator(".cdk-overlay-pane mat-option")
        deadline = time.time() + 4.0
        chosen = None
        chosen_text = None
        while time.time() < deadline:
            count = options.count()
            if count > 0:
                valid = []
                for i in range(count):
                    opt = options.nth(i)
                    try:
                        if not opt.is_visible():
                            continue
                        if opt.get_attribute("aria-disabled") == "true":
                            continue
                        opt_cls = opt.get_attribute("class") or ""
                        if "mat-option-disabled" in opt_cls:
                            continue
                        if opt.locator("input").count() > 0 and "search" in opt_cls.lower():
                            continue
                        txt = " ".join((opt.inner_text() or "").split())
                        if txt.lower() in SKIP_OPTION_TEXTS:
                            continue
                        valid.append((opt, txt))
                    except Exception:
                        continue
                if valid:
                    if override_value:
                        wanted = str(override_value).strip().lower()
                        for opt, txt in valid:
                            if txt.lower() == wanted or wanted in txt.lower():
                                chosen, chosen_text = opt, txt
                                break
                    if chosen is None:
                        chosen, chosen_text = valid[0]
                    break
            time.sleep(0.25)

        if chosen is None:
            self._dismiss_open_overlays(page)
            return None

        try:
            chosen.scroll_into_view_if_needed()
            chosen.click()
        except Exception:
            chosen.click(force=True)
        time.sleep(0.35)

        if meta.get("multiple") or self.first_visible(page.locator(".cdk-overlay-pane mat-option"), timeout=250) is not None:
            self._dismiss_open_overlays(page)
        return chosen_text

    def _fill_kendo_dropdown(self, page, el, meta, override_value=None):
        self._dismiss_open_overlays(page)
        el.scroll_into_view_if_needed()
        try:
            el.click()
        except Exception:
            el.click(force=True)
        time.sleep(0.5)

        opts = page.locator(
            ".k-animation-container .k-list-item, .k-animation-container li[role='option'], "
            ".k-animation-container .k-treeview-leaf, .ng-dropdown-panel .ng-option"
        )
        chosen = None
        chosen_text = None
        for i in range(opts.count()):
            opt = opts.nth(i)
            try:
                if not opt.is_visible():
                    continue
                txt = " ".join((opt.inner_text() or "").split())
                if txt.lower() in SKIP_OPTION_TEXTS:
                    continue
                if override_value and str(override_value).strip().lower() in txt.lower():
                    chosen, chosen_text = opt, txt
                    break
                if chosen is None:
                    chosen, chosen_text = opt, txt
            except Exception:
                continue

        if chosen is not None:
            try:
                chosen.click()
            except Exception:
                chosen.click(force=True)
            time.sleep(0.35)
        self._dismiss_open_overlays(page)
        return chosen_text

    def _fill_mat_radio_group(self, page, el, meta, override_value=None):
        radios = el.locator("mat-radio-button")
        chosen = None
        chosen_text = None
        for i in range(radios.count()):
            rb = radios.nth(i)
            try:
                if not rb.is_visible():
                    continue
                cls = rb.get_attribute("class") or ""
                if "mat-radio-disabled" in cls:
                    continue
                txt = " ".join((rb.inner_text() or "").split())
                if override_value and str(override_value).strip().lower() in txt.lower():
                    chosen, chosen_text = rb, txt
                    break
                if chosen is None:
                    chosen, chosen_text = rb, txt
            except Exception:
                continue
        if chosen is None:
            return None
        chosen.scroll_into_view_if_needed()
        label = chosen.locator("label, .mat-radio-label").first
        target = label if label.count() > 0 else chosen
        try:
            target.click()
        except Exception:
            target.click(force=True)
        time.sleep(0.25)
        return chosen_text

    def _fill_native_radio_group(self, page, root, el, meta, override_value=None):
        name = meta.get("name")
        radios = root.locator(f"input[type='radio'][name='{name}']") if name else el
        chosen = None
        chosen_val = None
        for i in range(radios.count()):
            rb = radios.nth(i)
            try:
                if not rb.is_visible() or rb.is_disabled():
                    continue
                val = rb.get_attribute("value") or f"option-{i}"
                if override_value and str(override_value).strip().lower() in val.lower():
                    chosen, chosen_val = rb, val
                    break
                if chosen is None:
                    chosen, chosen_val = rb, val
            except Exception:
                continue
        if chosen is None:
            return None
        chosen.scroll_into_view_if_needed()
        chosen.check(force=True)
        time.sleep(0.2)
        return chosen_val

    def _fill_file_upload(self, page, el, meta, file_path):
        file_input = el if meta["widget"] == "file" else el.locator("input[type='file']").first
        if file_input.count() > 0:
            file_input.set_input_files(file_path)
            time.sleep(0.5)
            return file_path
        trigger = el.locator("button, .k-upload-button, label").first
        if trigger.count() > 0:
            with page.expect_file_chooser(timeout=5000) as fc:
                trigger.click(force=True)
            fc.value.set_files(file_path)
            time.sleep(0.5)
            return file_path
        return None

    def _fill_native_select(self, page, el, meta, override_value=None):
        el.scroll_into_view_if_needed()
        opts = el.evaluate(
            """s => Array.from(s.options).map((o, i) => ({
              i, value: o.value, text: (o.text || '').trim(), disabled: o.disabled
            }))"""
        )
        valid = [o for o in opts if not o["disabled"] and o["value"] and o["text"].lower() not in SKIP_OPTION_TEXTS]
        if not valid:
            return None
        pick = valid[0]
        if override_value:
            wanted = str(override_value).strip().lower()
            for o in valid:
                if wanted in o["text"].lower() or wanted == o["value"].lower():
                    pick = o
                    break
        el.select_option(value=pick["value"])
        time.sleep(0.25)
        return pick["text"]

    def _fill_richtext(self, page, el, meta, value):
        el.scroll_into_view_if_needed()
        el.click(force=True)
        time.sleep(0.15)
        page.keyboard.press("Control+A")
        page.keyboard.press("Backspace")
        page.keyboard.type(str(value), delay=25)
        page.keyboard.press("Tab")
        time.sleep(0.25)
        return str(value)

    def _fill_text_or_textarea(self, page, el, meta, value):
        el.scroll_into_view_if_needed()
        try:
            el.click()
        except Exception:
            el.click(force=True)
        time.sleep(0.15)
        page.keyboard.press("Control+A")
        page.keyboard.press("Backspace")
        text = str(value)
        if len(text) <= 40:
            page.keyboard.type(text, delay=35)
        else:
            el.fill(text)

        # If this text input drives a mat-autocomplete dropdown, pick the first suggestion
        if meta.get("isAutocomplete"):
            time.sleep(0.5)
            opt = self.first_visible(page.locator(".cdk-overlay-pane .mat-autocomplete-panel mat-option"), timeout=1000)
            if opt is not None:
                opt_txt = " ".join((opt.inner_text() or "").split())
                opt.click(force=True)
                time.sleep(0.25)
                return opt_txt or text

        page.keyboard.press("Tab")
        time.sleep(0.25)
        return text

    def _fill_single_field(self, page, root, meta, overrides=None, context=None):
        el = root.locator(f"[data-biztraq-field-id='{meta['fieldId']}']").first
        if el.count() == 0:
            return None

        widget = meta["widget"]
        labels = meta.get("labels") or []
        override = lookup_override(overrides, labels, meta.get("name") or "")
        value = generate_value_for_field(meta, overrides=overrides, context=context)

        if widget in ("file", "kendo-upload", "kendo-fileselect"):
            return self._fill_file_upload(page, el, meta, value)
        if widget == "kendo-datetimepicker":
            return self._fill_kendo_datetime(page, el, meta, value)
        if widget in ("kendo-datepicker", "kendo-dateinput"):
            return self._fill_kendo_date(page, el, meta, value, allow_popup_fallback=(override is None))
        if widget == "kendo-timepicker":
            return self._fill_kendo_time(page, el, meta, value)
        if widget == "kendo-numerictextbox":
            return self._fill_kendo_numeric(page, el, meta, value)
        if widget == "mat-select":
            return self._fill_mat_select(page, el, meta, override_value=override)
        if widget in ("kendo-dropdownlist", "kendo-combobox", "kendo-multiselect", "kendo-dropdowntree", "ng-select"):
            return self._fill_kendo_dropdown(page, el, meta, override_value=override)
        if widget == "mat-radio-group":
            return self._fill_mat_radio_group(page, el, meta, override_value=override)
        if widget == "radio-group":
            return self._fill_native_radio_group(page, root, el, meta, override_value=override)
        if widget == "mat-button-toggle-group":
            btn = self.first_visible(el.locator("mat-button-toggle button:not([disabled])"), timeout=500)
            if btn is not None:
                btn.click(force=True)
                return (btn.inner_text() or "").strip()
            return None
        if widget in ("mat-checkbox", "mat-slide-toggle", "kendo-switch", "checkbox"):
            if meta.get("required") or override is True:
                el.scroll_into_view_if_needed()
                el.click(force=True)
                time.sleep(0.2)
                return "checked"
            return None
        if widget == "select":
            return self._fill_native_select(page, el, meta, override_value=override)
        if widget == "richtext":
            return self._fill_richtext(page, el, meta, value)
        if widget in ("date", "datetime-local", "time"):
            el.scroll_into_view_if_needed()
            if widget == "date":
                el.fill("2026-12-25")
                return "2026-12-25"
            if widget == "datetime-local":
                el.fill("2026-12-25T10:30")
                return "2026-12-25T10:30"
            el.fill("10:30")
            return "10:30"
        return self._fill_text_or_textarea(page, el, meta, value)

    def _current_live_state(self, root, meta):
        """Re-check live value and validity so prefilled/auto-populated fields are never overwritten."""
        el = root.locator(f"[data-biztraq-field-id='{meta['fieldId']}']").first
        if el.count() == 0:
            return {"hasValue": meta["hasValue"], "value": meta["currentValue"], "invalid": meta["invalid"]}
        try:
            return el.evaluate(LIVE_STATE_JS, {"widget": meta["widget"]})
        except Exception:
            return {"hasValue": meta["hasValue"], "value": meta["currentValue"], "invalid": meta["invalid"]}

    def fill_form(
        self,
        page,
        root,
        overrides=None,
        context=None,
        fill_optional=True,
        skip_prefilled=True,
        only_invalid=False,
    ):
        """Discover all fields in `root`, skip prefilled ones, and fill each by detected type."""
        overrides = overrides or {}
        context = context or {}
        filled_summary = []

        fields = self.discover_fields(root)
        req_labels = [
            (f["labels"][0] if f["labels"] else f["widget"])
            for f in fields
            if not f["disabled"] and not f["readonly"] and f["required"]
        ]
        print(
            f"DynamicFormFiller discovered {len(fields)} visible field(s); "
            f"mandatory/required ({len(req_labels)}): {req_labels}"
        )

        for meta in fields:
            if meta["disabled"] or meta["readonly"]:
                continue

            labels = meta.get("labels") or []
            label_display = labels[0] if labels else (meta.get("name") or meta["widget"])
            has_override = lookup_override(overrides, labels, meta.get("name") or "") is not None

            live = self._current_live_state(root, meta)
            live_has_val = live["hasValue"]
            live_invalid = live["invalid"]

            if only_invalid and not (live_invalid or (meta["required"] and not live_has_val)):
                continue
            if not fill_optional and not meta["required"] and not has_override:
                continue
            if skip_prefilled and live_has_val and not has_override and not live_invalid:
                print(f"  [keep prefilled] {label_display} ({meta['widget']}) = {live['value']!r}")
                continue

            kind = classify_field_semantics(meta)
            try:
                written = self._fill_single_field(page, root, meta, overrides=overrides, context=context)
                if written is not None:
                    filled_summary.append((label_display, meta["widget"], kind, written))
                    print(f"  [filled] {label_display} ({meta['widget']}/{kind}) -> {written!r}")
                else:
                    print(f"  [skipped/empty] {label_display} ({meta['widget']})")
            except Exception as exc:
                print(f"  [warn] Could not fill {label_display} ({meta['widget']}): {exc}")
                self._dismiss_open_overlays(page)

        # Pass 2: check if earlier selections dynamically revealed any new required/invalid fields
        if not only_invalid:
            follow_up = [
                f for f in self.discover_fields(root)
                if not f["disabled"] and not f["readonly"] and (f["invalid"] or (f["required"] and not f["hasValue"]))
            ]
            if follow_up:
                print(f"DynamicFormFiller detected {len(follow_up)} newly revealed/invalid required field(s); healing...")
                for meta in follow_up:
                    label_display = (meta.get("labels") or [meta["widget"]])[0]
                    live = self._current_live_state(root, meta)
                    if skip_prefilled and live["hasValue"] and not live["invalid"]:
                        print(f"  [keep prefilled] {label_display} ({meta['widget']}) = {live['value']!r}")
                        continue
                    try:
                        written = self._fill_single_field(page, root, meta, overrides=overrides, context=context)
                        if written is not None:
                            filled_summary.append((label_display, meta["widget"], "healed", written))
                            print(f"  [healed] {label_display} ({meta['widget']}) -> {written!r}")
                    except Exception as exc:
                        print(f"  [warn] Heal failed on {label_display}: {exc}")
                        self._dismiss_open_overlays(page)

        return filled_summary

    def _find_save_button(self, root, prefer_close=True):
        selectors = []
        if prefer_close:
            selectors.extend([
                "xpath=.//button[contains(normalize-space(.), 'Save & Close')]",
                "xpath=.//button[contains(normalize-space(.), 'Save and Close')]",
            ])
        selectors.extend([
            "xpath=.//button[normalize-space()='Save' or normalize-space()='save Save' or contains(normalize-space(.), 'Save')]",
        ])
        for sel in selectors:
            loc = root.locator(sel)
            for i in range(loc.count()):
                btn = loc.nth(i)
                try:
                    if not btn.is_visible() or btn.is_disabled():
                        continue
                    txt = " ".join((btn.inner_text() or "").split())
                    if "cancel" in txt.lower():
                        continue
                    return btn, txt
                except Exception:
                    continue
        return None, ""

    def save_form(self, page, root, overrides=None, context=None, prefer_close=True, max_retries=2):
        """Save the form and self-heal if validation errors block submission."""
        self._dismiss_open_overlays(page)
        dialog_count_before = page.locator("mat-dialog-container").count()

        for attempt in range(max_retries + 1):
            btn, label = self._find_save_button(root, prefer_close=prefer_close)
            if btn is None:
                raise RuntimeError("No visible enabled Save / Save & Close button found in form")

            btn.scroll_into_view_if_needed()
            try:
                btn.click()
            except Exception:
                btn.click(force=True)
            print(f"Clicked form submit button: '{label}' (attempt {attempt + 1})")

            closed = False
            deadline = time.time() + 15.0
            while time.time() < deadline:
                if dialog_count_before > 0 and page.locator("mat-dialog-container").count() < dialog_count_before:
                    closed = True
                    break
                try:
                    if not root.is_visible():
                        closed = True
                        break
                except Exception:
                    closed = True
                    break
                time.sleep(0.5)

            if closed:
                print("Form dialog closed after save")
                time.sleep(2)
                return True

            errors = []
            for err_el in root.locator("mat-error, .mat-error").all():
                try:
                    if err_el.is_visible():
                        txt = (err_el.inner_text() or "").strip()
                        if txt:
                            errors.append(txt)
                except Exception:
                    continue
            if errors:
                print("Form validation errors detected:", errors)

            toasts = []
            for t in page.locator("mat-snack-bar-container, .k-notification, .toast, .toastr").all():
                try:
                    if t.is_visible():
                        txt = " ".join((t.inner_text() or "").split())
                        if txt:
                            toasts.append(txt)
                except Exception:
                    continue
            if toasts:
                print("Form save notification:", toasts)
                if any(w in " ".join(toasts).lower() for w in ("saved", "success", "created", "added")):
                    return True

            invalid_fields = [
                f for f in self.discover_fields(root)
                if not f["disabled"] and not f["readonly"] and (f["invalid"] or (f["required"] and not f["hasValue"]))
            ]
            if not errors and not invalid_fields:
                try:
                    root.wait_for(state="hidden", timeout=25000)
                    print("Form dialog closed after extended wait")
                    time.sleep(2)
                    return True
                except PlaywrightTimeoutError:
                    pass

            if attempt < max_retries:
                print(
                    f"Self-healing form validation before retry {attempt + 2} "
                    f"(invalid/missing fields: {len(invalid_fields)})"
                )
                self.fill_form(
                    page,
                    root,
                    overrides=overrides,
                    context=context,
                    fill_optional=False,
                    skip_prefilled=True,
                    only_invalid=True,
                )
                time.sleep(0.5)

        raise RuntimeError("Form did not close or confirm save after retries")
