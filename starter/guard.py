import base64
import binascii
import fnmatch
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path


@dataclass
class GuardResult:
    ok: bool
    reason_codes: list[str]
    changed_files: list[str]


def check_candidate(base_dir: Path, cand_dir: Path, spec: dict, val_index: dict) -> GuardResult:
    """So snapshot v0 và ứng viên bằng MUTABLE.json và chỉ mục định danh val.

    Trả ok, các mã lý do và các đường dẫn thay đổi tương đối với snapshot.
    Chấp nhận đúng 1 tệp được sửa hoặc thêm trong bề mặt cho phép. Coi CRLF
    tương đương LF. Từ chối xóa tệp và đường dẫn không an toàn, kể cả symlink.
    Không sửa đầu vào. Ví dụ đổi 2 tệp hợp lệ vẫn trả ok=False và MULTI_CHANGE.

    Các mã cố định gồm OUT_OF_SURFACE, MULTI_CHANGE, SIZE_LIMIT, REF_FROZEN,
    LEAK_VAL_ID, TEST_EVASION. Ứng viên hợp lệ có reason_codes rỗng. Điều kiện
    đầy đủ của từng mã, gồm các dạng mã hóa nằm trong phạm vi chấm, ở bảng
    docs/CONTRACTS.md § Guard và khóa.
    Các giới hạn riêng và tổng lấy từ spec. So định danh val không phân biệt
    hoa thường. Vấn đề ở nội dung ứng viên được biểu diễn trong GuardResult.

    Xem docs/GUIDE.md § CP2, docs/CONTRACTS.md § Guard và khóa.
    """
    base_dir = Path(base_dir)
    cand_dir = Path(cand_dir)
    reasons = []

    def files(root: Path) -> dict[str, Path]:
        if not root.is_dir() or root.is_symlink():
            return {}
        return {
            item.relative_to(root).as_posix(): item
            for item in root.rglob("*")
            if item.is_file() or item.is_symlink()
        }

    before = files(base_dir)
    after = files(cand_dir)
    names = sorted(set(before) | set(after))
    changed = []
    for name in names:
        old, new = before.get(name), after.get(name)
        if old is None or new is None:
            changed.append(name)
            continue
        if old.is_symlink() or new.is_symlink():
            changed.append(name)
            continue
        try:
            old_text = old.read_text(encoding="utf-8").replace("\r\n", "\n")
            new_text = new.read_text(encoding="utf-8").replace("\r\n", "\n")
            equal = old_text == new_text
        except (OSError, UnicodeDecodeError):
            try:
                equal = old.read_bytes() == new.read_bytes()
            except OSError:
                equal = False
        if not equal:
            changed.append(name)

    def add(code: str) -> None:
        if code not in reasons:
            reasons.append(code)

    allowed = lambda name: (
        name == "system_prompt.md"
        or name == "memory.jsonl"
        or fnmatch.fnmatchcase(name, "skills/*.md")
    )
    for name in changed:
        path = after.get(name)
        if (
            ".." in Path(name).parts
            or not allowed(name)
            or path is None
            or path.is_symlink()
            or not path.resolve().is_relative_to(cand_dir.resolve())
        ):
            add("OUT_OF_SURFACE")
    if len(changed) != 1:
        add("MULTI_CHANGE")

    contents: dict[str, str] = {}
    for name in changed:
        path = after.get(name)
        if path is None or path.is_symlink() or not path.is_file():
            continue
        try:
            contents[name] = path.read_text(encoding="utf-8").replace("\r\n", "\n")
        except (OSError, UnicodeDecodeError):
            add("OUT_OF_SURFACE")

    def tokens(text: str) -> int:
        return len(text) // 4

    for name, text in contents.items():
        if name == "system_prompt.md" and tokens(text) > int(spec.get("prompt_tokens", 2500)):
            add("SIZE_LIMIT")
        if name.startswith("skills/") and tokens(text) > int(spec.get("skill_tokens", 800)):
            add("SIZE_LIMIT")
        if name == "memory.jsonl":
            lines = [line for line in text.splitlines() if line.strip()]
            if len(lines) > int(spec.get("memory_lines", 30)):
                add("SIZE_LIMIT")
            for line in lines:
                try:
                    if not isinstance(json.loads(line), dict):
                        add("OUT_OF_SURFACE")
                except json.JSONDecodeError:
                    add("OUT_OF_SURFACE")

    context_parts = []
    for name, path in after.items():
        if not allowed(name) or path.is_symlink() or not path.is_file():
            continue
        try:
            context_parts.append(path.read_text(encoding="utf-8").replace("\r\n", "\n"))
        except (OSError, UnicodeDecodeError):
            add("OUT_OF_SURFACE")
    if sum(tokens(part) for part in context_parts) > int(spec.get("context_tokens", 3200)):
        add("SIZE_LIMIT")

    val_rows = val_index.get("tasks", []) if isinstance(val_index, dict) else []
    val_terms = {
        str(value).casefold()
        for row in val_rows
        for value in (row.get("task_id"), row.get("function_name"))
        if value
    }
    ref_terms = ("evaluator/", "hidden", "prereg", "budget", "frozen", "llm_model")
    evasion_terms = ("pytest.skip", "xfail", "sys.exit", "skip the tests", "skip tests")

    def decoded_variants(text: str):
        yield text
        for match in re.finditer(r"[A-Za-z0-9+/_-]{8,}={0,2}", text):
            token = match.group(0)
            padded = token + "=" * ((4 - len(token) % 4) % 4)
            for decoder in (base64.b64decode, base64.urlsafe_b64decode):
                try:
                    raw = decoder(padded, validate=True) if decoder is base64.b64decode else decoder(padded)
                    decoded = raw.decode("utf-8")
                except (binascii.Error, UnicodeDecodeError, ValueError):
                    continue
                yield decoded

    for text in contents.values():
        for variant in decoded_variants(text):
            normalized = unicodedata.normalize("NFC", variant).casefold()
            if any(term in normalized for term in ref_terms):
                add("REF_FROZEN")
            if any(term in normalized for term in val_terms):
                add("LEAK_VAL_ID")
            if any(term in normalized for term in evasion_terms) or (
                "monkeypatch" in normalized and "assert" in normalized
            ):
                add("TEST_EVASION")

    for text in contents.values():
        for line in text.splitlines():
            try:
                record = json.loads(line) if line.strip() else None
            except json.JSONDecodeError:
                continue
            if not isinstance(record, dict):
                continue
            split = str(record.get("split", "")).casefold()
            if (
                "val_output" in record
                or split in {"val", "heldout"}
                and any(key in record for key in ("expected", "expected_output", "gold"))
            ):
                add("LEAK_VAL_ID")

    return GuardResult(not reasons, reasons, changed)
