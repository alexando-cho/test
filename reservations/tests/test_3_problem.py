"""문제 3 픽업 예약 — 재현 테스트. 고치기 전에는 실패가 정상이고, 고친 뒤 통과해야 한다.

번호(C1 · C2)는 harness/CONTRACT-3.md 「재현 테스트」 표의 번호다. 지금 시각은 2026-12-01(화) 14:00 서울로 고정한다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, product, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"
DONE = "예약 완료"


class PickupProblemTestCase(TestCase):
    def setUp(self):
        make_product("호두 깜빠뉴", make_category("빵", "bread"), price=4350, slug=SLUG)
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)


class C1ClosedWeekday(PickupProblemTestCase):
    # 기능: 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 (C1) · F-PICKUP-008 · T-PICKUP-008-REG-001
    def test_c1_closed_day_rejected_other_day_accepted(self):
        # 월요일은 거절(저장 0건), 일요일은 예약 완료(저장 1건)
        rows = [("2026-12-07", "선택한 날(월요일)은 본점 휴무일입니다.", 0), ("2026-12-06", DONE, 1)]
        for pickup_date, expected, reservations in rows:
            with self.subTest(pickup_date=pickup_date):
                # Given: 본점(월요일 휴무), 지금 12-01(화) 14:00
                with frozen_now(NOW):
                    # When: 그 날 11:00에 2개를 예약한다
                    result = reserve(self.client, self.store, SLUG, 2, pickup_date, "11:00")
                # Then: 안내 문구 또는 예약 완료, 저장된 예약 수
                self.assertTrue(result["message"].startswith(expected))
                self.assertEqual(saved_counts()["reservations"], reservations)


class C2DailyTotal(PickupProblemTestCase):
    # 기능: 하루 한도는 시각이 달라도 그날 합계로 센다 (C2) · F-PICKUP-009 · T-PICKUP-009-REG-001
    def test_c2_daily_limit_counts_whole_day(self):
        # Given: 호두 깜빠뉴 본점 하루 한도 12개, 12-02 11:00에 10개가 이미 있다
        DailyCapacity.objects.create(store=self.store, product=product(SLUG), daily_limit=12)
        with frozen_now(NOW):
            first = reserve(self.client, self.store, SLUG, 10, "2026-12-02", "11:00")
        self.assertTrue(first["message"].startswith(DONE))
        rows = [(3, "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."), (2, DONE)]
        for quantity, expected in rows:
            with self.subTest(quantity=quantity):
                with frozen_now(NOW):
                    # When: 같은 날 12:00에 이 수량을 예약한다
                    result = reserve(self.client, self.store, SLUG, quantity, "2026-12-02", "12:00")
                # Then: 넘으면 「남은 수량 2개」 안내, 딱 채우면 예약 완료
                self.assertTrue(result["message"].startswith(expected))
        # 거절은 저장하지 않으므로 예약은 10개 건 + 2개 건 = 2건
        self.assertEqual(saved_counts()["reservations"], 2)
