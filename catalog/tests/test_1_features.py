"""문제 1 상품 목록 — 회귀 테스트(지킬 기능). 고치기 전후 모두 통과해야 한다.

기대값은 업무 규칙(docs/rules-1.md)으로 계산한 값이다. 번호(R1 · C1 …)는 harness/CONTRACT-1.md 「지킬 기능」 표의 번호다.
"""

import re

from django.test import TestCase

from catalog.models import Review, Stock
from catalog.tests.factories import make_category, make_product, make_store
from catalog.tests.pages import by_name, names, read_rows

LIST = "/products/"
DETAIL_RATING = re.compile(r"<h2>리뷰\s*<span[^>]*>(.*?)</span>", re.S)


class ListTestCase(TestCase):
    def rows(self, url=LIST):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, f"{url} 응답 코드 {response.status_code}")
        return read_rows(response.content)

    def row(self, name, url=LIST):
        rows = by_name(self.rows(url))
        self.assertIn(name, rows, f"목록에 「{name}」 없음 — 보이는 상품 {len(rows)}개: {sorted(rows)}")
        return rows[name]

    def detail_rating(self, product):
        response = self.client.get(f"/products/{product.slug}/")
        self.assertEqual(response.status_code, 200)
        match = DETAIL_RATING.search(response.content.decode("utf-8"))
        self.assertIsNotNone(match, "상세 화면에서 리뷰 제목 옆 별점을 찾지 못함")
        return " ".join(match.group(1).split())


class R1ActiveOnly(ListTestCase):
    # 판매 중인 상품만 목록에 보인다
    def test_r1_inactive_not_listed(self):
        cake = make_category("케이크", "cake", 1)
        for i in range(5):
            make_product(f"판매 중 {i}", cake)
        make_product("판매 중지 빵", cake, is_active=False)
        rows = self.rows()
        self.assertEqual(len(rows), 5, f"판매 중 5개 + 판매 중지 1개 → 기대 5줄, 실제 {len(rows)}줄")
        self.assertNotIn("판매 중지 빵", names(rows), "판매 중지 상품이 목록에 보임")

    # 판매 중인 상품만 목록에 보인다
    def test_r1_inactive_not_listed_in_category_filter(self):
        cake = make_category("케이크", "cake", 1)
        make_product("판매 중 케이크", cake)
        make_product("판매 중지 케이크", cake, is_active=False)
        rows = self.rows("/products/?category=cake")
        self.assertEqual(names(rows), ["판매 중 케이크"], f"종류 목록의 상품: {names(rows)}")


class R2Order(ListTestCase):
    # 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다
    def test_r2_category_order_then_name(self):
        bread = make_category("식빵", "bread", 2)  # 등록 순서와 표시 순서가 다르다
        cookie = make_category("쿠키", "cookie", 3)
        cake = make_category("케이크", "cake", 1)
        make_product("호두 롤", cake)
        make_product("우유 식빵", bread)
        make_product("녹차 롤", cake)
        make_product("가나 쿠키", cookie)  # 이름만 보면 맨 앞 → 종류 순서가 먼저여야 한다
        self.assertEqual(
            names(self.rows()),
            ["녹차 롤", "호두 롤", "우유 식빵", "가나 쿠키"],
            "기대: 케이크(녹차 롤, 호두 롤) → 식빵 → 쿠키",
        )


class R3Ingredients(ListTestCase):
    def setUp(self):
        self.cat = make_category("케이크", "cake", 1)

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_three_ingredients_all_shown(self):
        make_product("재료 셋", self.cat, ingredients=["버터", "달걀", "밀가루"])
        self.assertEqual(self.row("재료 셋")["ingredients"], "달걀, 밀가루, 버터")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_four_ingredients_one_more(self):
        make_product("재료 넷", self.cat, ingredients=["설탕", "버터", "달걀", "밀가루"])
        self.assertEqual(self.row("재료 넷")["ingredients"], "달걀, 밀가루, 버터 외 1개")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_five_ingredients_two_more_sorted(self):
        make_product("재료 다섯", self.cat, ingredients=["호두", "버터", "밀가루", "설탕", "달걀"])
        self.assertEqual(self.row("재료 다섯")["ingredients"], "달걀, 밀가루, 버터 외 2개")

    # 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다
    def test_r3_ingredients_sorted_by_name_not_by_registration(self):
        make_product("등록 순서 다름", self.cat, ingredients=["호두", "달걀", "버터"])
        self.assertEqual(self.row("등록 순서 다름")["ingredients"], "달걀, 버터, 호두")


