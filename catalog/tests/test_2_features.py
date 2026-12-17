"""문제 2 회원가 — 회귀 테스트(지킬 기능). 고치기 전후 모두 통과해야 한다.

기대값은 업무 규칙(docs/rules-2.md)으로 계산한 값이다. 번호(P1 · P2 …)는 harness/CONTRACT-2.md 「지킬 기능」 표의 번호다.
"""

import re

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices, set_tier

BANNER_ID = 'id="member-banner"'
BANNER_SCREENS = [("홈", "/"), ("상품 목록", "/products/"), ("예약 화면", "/reservations/new/")]


class PricingTestCase(TestCase):
    def product(self, price, slug):
        return make_product("테스트 빵", make_category("빵", f"cat-{slug}"), price=price, slug=slug)


class P1BasicSeesListPrice(PricingTestCase):
    # 기능: 일반 등급에는 모든 화면에서 정가가 보인다 (P1) · F-PRICING-001 · T-PRICING-001-FUNC-001
    def test_p1_basic_sees_list_price(self):
        # Given: 정가 4,350원 상품, 정가 2,995원 상품
        self.product(4350, "p4350")
        self.product(2995, "p2995")
        for tier, price in [("basic", "4,350원"), ("gold", "3,910원")]:
            with self.subTest(tier=tier, slug="p4350"):
                # When: 등급을 고르고 목록 → 상세 → 장바구니 → 주문을 따라 간다
                seen = screen_prices(self.client, "p4350", 2, tier)
                # Then: 목록 · 상세 · 주문 단가가 그 등급의 가격이다
                self.assertEqual([seen["list"], seen["detail"], seen["order_unit"]], [price] * 3)
        with self.subTest(tier="basic", slug="p2995", quantity=3):
            seen = screen_prices(self.client, "p2995", 3, "basic")
            self.assertEqual((seen["cart_unit"], seen["cart_line"], seen["banner"]), ("2,995원", "8,985원", ""))


class P2GoldPrice(PricingTestCase):
    # 기능: 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 (P2) · F-PRICING-002 · T-PRICING-002-FUNC-001
    def test_p2_gold_price_floors_to_ten(self):
        # Given: 정가 4,350원(버릴 끝자리 있음) · 5,000원(없음)
        self.product(4350, "p4350")
        self.product(5000, "p5000")
        for slug, expected in [("p4350", "3,910원"), ("p5000", "4,500원")]:
            with self.subTest(slug=slug):
                # When: 골드 등급으로 다섯 곳을 따라 간다
                seen = screen_prices(self.client, slug, 1, "gold")
                # Then: 목록 · 상세 · 주문 단가가 규칙 값이다
                self.assertEqual([seen["list"], seen["detail"], seen["order_unit"]], [expected] * 3)


class P3LineAndTotal(PricingTestCase):
    # 기능: 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 (P3) · F-PRICING-003 · T-PRICING-003-FUNC-001
    def test_p3_line_total_and_order_total(self):
        # Given: 골드 등급, 회원가 3,910원 상품과 4,500원 상품
        self.product(4350, "p4350")
        self.product(5000, "p5000")
        with self.subTest(row="줄 금액"):
            # When: 3,910원 상품 2개를 주문한다
            seen = screen_prices(self.client, "p4350", 2, "gold")
            # Then: 줄 금액 7,820원
            self.assertEqual((seen["order_unit"], seen["order_total"]), ("3,910원", "7,820원"))
        with self.subTest(row="주문 금액"):
            # When: 3,910원 2개 + 4,500원 1개를 담아 주문한다
            self.client.post("/cart/clear/")
            self.client.post("/cart/add/p4350/", {"quantity": 2})
            self.client.post("/cart/add/p5000/", {"quantity": 1})
            page = self.client.post("/order/", follow=True).content.decode("utf-8")
            # Then: 주문 금액 12,320원
            total = re.search(r'id="order-total"[^>]*>(.*?)</', page, flags=re.S).group(1)
            self.assertEqual(total.strip(), "12,320원")


class P4Banner(PricingTestCase):
    # 기능: 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 (P4) · F-PRICING-004 · T-PRICING-004-FUNC-001
    def test_p4_banner_matches_rate(self):
        # Given: 할인율 10%(설정 그대로)
        for name, url in BANNER_SCREENS:
            with self.subTest(screen=name, tier="gold"):
                # When: 골드 등급으로 화면을 연다
                set_tier(self.client, "gold")
                response = self.client.get(url)
                # Then: 배너에 「골드 회원 10% 할인」이 보인다
                self.assertContains(response, "골드 회원 10% 할인")
            with self.subTest(screen=name, tier="basic"):
                # When: 일반 등급으로 화면을 연다
                set_tier(self.client, "basic")
                response = self.client.get(url)
                # Then: 배너가 없다
                self.assertNotContains(response, BANNER_ID)
