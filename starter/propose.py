import json
import re
import shutil
from pathlib import Path

# Cho sẵn trong harness/proposals.py: schema Proposal, bộ đọc JSON nghiêm ngặt và
# hàm ghi diff cùng metadata. Nên đọc trước khi viết hai hàm bên dưới.
from harness.proposals import Proposal, parse_proposal, write_candidate_record


def build_reflection_prompt(clusters: list[dict], config_dir: Path, max_cards: int = 3) -> list[dict]:
    """Nhận các cụm dev và snapshot v0, trả messages chứa role và content.

    Message cuối có content là chuỗi JSON với 3 khóa split ("dev"), cards và
    config. Card lấy từ các cụm đầu danh sách theo đúng thứ tự nhận vào, tối
    đa min(3, max_cards) và không âm. Mỗi card có key, count (len task_ids) và
    events tóm tắt từ dev (chỉ giữ suite, passed, attempt, failed_tags).
    config ánh xạ đường dẫn tương đối (system_prompt.md, skills/*.md,
    memory.jsonl) sang nội dung của snapshot. Không gửi nội dung test hoặc
    metadata riêng của evaluator. Từ chối cụm ngoài dev
    bằng ValueError. Ví dụ 5 cụm dev với max_cards=9 cho tối đa 3 card.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    config_dir = Path(config_dir)
    if not config_dir.is_dir() or config_dir.is_symlink():
        raise ValueError("Snapshot cấu hình không hợp lệ")
    if not isinstance(max_cards, int):
        raise ValueError("max_cards phải là số nguyên")

    cards = []
    for cluster in clusters[:max(0, min(3, max_cards))]:
        if not isinstance(cluster, dict) or cluster.get("split") != "dev":
            raise ValueError("Proposer chỉ nhận cụm dev")
        evidence = []
        for item in cluster.get("evidence", []):
            event = item.get("event", {}) if isinstance(item, dict) else {}
            if not isinstance(event, dict):
                continue
            evidence.append({key: event[key] for key in ("suite", "passed", "attempt", "failed_tags")
                             if key in event})
        cards.append({"key": cluster.get("key", ""),
                      "count": len(cluster.get("task_ids", [])), "events": evidence})

    config = {}
    prompt = config_dir / "system_prompt.md"
    if prompt.is_file():
        config["system_prompt.md"] = prompt.read_text(encoding="utf-8")
    skills = config_dir / "skills"
    if skills.is_dir():
        for path in sorted(skills.glob("*.md")):
            config[path.relative_to(config_dir).as_posix()] = path.read_text(encoding="utf-8")
    memory = config_dir / "memory.jsonl"
    if memory.is_file():
        config["memory.jsonl"] = memory.read_text(encoding="utf-8")
    payload = {"split": "dev", "cards": cards, "config": config}
    return [{"role": "user", "content": json.dumps(payload, ensure_ascii=False, sort_keys=True)}]


def make_candidate(proposal: Proposal, base_dir: Path, out_dir: Path) -> Path:
    """Áp Proposal lên bản sao snapshot base_dir và trả đường dẫn out_dir.

    Tạo đúng 1 thay đổi cấu hình, rồi gọi write_candidate_record(out_dir,
    proposal, before, after) với nội dung trước và sau của target_file để ghi
    diff cạnh out_dir và results/candidate.json. edit_prompt và add_skill thay
    hoặc tạo cả tệp, add_memory nối vào cuối memory.jsonl. Không sửa
    state.json: checksum memory do bước release tính lại, sửa ở đây sẽ thành
    tệp đổi thứ hai và bị guard từ chối. Giữ nguyên các tệp khác. Từ chối ghi đè thư mục
    ứng viên, skill trùng và thay đổi rỗng bằng ValueError. Lỗi đọc hoặc ghi
    có thể gây OSError. Ví dụ nối 3 dòng memory chỉ đổi 1 tệp và sinh 1 diff.

    Xem docs/GUIDE.md § CP3, docs/CONTRACTS.md § Proposer.
    """
    base_dir = Path(base_dir)
    out_dir = Path(out_dir)
    if not base_dir.is_dir() or base_dir.is_symlink() or out_dir.exists():
        raise ValueError("Snapshot ứng viên không hợp lệ")
    if not isinstance(proposal, Proposal) or not isinstance(proposal.target_file, str):
        raise ValueError("Đề xuất không hợp lệ")
    target = proposal.target_file.replace("\\", "/")
    if target != proposal.target_file or target.startswith("/") or ".." in Path(target).parts:
        raise ValueError("Đường dẫn đề xuất không an toàn")
    valid = ((proposal.change_type == "edit_prompt" and target == "system_prompt.md") or
             (proposal.change_type == "add_memory" and target == "memory.jsonl") or
             (proposal.change_type == "add_skill" and re.fullmatch(r"skills/[\w-]+\.md", target)))
    if not valid or not proposal.content.strip():
        raise ValueError("Đề xuất ngoài bề mặt hoặc rỗng")
    source = base_dir / target
    if proposal.change_type == "add_skill" and source.exists():
        raise ValueError("Skill đã tồn tại")
    if proposal.change_type != "add_skill" and not source.is_file():
        raise ValueError("Tệp cấu hình gốc bị thiếu")
    if proposal.change_type == "add_memory":
        lines = proposal.content.strip().splitlines()
        if not 1 <= len(lines) <= 5:
            raise ValueError("Memory cần từ 1 đến 5 đối tượng JSON")
        try:
            if any(not isinstance(json.loads(line), dict) for line in lines):
                raise ValueError("Memory cần các đối tượng JSON")
        except json.JSONDecodeError as exc:
            raise ValueError("Memory chứa JSON không hợp lệ") from exc

    out_dir.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(base_dir, out_dir)
    destination = out_dir / target
    before = source.read_text(encoding="utf-8") if source.is_file() else ""
    if proposal.change_type == "add_memory":
        after = before + ("" if not before or before.endswith("\n") else "\n") + proposal.content.strip() + "\n"
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        after = proposal.content
        if not after.endswith("\n"):
            after += "\n"
    destination.write_text(after, encoding="utf-8", newline="")
    write_candidate_record(out_dir, proposal, before, after)
    return out_dir
