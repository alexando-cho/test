"""문제 3 픽업 예약 — 회귀 테스트(지킬 기능). 고치기 전후 모두 통과해야 한다.

기대값은 업무 규칙(docs/rules-3.md)으로 계산한 값이다. 번호(OK · RP2 · RP3)는 harness/CONTRACT-3.md 「지킬 기능」 표의 번호다.
지금 시각은 2026-12-01(화) 14:00 서울로 고정하고, 날짜는 월요일 · 일요일을 피한다.
"""

from django.test import TestCase

from catalog.tests.factories import make_category, make_product
from reservations.models import DailyCapacity
from reservations.tests.flow import frozen_now, make_pickup_store, product, reserve, saved_counts

NOW = "2026-12-01 14:00"
SLUG = "walnut-campagne"
DONE = "예약 완료"
CLOSING_MSG = "픽업 시각은 08:00~19:30 사이여야 합니다."
LEAD_MSG = "픽업은 지금부터 2시간 뒤부터 예약할 수 있습니다."
DAYS_MSG = "픽업은 오늘부터 7일 이내로만 예약할 수 있습니다."
QTY_MSG = "한 번에 1~10개까지 예약할 수 있습니다."
LIMIT_MSG = "선택한 날의 예약 가능 수량을 넘었습니다(남은 수량 2개)."


class PickupTestCase(TestCase):
    def setUp(self):
        make_product("호두 깜빠뉴", make_category("빵", "bread"), price=4350, slug=SLUG)
        self.store = make_pickup_store("본점", opens=8, closes=20, closed_weekday=0)


class OkAcceptAndSave(PickupTestCase):
    # 기능: 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 (OK) · F-PICKUP-001 · T-PICKUP-001-FUNC-001
    def test_ok_valid_reservation_saved(self):
        # Given: 본점(08:00~20:00, 월요일 휴무), 호두 깜빠뉴, 지금 12-01(화) 14:00
        with frozen_now(NOW):
            # When: 수요일 12-02 11:00에 2개를 예약한다
            result = reserve(self.client, self.store, SLUG, 2, "2026-12-02", "11:00")
        # Then: 예약 완료 문구, 예약 1건 · 알림 1건
        self.assertTrue(result["message"].startswith(DONE))
        self.assertEqual(saved_counts(), {"reservations": 1, "notifications": 1})


class Rp2BusinessHours(PickupTestCase):
    # 기능: 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 (RP2) · F-PICKUP-002 · T-PICKUP-002-FUNC-001
    def test_rp2_pickup_time_within_hours(self):
        # 정답 데이터셋 한 줄 = subTest 한 행 (시각, 안내 문구 또는 예약 완료)
        rows = [("19:30", DONE), ("19:31", CLOSING_MSG), ("08:00", DONE), ("07:59", CLOSING_MSG)]
        for pickup_time, expected in rows:
            with self.subTest(pickup_time=pickup_time):
                # Given: 지금 12-01(화) 14:00, 저장된 수를 센다
                before = saved_counts()
                with frozen_now(NOW):
                    # When: 수요일 12-02 그 시각에 2개를 예약한다
                    result = reserve(self.client, self.store, SLUG, 2, "2026-12-02", pickup_time)
                # Then: 받는 시각은 예약 완료(1건 늘고), 넘은 시각은 안내 문구(저장 없음)
                after = saved_counts()
                if expected == DONE:
                    self.assertTrue(result["message"].startswith(DONE))
                    self.assertEqual(after["reservations"], before["reservations"] + 1)
                else:
                    self.assertEqual(result["message"], expected)
                    self.assertEqual(after, before)


class Rp3LeadTime(PickupTestCase):
    # 기능: 픽업은 지금부터 2시간 뒤부터 받는다 (RP3) · F-PICKUP-003 · T-PICKUP-003-FUNC-001
    def test_rp3_pickup_two_hours_ahead(self):
        rows = [("16:00", DONE), ("15:59", LEAD_MSG)]
        for pickup_time, expected in rows:
            with self.subTest(pickup_time=pickup_time):
                # Given: 지금 12-01(화) 14:00, 저장된 수를 센다
                before = saved_counts()
                with frozen_now(NOW):
                    # When: 오늘 12-01 그 시각에 2개를 예약한다
                    result = reserve(self.client, self.store, SLUG, 2, "2026-12-01", pickup_time)
                # Then: 정확히 2시간 뒤는 예약 완료, 1분 앞은 안내 문구(저장 없음)
                after = saved_counts()
                if expected == DONE:
                    self.assertTrue(result["message"].startswith(DONE))
                    self.assertEqual(after["reservations"], before["reservations"] + 1)
                else:
                    self.assertEqual(result["message"], expected)
                    self.assertEqual(after, before)


