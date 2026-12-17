"""ID 검사(reservations 쪽): 매핑의 PICKUP 기능과 reservations 테스트 주석이 어긋나지 않는다. 지금은 해당 행이 없어 통과한다."""

from django.test import SimpleTestCase

from catalog.tests import ids


class ReservationsIdTests(SimpleTestCase):
    # 검사: 매핑의 PICKUP 테스트와 reservations 테스트 주석이 어긋나지 않는다
    def test_reservations_mapping_matches_tests(self):
        errors = ids.mismatch_errors(ids.parse_map(ids.read_map()), ids.read_tests("reservations"), "reservations")
        self.assertEqual(errors, [])
