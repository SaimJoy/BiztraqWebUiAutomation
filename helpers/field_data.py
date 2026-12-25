"""Context-aware test data generator for dynamic Biztraq sub-module forms."""

import base64
import datetime
import os
import random
import re
import string

from config import DATE_OF_BIRTH

UPLOAD_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "testdata", "uploads"))

# Valid 1x1 PNG (RGBA)
_MINIMAL_PNG_B64 = (
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk"
    "+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def ensure_sample_upload_file(accept="", labels=None):
    """Create and return a format-appropriate sample file for image/file upload controls."""
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    accept_low = (accept or "").lower()
    label_low = normalize_label(" ".join(labels or []))

    is_image = (
        any(tok in accept_low for tok in ("image/", ".png", ".jpg", ".jpeg", ".webp", ".gif"))
        or (not accept_low and any(k in label_low for k in ("image", "photo", "avatar", "picture", "logo", "signature", "pic")))
    )
    if is_image:
        path = os.path.join(UPLOAD_DIR, "sample_image.png")
        if not os.path.isfile(path):
            with open(path, "wb") as f:
                f.write(base64.b64decode(_MINIMAL_PNG_B64))
        return path

    if ".csv" in accept_low or "text/csv" in accept_low:
        path = os.path.join(UPLOAD_DIR, "sample_data.csv")
        if not os.path.isfile(path):
            with open(path, "w", encoding="utf-8") as f:
                f.write("id,name\n1,AutoTest\n")
        return path

    if ".txt" in accept_low or "text/plain" in accept_low:
        path = os.path.join(UPLOAD_DIR, "sample_note.txt")
        if not os.path.isfile(path):
            with open(path, "w", encoding="utf-8") as f:
                f.write("Automated QA sample upload.\n")
        return path

    path = os.path.join(UPLOAD_DIR, "sample_document.pdf")
    if not os.path.isfile(path):
        payload = (
            "%PDF-1.1\n"
            "% sample_document.pdf\n"
            "1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
            "2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n"
            "3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] >>endobj\n"
            "trailer<< /Root 1 0 R >>\n"
            "%%EOF\n"
        ).encode("ascii")
        with open(path, "wb") as f:
            f.write(payload)
    return path


def normalize_label(text):
    """Strip asterisks, colons, extra whitespace, and lowercase a field label."""
    cleaned = re.sub(r"[\*\:\?\(\)]+", " ", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
    return cleaned


def _random_alpha(length):
    return "".join(random.choices(string.ascii_lowercase, k=length)).capitalize()


def _random_digits(length):
    return "".join(random.choices(string.digits, k=length))


def _clamp(value, maxlength):
    text = str(value)
    if maxlength and maxlength > 0 and len(text) > maxlength:
        return text[:maxlength]
    return text


def lookup_override(overrides, labels, name=""):
    """Match an explicit override dict against any candidate label or control name."""
    if not overrides:
        return None
    norm_overrides = {normalize_label(k): v for k, v in overrides.items()}
    for candidate in list(labels or []) + ([name] if name else []):
        norm = normalize_label(candidate)
        if not norm:
            continue
        if norm in norm_overrides:
            return norm_overrides[norm]
    return None


def classify_field_semantics(field_meta):
    """Infer semantic data kind from widget type, input type, prefix, and labels."""
    widget = (field_meta.get("widget") or "").lower()
    input_type = (field_meta.get("inputType") or "").lower()
    prefix = (field_meta.get("prefix") or "").strip()
    suffix = (field_meta.get("suffix") or "").strip()
    labels = field_meta.get("labels") or []
    placeholder = field_meta.get("placeholder") or ""
    name = field_meta.get("name") or ""
    label = normalize_label(" ".join(labels + [placeholder, name]))

    if widget in ("kendo-upload", "kendo-fileselect", "file", "image-upload"):
        accept_low = (field_meta.get("accept") or "").lower()
        if any(t in accept_low for t in ("image/", ".png", ".jpg", ".jpeg", ".webp")) or any(
            k in label for k in ("image", "photo", "avatar", "picture", "logo", "signature")
        ):
            return "image_upload"
        return "file_upload"
    if widget in ("kendo-datetimepicker", "datetime-local"):
        return "datetime"
    if widget in ("kendo-datepicker", "kendo-dateinput", "date"):
        if "birth" in label or "dob" in label:
            return "dob"
        return "date"
    if widget in ("kendo-timepicker", "time"):
        return "time"
    if widget in ("mat-select", "kendo-dropdownlist", "kendo-combobox", "kendo-multiselect", "kendo-dropdowntree", "ng-select", "select"):
        return "select"
    if widget in ("mat-radio-group", "radio-group"):
        return "radio"
    if widget in ("mat-checkbox", "mat-slide-toggle", "kendo-switch", "checkbox"):
        return "boolean"
    if widget == "mat-button-toggle-group":
        return "toggle"
    if widget == "richtext":
        return "notes"

    if "$" in prefix or "$" in suffix:
        return "currency"
    if "%" in prefix or "%" in suffix:
        return "percentage"
    if input_type == "email" or "email" in label or "e-mail" in label:
        return "email"
    if input_type == "tel" or any(k in label for k in ("phone", "mobile", "cell", "fax", "telephone")):
        return "phone"
    if input_type == "url" or any(k in label for k in ("website", "url", "homepage")):
        return "url"
    if any(k in label for k in ("amount", "price", "cost", "fee", "billed", "balance", "payment", "rate", "salary", "charge", "copay", "deductible")):
        if "date" not in label and "status" not in label and "method" not in label:
            return "currency"
    if any(k in label for k in ("percent", "pct", "tax rate", "discount")):
        return "percentage"
    if "birth" in label or label == "dob":
        return "dob"
    if "date" in label and "update" not in label:
        return "date"
    if "zip" in label or "postal" in label:
        return "zip"
    if any(k in label for k in ("tracking", "check number", "chk number", "check no", "invoice", "policy", "claim", "account number")):
        return "code_number"
    if input_type == "number" or widget == "kendo-numerictextbox" or any(k in label for k in ("quantity", "qty", "count", "age", "hours", "minutes", "duration", "units", "number")):
        return "integer"
    if "first name" in label:
        return "first_name"
    if "last name" in label or "surname" in label:
        return "last_name"
    if any(k in label for k in ("display name", "full name", "patient name")):
        return "display_name"
    if any(k in label for k in ("company", "firm", "facility", "organization", "employer", "clinic", "hospital")):
        return "company"
    if any(k in label for k in ("address", "street")):
        return "address"
    if "city" in label:
        return "city"
    if "state" in label and "status" not in label:
        return "state"
    if widget == "textarea" or any(k in label for k in ("description", "note", "comment", "summary", "reason", "detail", "remark")):
        return "notes"
    if "case id" in label or label.endswith(" id"):
        return "identifier"
    return "text"


def generate_value_for_field(field_meta, overrides=None, context=None):
    """Generate a relevant, format-valid value for a discovered form field."""
    context = context or {}
    labels = field_meta.get("labels") or []
    primary_label = labels[0] if labels else (field_meta.get("placeholder") or field_meta.get("name") or "Field")
    clean_primary = re.sub(r"\s*\*\s*", "", primary_label).strip() or "Field"
    maxlength = field_meta.get("maxlength") or 0

    override = lookup_override(overrides, labels, field_meta.get("name") or "")
    if override is not None:
        return override

    kind = classify_field_semantics(field_meta)
    today = datetime.date.today()

    if kind in ("image_upload", "file_upload"):
        return ensure_sample_upload_file(field_meta.get("accept") or "", labels=labels)
    if kind == "dob":
        return DATE_OF_BIRTH
    if kind == "date":
        return today.strftime("%m%d%Y")
    if kind == "datetime":
        return today.strftime("%m%d%Y") + "1030AM"
    if kind == "time":
        return "1030AM"
    if kind == "currency":
        return _clamp(f"{random.randint(50, 450)}.00", maxlength)
    if kind == "percentage":
        return _clamp(str(random.randint(5, 25)), maxlength)
    if kind == "email":
        return _clamp(f"qa.{_random_alpha(5).lower()}@example.com", maxlength)
    if kind == "phone":
        return _clamp(f"555{_random_digits(7)}", maxlength)
    if kind == "url":
        return _clamp("https://example.com", maxlength)
    if kind == "zip":
        return _clamp(f"100{_random_digits(2)}", maxlength)
    if kind == "code_number":
        return _clamp(f"TRK{_random_digits(6)}", maxlength)
    if kind == "integer":
        return _clamp(str(random.randint(1, 50)), maxlength)
    if kind == "first_name":
        return _clamp(context.get("first_name") or _random_alpha(6), maxlength)
    if kind == "last_name":
        return _clamp(context.get("last_name") or _random_alpha(7), maxlength)
    if kind == "display_name":
        return _clamp(context.get("display_name") or f"{_random_alpha(6)} {_random_alpha(7)}", maxlength)
    if kind == "company":
        return _clamp("AutoTest Care Group", maxlength)
    if kind == "address":
        return _clamp("120 Main Street", maxlength)
    if kind == "city":
        return _clamp("New York", maxlength)
    if kind == "state":
        return _clamp("NY", maxlength)
    if kind == "identifier":
        if context.get("case_id"):
            return _clamp(context["case_id"], maxlength)
        return _clamp(f"ID{_random_digits(5)}", maxlength)
    if kind == "notes":
        subject = context.get("display_name") or "Record"
        return _clamp(f"Automated QA entry for {subject} ({clean_primary}).", maxlength or 200)
    if kind in ("select", "radio", "toggle", "boolean"):
        return None
    return _clamp(f"AutoTest {clean_primary[:24]} {_random_digits(3)}", maxlength)
