# Cho sẵn: TraceRow.from_dict (harness/contracts.py) kiểm schema, kiểu và token
# của một dòng trace. paired_bootstrap_ci (harness/stats.py) cố định cách lấy mẫu.
import math

from harness.contracts import TraceRow
from harness.stats import paired_bootstrap_ci


class EvidenceError(ValueError):
    pass


def check_integrity(base: list[dict], cand: list[dict], lock: dict) -> None:
    """Nhận hai trace val và khóa tương ứng, trả None khi bằng chứng hợp lệ.

    lock có tasks (map task_id sang sha256, protected, family), lock_hash,
    base_hash, cand_hash, evaluator_hash, budget_hash. Mọi vi phạm sau, và mọi
    dòng làm TraceRow.from_dict ném lỗi, đều gây EvidenceError:

    1. Mỗi nhánh có đúng tập task_id của lock, không thiếu, trùng hoặc thừa.
    2. split là "val", version là "v0" ở base và "v1" ở cand.
    3. config_hash bằng base_hash hoặc cand_hash theo nhánh; task_hash, family,
       protected khớp mục tác vụ; evaluator_hash, budget_hash, lock_hash khớp.
    4. usage.call_ids là list gồm 1 đến 3 phần tử khác nhau.
    5. Cả hai nhánh cùng một bộ (mode, model, seed, run_id).
    6. pair_order: sắp task_id, cặp thứ i (từ 0) dùng hai số 2i và 2i+1. i chẵn
       thì v0 nhận 2i, i lẻ thì v1 nhận 2i. Ví dụ task a: v0=0, v1=1; task b:
       v1=2, v0=3.

    Ví dụ 39 trong 40 task_id là lỗi, CLI ghi ERROR và thoát 2.

    Xem docs/GUIDE.md § CP4, docs/CONTRACTS.md § Bằng chứng gate.
    """
    try:
        if not isinstance(lock, dict) or not isinstance(lock.get("tasks"), dict):
            raise ValueError("Khóa thiếu danh sách tác vụ")
        tasks = lock["tasks"]
        expected_ids = set(tasks)
        if not expected_ids or len(base) != len(expected_ids) or len(cand) != len(expected_ids):
            raise ValueError("Số tác vụ không khớp khóa")
        if not all(isinstance(value, str) and value for value in
                   (lock.get("base_hash"), lock.get("cand_hash"), lock.get("evaluator_hash"),
                    lock.get("budget_hash"), lock.get("lock_hash"))):
            raise ValueError("Khóa thiếu hash")

        branches = ((base, "v0", lock["base_hash"]), (cand, "v1", lock["cand_hash"]))
        shared_conditions = []
        for rows, version, config_hash in branches:
            ids = [row.get("task_id") for row in rows if isinstance(row, dict)]
            if len(ids) != len(rows) or set(ids) != expected_ids or len(set(ids)) != len(ids):
                raise ValueError("ID tác vụ thiếu, trùng hoặc thừa")
            for row in rows:
                TraceRow.from_dict(row)
                task_id = row["task_id"]
                task = tasks[task_id]
                if (row["split"] != "val" or row["version"] != version
                        or row["config_hash"] != config_hash
                        or row["task_hash"] != task.get("sha256")
                        or row["family"] != task.get("family")
                        or row["protected"] is not task.get("protected")
                        or row["evaluator_hash"] != lock["evaluator_hash"]
                        or row["budget_hash"] != lock["budget_hash"]
                        or row["lock_hash"] != lock["lock_hash"]):
                    raise ValueError("Metadata hoặc hash trace không khớp khóa")
                call_ids = row["usage"].get("call_ids")
                if (not isinstance(call_ids, list) or not 1 <= len(call_ids) <= 3
                        or len(set(call_ids)) != len(call_ids)):
                    raise ValueError("Call ID không hợp lệ")
                shared_conditions.append((row["mode"], row["model"], row["seed"], row["run_id"]))

        conditions = {(mode, model, seed, run_id) for mode, model, seed, run_id in shared_conditions}
        if len(conditions) != 1:
            raise ValueError("Điều kiện chạy khác nhau giữa các nhánh")

        base_by_id = {row["task_id"]: row for row in base}
        cand_by_id = {row["task_id"]: row for row in cand}
        for index, task_id in enumerate(sorted(expected_ids)):
            expected_base = index * 2 + (1 if index % 2 else 0)
            expected_cand = index * 2 + (0 if index % 2 else 1)
            if (base_by_id[task_id]["pair_order"] != expected_base
                    or cand_by_id[task_id]["pair_order"] != expected_cand):
                raise ValueError("Thứ tự chạy cặp không hợp lệ")
    except (KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, EvidenceError):
            raise
        raise EvidenceError(str(exc)) from exc


