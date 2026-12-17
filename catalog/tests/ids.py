"""기능 ID(F-…) · 테스트 ID(T-…) 검사 로직. `test_`로 시작하지 않아 테스트로 수집되지 않는다.

순수 함수(텍스트를 받는다)와 파일을 읽는 함수로 나눈다. test_2_ids · test_3_ids가 쓴다.
"""

import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MAP_FILE = ROOT / "notes" / "FEATURE_MAP.md"
DOMAIN_APP = {"PICKUP": "reservations"}  # 그 밖의 도메인은 catalog
LEGACY = {"test_1_features.py", "test_1_problem.py"}  # baseline-1로 잠긴 파일: 주석에 ID가 없어도 된다

DOMAINS = "CATALOG|PRICING|PICKUP|COMMON"
TYPES = "FUNC|REG|INT|PERF"
LOOSE = re.compile(r"\b[FT]-[A-Z]+-[A-Za-z0-9-]*")
STRICT_F = re.compile(rf"F-({DOMAINS})-(\d{{3}})")
STRICT_T = re.compile(rf"T-({DOMAINS})-(\d{{3}})-({TYPES})-(\d{{3}})")
DEF_TEST = re.compile(r"^\s*def (test_\w+)")


def app_of(domain):
    return DOMAIN_APP.get(domain, "catalog")


def f_of_t(tid):
    """T-CATALOG-004-FUNC-001 → F-CATALOG-004"""
    m = STRICT_T.fullmatch(tid)
    return f"F-{m.group(1)}-{m.group(2)}" if m else None


# ---------- 순수 함수 (텍스트 → 결과) ----------

def format_errors(text, where):
    """느슨한 패턴으로 찾은 토큰이 모두 엄격한 형식에 맞는지 본다."""
    errors = []
    for token in LOOSE.findall(text):
        strict = STRICT_F if token.startswith("F") else STRICT_T
        if not strict.fullmatch(token):
            errors.append(f"{where}: ID 형식이 틀렸다 — {token}")
    return errors


def parse_map(text):
    """매핑 표 → [{"fid", "tests": [(tid, 이름)], "line"}]. 첫 칸이 F-로 시작하는 행만 읽는다."""
    rows = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not cells or not re.match(r"[FT]-", cells[0]):
            continue
        tests = []
        if len(cells) > 3 and cells[3]:
            for item in re.split(r"\s*<br>\s*", cells[3]):
                if not item:
                    continue
                tid, _, name = item.partition("→")
                tests.append((tid.strip(), name.strip()))
        rows.append({"fid": cells[0], "tests": tests, "line": number})
    return rows


def map_errors(text):
    """매핑 표의 형식 · 중복 · T-ID가 속한 F-ID 검사."""
    rows = parse_map(text)
    errors = []
    for row in rows:
        where = f"매핑 {row['line']}줄"
        errors += format_errors(row["fid"], where)
        for tid, name in row["tests"]:
            errors += format_errors(tid, where)
            if STRICT_T.fullmatch(tid) and STRICT_F.fullmatch(row["fid"]) and f_of_t(tid) != row["fid"]:
                errors.append(f"{where}: {tid}는 {row['fid']} 행에 있을 수 없다(도메인 · 번호가 다르다)")
            if not name:
                errors.append(f"{where}: {tid}에 테스트 이름이 없다")
    for fid, n in Counter(r["fid"] for r in rows).items():
        if n > 1:
            errors.append(f"매핑: 기능 ID가 {n}행에 중복이다 — {fid}")
    for tid, n in Counter(t for r in rows for t, _ in r["tests"]).items():
        if n > 1:
            errors.append(f"매핑: 테스트 ID가 {n}번 중복이다 — {tid}")
    return errors


def parse_tests(text, file):
    """테스트 파일 → [{"file", "name", "fid", "tid"}]. `def test_…` 바로 위 주석 한 줄에서 ID를 읽는다."""
    lines = text.splitlines()
    tests = []
    for i, line in enumerate(lines):
        m = DEF_TEST.match(line)
        if not m:
            continue
        comment = lines[i - 1].strip() if i and lines[i - 1].strip().startswith("#") else ""
        tokens = LOOSE.findall(comment)
        tests.append({
            "file": file, "name": m.group(1), "comment": comment,
            "fid": next((t for t in tokens if t.startswith("F")), None),
            "tid": next((t for t in tokens if t.startswith("T")), None),
        })
    return tests


