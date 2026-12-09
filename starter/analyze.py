from dataclasses import dataclass
import json
from pathlib import Path


class SplitError(ValueError):
    pass


@dataclass
class Cluster:
    key: str
    task_ids: list[str]
    evidence: list[dict]
    hypothesis: str = ""
    split: str = "dev"


def load_dev_trace(path: str) -> list[dict]:
    """Đọc tệp UTF-8 JSONL tại path, trả danh sách object theo thứ tự tệp.

    Bỏ dòng trắng, tệp rỗng cho danh sách rỗng. Một dòng thiếu split hoặc
    có split khác dev làm hỏng cả lượt đọc và gây SplitError. Tệp thiếu gây
    OSError, JSON lỗi gây ValueError. Ví dụ 2 dòng dev và 1 dòng trắng cho 2 row.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Tác vụ và trace.
    """
    rows = []
    with Path(path).open("r", encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict) or row.get("split") != "dev":
                raise SplitError("Trace phải thuộc split dev")
            rows.append(row)
    return rows


def cluster_failures(rows: list[dict], min_size: int = 3) -> list[Cluster]:
    """Nhận trace dev và kích thước cụm tối thiểu, trả các Cluster tất định.

    Cụm dùng khóa family:tag đầu tiên, chỉ gồm tác vụ trượt, tính task_id
    duy nhất. Evidence lưu tối thiểu 2 event test_result thật dưới dạng
    {task_id, split, event}. hypothesis ban đầu rỗng. Loại cụm nhỏ hoặc
    thiếu evidence. Từ chối split khác dev bằng SplitError và min_size < 1
    bằng ValueError. Ví dụ 3 tác vụ cùng họ và tag đủ evidence tạo 1 cụm
    với min_size=3, còn 2 tác vụ tạo 0 cụm.

    Xem docs/GUIDE.md § CP1, docs/CONTRACTS.md § Hàm học viên.
    """
    if min_size < 1:
        raise ValueError("min_size phải lớn hơn hoặc bằng 1")

    grouped: dict[str, dict] = {}
    for row in rows:
        if not isinstance(row, dict) or row.get("split") != "dev":
            raise SplitError("Trace phải thuộc split dev")
        if row.get("passed") or not row.get("task_id") or not row.get("family"):
            continue
        tags = row.get("failed_tags") or []
        if not isinstance(tags, list) or not tags:
            continue
        key = f"{row['family']}:{tags[0]}"
        group = grouped.setdefault(key, {"task_ids": [], "evidence": []})
        task_id = row["task_id"]
        if task_id not in group["task_ids"]:
            group["task_ids"].append(task_id)
        for event in row.get("events", []):
            if not isinstance(event, dict) or event.get("type") != "test_result":
                continue
            event_tags = event.get("failed_tags") or []
            if event.get("passed") is False and tags[0] in event_tags:
                group["evidence"].append({"task_id": task_id, "split": "dev", "event": event})

    clusters = []
    for key, group in grouped.items():
        if len(group["task_ids"]) >= min_size and len(group["evidence"]) >= 2:
            clusters.append(Cluster(key, group["task_ids"], group["evidence"]))
    return clusters