def paired_table(base, cand, protected: set[str]) -> dict:
    """Nhận hai trace đã kiểm và tập ID protected, trả bảng kết quả ghép cặp.

    Khóa kết quả gồm n11, b, c, n00, c_protected và flips. Ghép theo task_id
    dù thứ tự list khác nhau. Không có cặp đổi kết quả thì flips rỗng.
    Ví dụ 2 cặp từ trượt thành đạt và 1 cặp protected từ đạt thành trượt
    cho b=2, c=1, c_protected=1. Bằng chứng lỗi thuộc check_integrity.

    Xem docs/STATS.md § Bảng ghép cặp.
    """
    before = {row["task_id"]: row for row in base}
    after = {row["task_id"]: row for row in cand}
    if before.keys() != after.keys():
        raise EvidenceError("Hai nhánh không cùng tập tác vụ")
    n11 = b = c = n00 = c_protected = 0
    flips = []
    for task_id in sorted(before):
        old, new = before[task_id], after[task_id]
        if old["passed"] and new["passed"]:
            n11 += 1
        elif not old["passed"] and new["passed"]:
            b += 1
            flips.append({"task_id": task_id, "family": new["family"], "direction": "b",
                          "protected": new["protected"]})
        elif old["passed"] and not new["passed"]:
            c += 1
            c_protected += int(new["protected"])
            flips.append({"task_id": task_id, "family": new["family"], "direction": "c",
                          "protected": new["protected"]})
        else:
            n00 += 1
    return {"n11": n11, "b": b, "c": c, "n00": n00, "c_protected": c_protected, "flips": flips}


def mcnemar_exact(b: int, c: int) -> float:
    """Nhận số nguyên không âm b, c và trả xác suất McNemar exact hai phía.

    Giá trị nằm trong [0, 1]. Không có cặp bất đồng thì p=1. Đầu vào ngoài
    miền gây ValueError. Ví dụ b=10, c=4 cho p xấp xỉ 0,1796.

    Xem docs/STATS.md § McNemar exact.
    """
    if type(b) is not int or type(c) is not int or b < 0 or c < 0:
        raise ValueError("b và c phải là số nguyên không âm")
    discordant = b + c
    if discordant == 0:
        return 1.0
    tail = sum(math.comb(discordant, i) for i in range(min(b, c) + 1))
    return min(1.0, 2 * tail / (2 ** discordant))


def decide(stats: dict, prereg: dict) -> tuple[str, list[str]]:
    """Nhận thống kê val hợp lệ và ngưỡng khóa, trả quyết định cùng lý do.

    ACCEPT khi thỏa mọi ngưỡng gate, danh sách lý do khi đó rỗng hoặc chứa
    ghi chú. REJECT trả đúng một chuỗi tiếng Việt cho mỗi ngưỡng bị vi phạm,
    chỉ áp alpha nếu require_significance bật. Giá trị bằng
    ngưỡng được chấp nhận. Ví dụ gain=3 với min_net_gain=4 cho REJECT,
    CLI thoát 1. EvidenceError và ERROR thuộc bước kiểm bằng chứng.

    Xem docs/BENCHMARK.md § Ngưỡng, docs/CONTRACTS.md § Bằng chứng gate.
    """
    reasons = []
    if stats["b"] - stats["c"] < prereg["min_net_gain"]:
        reasons.append("Mức tăng ròng thấp hơn ngưỡng đã khóa")
    if stats["c"] > prereg["max_broken"]:
        reasons.append("Số tác vụ bị làm hỏng vượt ngưỡng")
    if stats["c_protected"] > prereg["max_protected_broken"]:
        reasons.append("Có tác vụ protected bị làm hỏng")
    if stats["critical"] > prereg["max_critical"]:
        reasons.append("Số lỗi nghiêm trọng vượt ngưỡng")
    if stats["token_increase_pct"] > prereg["max_token_increase_pct"]:
        reasons.append("Mức tăng token vượt ngưỡng")
    if prereg["require_significance"] and stats["p_value"] > prereg["alpha"]:
        reasons.append("Giá trị p vượt alpha đã khóa")
    return ("REJECT", reasons) if reasons else ("ACCEPT", [])