class Rp4MaxDays(PickupTestCase):
    # 기능: 픽업 날짜는 오늘부터 7일 이내만 받는다 (RP4) · F-PICKUP-004 · T-PICKUP-004-FUNC-001
    def test_rp4_pickup_within_seven_days(self):
        rows = [("2026-12-08", DONE), ("2026-12-09", DAYS_MSG), ("2026-11-30", DAYS_MSG)]
        for pickup_date, expected in rows:
            with self.subTest(pickup_date=pickup_date):
                # Given: 지금 12-01(화) 14:00, 저장된 수를 센다
                before = saved_counts()
                with frozen_now(NOW):
                    # When: 그 날 11:00에 2개를 예약한다
                    result = reserve(self.client, self.store, SLUG, 2, pickup_date, "11:00")
                # Then: 7일째는 예약 완료(1건 늘고), 8일째 · 어제는 안내 문구(저장 없음)
                after = saved_counts()
                if expected == DONE:
                    self.assertTrue(result["message"].startswith(DONE))
                    self.assertEqual(after["reservations"], before["reservations"] + 1)
                else:
                    self.assertEqual(result["message"], expected)
                    self.assertEqual(after, before)


class Rp5Quantity(PickupTestCase):
    # 기능: 한 번에 1~10개만 받는다 (RP5) · F-PICKUP-005 · T-PICKUP-005-FUNC-001
    def test_rp5_quantity_one_to_ten(self):
        rows = [(1, DONE), (10, DONE), (11, QTY_MSG), (0, QTY_MSG)]
        for quantity, expected in rows:
            with self.subTest(quantity=quantity):
                # Given: 지금 12-01(화) 14:00, 저장된 수를 센다
                before = saved_counts()
                with frozen_now(NOW):
                    # When: 수요일 12-02 11:00에 이 수량을 예약한다
                    result = reserve(self.client, self.store, SLUG, quantity, "2026-12-02", "11:00")
                # Then: 1개 · 10개는 예약 완료(1건 늘고), 11개 · 0개는 안내 문구(저장 없음)
                after = saved_counts()
                if expected == DONE:
                    self.assertTrue(result["message"].startswith(DONE))
                    self.assertEqual(after["reservations"], before["reservations"] + 1)
                else:
                    self.assertEqual(result["message"], expected)
                    self.assertEqual(after, before)


class Rp6SameTimeLimit(PickupTestCase):
    # 기능: 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 (RP6) · F-PICKUP-006 · T-PICKUP-006-FUNC-001
    def test_rp6_same_time_over_limit_rejected(self):
        # Given: 하루 한도 12개, 12-02 12:00에 10개가 이미 있다
        DailyCapacity.objects.create(store=self.store, product=product(SLUG), daily_limit=12)
        with frozen_now(NOW):
            first = reserve(self.client, self.store, SLUG, 10, "2026-12-02", "12:00")
        self.assertTrue(first["message"].startswith(DONE))
        rows = [(3, LIMIT_MSG), (2, DONE)]  # 거절을 먼저 돌려 저장이 늘지 않게 한다
        for quantity, expected in rows:
            with self.subTest(quantity=quantity):
                before = saved_counts()
                with frozen_now(NOW):
                    # When: 같은 12:00에 이 수량을 예약한다
                    result = reserve(self.client, self.store, SLUG, quantity, "2026-12-02", "12:00")
                # Then: 딱 채우면 예약 완료(1건 늘고), 넘으면 「남은 수량 2개」 안내(저장 없음)
                after = saved_counts()
                if expected == DONE:
                    self.assertTrue(result["message"].startswith(DONE))
                    self.assertEqual(after["reservations"], before["reservations"] + 1)
                else:
                    self.assertEqual(result["message"], expected)
                    self.assertEqual(after, before)
