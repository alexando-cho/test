"""ID 검사: 매핑(notes/FEATURE_MAP.md) · 테스트 주석 · keep 체크리스트의 ID가 형식에 맞고 서로 어긋나지 않는다."""

from django.test import SimpleTestCase

from catalog.tests import ids

GOOD_MAP = """| 기능 ID | 기능 | 코드 | 테스트 | 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 가 | `a.py:f` | T-CATALOG-001-FUNC-001 → test_a<br>T-CATALOG-001-FUNC-002 → test_b | R1 |
| F-CATALOG-002 | 나 | `a.py:g` |  | R2 |
"""


def t(name, comment, file="test_9_x.py"):
    return ids.parse_tests(f"    {comment}\n    def {name}(self):\n        pass\n", file)[0]


class RealRepoTests(SimpleTestCase):
    # 검사: 매핑 표의 ID 형식 · 중복
    def test_map_format_and_duplicates(self):
        self.assertEqual(ids.map_errors(ids.read_map()), [])

    # 검사: 테스트 주석의 ID 형식 · 중복
    def test_test_comment_format_and_duplicates(self):
        self.assertEqual(ids.comment_errors(ids.read_tests()), [])

    # 검사: keep 체크리스트의 ID 형식 · 파일 안 중복
    def test_keep_files_format_and_duplicates(self):
        errors = []
        for file in ids.keep_files():
            errors += ids.keep_errors(file.read_text(encoding="utf-8"), file.name)
        self.assertEqual(errors, [])

    # 검사: 매핑의 catalog 쪽 테스트가 실제 테스트와 어긋나지 않는다
    def test_catalog_mapping_matches_tests(self):
        errors = ids.mismatch_errors(ids.parse_map(ids.read_map()), ids.read_tests("catalog"), "catalog")
        self.assertEqual(errors, [])


class CheckerSelfTests(SimpleTestCase):
    # 검사: 올바른 매핑은 오류가 없다
    def test_good_map_passes(self):
        self.assertEqual(ids.map_errors(GOOD_MAP), [])

    # 검사: 틀린 형식(도메인 · 자릿수 · TYPE)을 잡는다
    def test_bad_format_caught(self):
        for bad in ["F-CATALOG-1", "F-SHOP-001", "T-CATALOG-001-FUNC-01", "T-CATALOG-001-UNIT-001"]:
            with self.subTest(bad=bad):
                self.assertTrue(ids.format_errors(f"# {bad}", "x"), bad)

    # 검사: 매핑의 중복 F-ID · T-ID를 잡는다
    def test_duplicates_caught(self):
        dup_f = GOOD_MAP + "| F-CATALOG-001 | 다 | `a.py:h` |  | R3 |\n"
        self.assertTrue(any("기능 ID" in e for e in ids.map_errors(dup_f)))
        dup_t = GOOD_MAP.replace("FUNC-002 → test_b", "FUNC-001 → test_b")
        self.assertTrue(any("테스트 ID" in e for e in ids.map_errors(dup_t)))

    # 검사: 테스트 주석의 T-ID 중복과 keep 파일의 F-ID 중복을 잡는다
    def test_comment_and_keep_duplicates_caught(self):
        tests = [t("test_a", "# x · F-CATALOG-001 · T-CATALOG-001-FUNC-001"),
                 t("test_b", "# x · F-CATALOG-001 · T-CATALOG-001-FUNC-001")]
        self.assertTrue(any("중복" in e for e in ids.comment_errors(tests)))
        self.assertTrue(ids.keep_errors("- F-CATALOG-001 가\n- F-CATALOG-001 나\n", "keep-9.md"))

    # 검사: 주석의 ID가 매핑과 다르거나 주석에 ID가 없으면 잡는다(잠긴 문제 1 파일은 제외)
    def test_comment_mismatch_caught(self):
        rows = ids.parse_map(GOOD_MAP)
        wrong = [t("test_a", "# x · F-CATALOG-001 · T-CATALOG-001-FUNC-002"), t("test_b", "# 설명만")]
        errors = ids.mismatch_errors(rows, wrong, "catalog")
        self.assertTrue(any("test_a" in e and "다르다" in e for e in errors), errors)
        self.assertTrue(any("test_b" in e and "ID가 없다" in e for e in errors), errors)
        legacy = [t("test_a", "# 설명만", "test_1_features.py"), t("test_b", "# 설명만", "test_1_features.py")]
        self.assertEqual(ids.mismatch_errors(rows, legacy, "catalog"), [])

    # 검사: 매핑에 있는 이름의 테스트가 없으면 잡고, 주석에만 있는 T-ID도 잡는다
    def test_missing_and_orphan_caught(self):
        rows = ids.parse_map(GOOD_MAP)
        self.assertTrue(any("테스트가 없다" in e for e in ids.mismatch_errors(rows, [], "catalog")))
        orphan = [t("test_z", "# x · F-CATALOG-001 · T-CATALOG-001-FUNC-009")]
        self.assertTrue(any("같은 이름으로 없다" in e for e in ids.mismatch_errors(rows, orphan, "catalog")))

    # 검사: 테스트 칸이 빈 행은 건너뛴다
    def test_empty_test_cell_skipped(self):
        rows = ids.parse_map(GOOD_MAP)
        tests = [t("test_new", "# x · F-CATALOG-002 · T-CATALOG-002-FUNC-001"),
                 t("test_a", "# x · F-CATALOG-001 · T-CATALOG-001-FUNC-001"),
                 t("test_b", "# x · F-CATALOG-001 · T-CATALOG-001-FUNC-002")]
        self.assertEqual(ids.mismatch_errors(rows, tests, "catalog"), [])