class R4Stock(ListTestCase):
    def setUp(self):
        self.cat = make_category("케이크", "cake", 1)
        self.main = make_store("본점")
        self.gangnam = make_store("강남점")
        self.suwon = make_store("수원점", is_open=False)

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_sum_of_open_stores_only(self):
        make_product("재고 합", self.cat, stocks=[(self.main, 3), (self.gangnam, 4), (self.suwon, 10)])
        self.assertEqual(self.row("재고 합")["stock"], "7개", "영업 3 + 4, 휴업 10 제외 → 7개")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_sum_not_inflated_by_other_rows(self):
        # 같은 상품에 재료 4개와 리뷰 5개가 있어도 재고 합은 그대로다(관계를 한 번에 JOIN하면 부풀려진다)
        make_product(
            "재고 합 부풀림", self.cat, ingredients=["달걀", "밀가루", "버터", "설탕"],
            stocks=[(self.main, 3), (self.gangnam, 4), (self.suwon, 10)],
            reviews=[4, 4, 5, 4, (1, True)],
        )
        row = self.row("재고 합 부풀림")
        self.assertEqual(row["stock"], "7개", f"재료 4 · 리뷰 5가 있어도 재고 합 7개여야 함, 실제 {row['stock']}")
        self.assertEqual(row["rating"], "4.3 (4)", f"리뷰 합이 부풀면 안 됨, 실제 {row['rating']}")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_only_closed_store_has_stock_is_soldout(self):
        make_product("휴업에만", self.cat, stocks=[(self.suwon, 5)])
        self.assertEqual(self.row("휴업에만")["stock"], "품절")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_open_zero_closed_five_is_soldout(self):
        make_product("영업 0 휴업 5", self.cat, stocks=[(self.main, 0), (self.suwon, 5)])
        self.assertEqual(self.row("영업 0 휴업 5")["stock"], "품절")

    # 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다
    def test_r4_boundary_one_vs_zero(self):
        make_product("재고 하나", self.cat, stocks=[(self.main, 1)])
        make_product("재고 영", self.cat, stocks=[(self.main, 0)])
        make_product("재고 행 없음", self.cat)
        self.assertEqual(self.row("재고 하나")["stock"], "1개")
        self.assertEqual(self.row("재고 영")["stock"], "품절")
        self.assertEqual(self.row("재고 행 없음")["stock"], "품절")


class R5Rating(ListTestCase):
    def setUp(self):
        self.cat = make_category("케이크", "cake", 1)

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_hidden_review_excluded_and_half_up(self):
        make_product("별점 4.25", self.cat, reviews=[4, 4, 5, 4, (1, True)])
        self.assertEqual(self.row("별점 4.25")["rating"], "4.3 (4)", "(4+4+5+4)÷4=4.25 → 반올림 4.3, 숨김 제외 4건")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_rounds_down_below_half(self):
        make_product("별점 4.14", self.cat, reviews=[5, 4, 4, 4, 4, 4, 4])
        self.assertEqual(self.row("별점 4.14")["rating"], "4.1 (7)", "29÷7=4.14… → 4.1")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_no_review(self):
        make_product("리뷰 없음 상품", self.cat)
        self.assertEqual(self.row("리뷰 없음 상품")["rating"], "리뷰 없음")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_only_hidden_reviews_is_no_review(self):
        make_product("숨김만", self.cat, reviews=[(1, True)])
        self.assertEqual(self.row("숨김만")["rating"], "리뷰 없음")

    # 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다
    def test_r5_single_review_shows_one_decimal(self):
        make_product("리뷰 하나", self.cat, reviews=[5])
        self.assertEqual(self.row("리뷰 하나")["rating"], "5.0 (1)")


