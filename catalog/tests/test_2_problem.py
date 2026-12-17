"""문제 2 회원가 — 재현 테스트. 고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다.

번호(C1 · G1 · G2)는 harness/CONTRACT-2.md 「재현 테스트」 표의 번호다.
"""

from django.test import TestCase, override_settings

from catalog.tests.factories import make_category, make_product
from catalog.tests.pricing_flow import screen_prices
from harness.problems.p2_member_price import follow_report, source_report


class PricingProblemTestCase(TestCase):
    def setUp(self):
        make_product("호두 깜빠뉴", make_category("빵", "bread"), price=4350, slug="walnut-campagne")


class C1CartMatchesDetail(PricingProblemTestCase):
    # 기능: 장바구니 단가도 상세 화면의 회원가와 같다 (C1) · F-PRICING-005 · T-PRICING-005-REG-001
    def test_c1_cart_unit_equals_detail_price(self):
        # Given: 골드 등급, 호두 깜빠뉴(4,350원) 2개
        # When: 상세 → 장바구니 → 주문을 따라 간다
        seen = screen_prices(self.client, "walnut-campagne", 2, "gold")
        # Then: 장바구니 단가 = 상세 회원가(3,910원), 장바구니 합계 = 주문 금액(7,820원)
        self.assertEqual((seen["detail"], seen["cart_unit"]), ("3,910원", "3,910원"))
        self.assertEqual((seen["cart_total"], seen["order_total"]), ("7,820원", "7,820원"))


class G1FollowSetting(PricingProblemTestCase):
    # 기능: 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 (G1) · F-PRICING-006 · T-PRICING-006-REG-001
    def test_g1_five_screens_follow_setting(self):
        # Given: 테스트 안에서만 할인율을 15%로 덮어쓴다
        with override_settings(MEMBER_DISCOUNT_RATES={"basic": 0, "gold": 15}):
            # When: 골드로 다섯 화면을 따라 간다
            report = follow_report(screen_prices(self.client, "walnut-campagne", 2, "gold"))
        # Then: 목록 · 상세 · 장바구니 · 주문 · 배너 모두 15% 값(3,690원 · 「골드 회원 15% 할인」)
        self.assertEqual({name: ok for name, (ok, _) in report.items()}, {name: True for name in report}, report)


class G2SingleSource(TestCase):
    # 기능: 할인율은 설정 한 곳에서만 읽고 화면 코드에 숫자를 적지 않는다 (G2) · F-PRICING-007 · T-PRICING-007-REG-001
    def test_g2_one_setting_read_no_hardcoding(self):
        # Given: 앱 코드(뷰 · 템플릿)
        # When: 설정 참조와 하드코딩 위치를 센다
        found = source_report()
        # Then: 설정 참조 1곳, 하드코딩 0곳
        self.assertEqual((len(found["setting_reads"]), found["literals"]), (1, []), found)