def comment_errors(tests):
    """테스트 주석의 형식 · T-ID 중복 · 주석 안 T-ID와 F-ID의 짝."""
    errors = []
    for t in tests:
        where = f"{t['file']}:{t['name']}"
        errors += format_errors(t["comment"], where)
        if t["tid"] and t["fid"] and STRICT_T.fullmatch(t["tid"]) and f_of_t(t["tid"]) != t["fid"]:
            errors.append(f"{where}: 주석의 {t['tid']}와 {t['fid']}가 짝이 아니다")
    for tid, n in Counter(t["tid"] for t in tests if t["tid"]).items():
        if n > 1:
            errors.append(f"테스트 주석: 테스트 ID가 {n}번 중복이다 — {tid}")
    return errors


def keep_errors(text, file):
    """keep 파일의 형식과, 한 파일 안 F-ID 중복."""
    errors = format_errors(text, file)
    # 체크리스트 줄(`- ★ F-…`)의 ID만 센다. 머리말의 설명 · 예시 속 ID는 세지 않는다.
    fids = [m.group(1) for line in text.splitlines()
            if (m := re.match(r"\s*-\s*(?:★\s*)?(F-[A-Z]+-[A-Za-z0-9-]*)", line))]
    for fid, n in Counter(fids).items():
        if n > 1:
            errors.append(f"{file}: 기능 ID가 {n}번 중복이다 — {fid}")
    return errors


def mismatch_errors(rows, tests, app):
    """매핑 ↔ 그 앱의 테스트 주석 어긋남. 테스트 칸이 빈 행은 건너뛴다. tests는 이 앱의 테스트만."""
    errors = []
    by_name = {}
    for t in tests:
        by_name.setdefault(t["name"], []).append(t)
    row_of = {r["fid"]: r for r in rows}

    for row in rows:
        for tid, name in row["tests"]:
            m = STRICT_T.fullmatch(tid)
            if not m or app_of(m.group(1)) != app:
                continue
            found = by_name.get(name)
            if not found:
                errors.append(f"{tid} → {name}: {app} 앱에 그 이름의 테스트가 없다")
                continue
            for t in found:
                where = f"{tid} → {t['file']}:{name}"
                if t["tid"] or t["fid"]:
                    if t["tid"] != tid or t["fid"] != row["fid"]:
                        errors.append(f"{where}: 주석의 ID({t['fid']} · {t['tid']})가 매핑({row['fid']} · {tid})과 다르다")
                elif t["file"] not in LEGACY:
                    errors.append(f"{where}: 주석에 ID가 없다")

    for t in tests:
        if not t["tid"]:
            continue
        where = f"{t['file']}:{t['name']}"
        m = STRICT_T.fullmatch(t["tid"])
        if not m:
            continue  # 형식 오류는 comment_errors가 알린다
        if app_of(m.group(1)) != app:
            errors.append(f"{where}: {t['tid']}의 도메인은 {app_of(m.group(1))} 앱에 있어야 한다")
            continue
        row = row_of.get(f_of_t(t["tid"]))
        if row is None:
            errors.append(f"{where}: {t['tid']}의 기능 행이 매핑에 없다")
        elif row["tests"] and (t["tid"], t["name"]) not in row["tests"]:
            errors.append(f"{where}: {t['tid']} → {t['name']}이 매핑에 같은 이름으로 없다")
    return errors


# ---------- 파일을 읽는 함수 ----------

def read_map():
    return MAP_FILE.read_text(encoding="utf-8")


def read_tests(app=None):
    """앱(생략하면 catalog · reservations 둘 다)의 test_*.py에서 테스트를 읽는다."""
    tests = []
    for name in ([app] if app else ["catalog", "reservations"]):
        for file in sorted((ROOT / name / "tests").glob("test_*.py")):
            tests += parse_tests(file.read_text(encoding="utf-8"), file.name)
    return tests


def keep_files():
    return sorted((ROOT / "notes").glob("keep-*.md"))