class R6Link(ListTestCase):
    # 상품명을 누르면 그 상품의 상세 화면으로 간다
    def test_r6_name_links_to_detail(self):
        cat = make_category("케이크", "cake", 1)
        first = make_product("링크 하나", cat, slug="cake-001")
        second = make_product("링크 둘", cat, slug="cake-002")
        for product in (first, second):
            href = self.row(product.name)["href"]
            self.assertEqual(href, f"/products/{product.slug}/")
            response = self.client.get(href)
            self.assertEqual(response.status_code, 200, f"{href} 응답 {response.status_code}")
            self.assertIn(product.name, response.content.decode("utf-8"))


class R7Fresh(ListTestCase):
    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_stock_change_visible_on_next_request(self):
        cat = make_category("케이크", "cake", 1)
        main, gangnam = make_store("본점"), make_store("강남점")
        product = make_product("재고 변경", cat, stocks=[(main, 3), (gangnam, 4)])
        self.assertEqual(self.row("재고 변경")["stock"], "7개")  # 먼저 한 번 연다
        Stock.objects.filter(product=product, store=main).update(quantity=8)
        self.assertEqual(self.row("재고 변경")["stock"], "12개", "본점 3→8로 바꾼 뒤 → 8+4=12개")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_review_change_visible_on_next_request(self):
        cat = make_category("케이크", "cake", 1)
        product = make_product("리뷰 변경", cat, reviews=[4, 4])
        self.assertEqual(self.row("리뷰 변경")["rating"], "4.0 (2)")
        Review.objects.create(product=product, rating=5)
        Review.objects.filter(product=product, rating=4).first().delete()
        self.assertEqual(self.row("리뷰 변경")["rating"], "4.5 (2)", "4·4 → 4·5로 바꾼 뒤")
        hidden = Review.objects.filter(product=product, rating=5).first()
        hidden.is_hidden = True
        hidden.save()
        self.assertEqual(self.row("리뷰 변경")["rating"], "4.0 (1)", "5점 리뷰를 숨긴 뒤")

    # 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다
    def test_r7_category_filter_list_also_fresh(self):
        cat = make_category("케이크", "cake", 1)
        main = make_store("본점")
        product = make_product("종류 목록 재고", cat, stocks=[(main, 2)])
        self.assertEqual(self.row("종류 목록 재고", "/products/?category=cake")["stock"], "2개")
        Stock.objects.filter(product=product).update(quantity=9)
        self.assertEqual(self.row("종류 목록 재고", "/products/?category=cake")["stock"], "9개")


class C1DetailRating(ListTestCase):
    # 상품 상세의 별점도 목록과 같게 보인다
    def test_c1_detail_rating_matches_list(self):
        cat = make_category("케이크", "cake", 1)
        cases = {
            "상세 4.25": (make_product("상세 4.25", cat, reviews=[4, 4, 5, 4, (1, True)]), "4.3 (4)"),
            "상세 리뷰 없음": (make_product("상세 리뷰 없음", cat), "리뷰 없음"),
            "상세 5.0": (make_product("상세 5.0", cat, reviews=[5]), "5.0 (1)"),
            "상세 4.14": (make_product("상세 4.14", cat, reviews=[5, 4, 4, 4, 4, 4, 4]), "4.1 (7)"),
        }
        for name, (product, expected) in cases.items():
            with self.subTest(product=name):
                self.assertEqual(self.detail_rating(product), expected, f"{name} 상세 별점")
                self.assertEqual(self.row(name)["rating"], expected, f"{name} 목록 별점")


class C2CategoryColumn(ListTestCase):
    # 상품 목록의 종류 칸에 그 상품의 종류 이름이 보인다
    def test_c2_category_name_shown_and_filter_keeps_only_that_category(self):
        cake = make_category("케이크", "cake", 1)
        bread = make_category("식빵", "bread", 2)
        make_product("종류 케이크 상품", cake)
        make_product("종류 식빵 상품", bread)
        self.assertEqual(self.row("종류 케이크 상품")["category"], "케이크")
        self.assertEqual(self.row("종류 식빵 상품")["category"], "식빵")
        self.assertEqual(names(self.rows("/products/?category=bread")), ["종류 식빵 상품"])
