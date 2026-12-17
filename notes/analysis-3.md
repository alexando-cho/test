# 문제 3 원인 분석 — 받으면 안 되는 픽업 예약이 들어온다

담당 서브에이전트의 분석을 메인 대화가 옮겨 적었다. 코드는 고치지 않았다. 앱은 실행하지 않고 코드를 따라갔다. 핵심 줄(`reservations/views.py:47-70` · `models.py:14`)은 메인 대화가 열어 확인했다.

## 길
- `bakery/urls.py:5`가 `reservations/`를 include → `reservations/urls.py:8`이 `new/`를 `views.reservation_new`로 잇는다.
- `reservation_new`: GET은 23~27줄(화면 + `status.daily_status()` 「예약 현황」 표). POST는 입력 해석 29~39줄 → 41~43줄에서 `now` · `pickup_at`(서울 aware) · `setting = store.pickup_setting` → 47~70줄 `if/elif` 체인(수량 47 → 날짜 범위 49 → 휴무 51 → 영업시간 58 → 2시간 60 → 한도 62~70) → 거절이면 72~75줄 `error` 렌더, 통과하면 78~84줄에서 예약 · 알림 저장 후 `done.html`.
- `PickupSetting.closed_weekday`(`models.py:14`)는 0=월 … 6=일이다. seed는 본점 0, 호두 깜빠뉴 한도 12다(`reservations/seeding.py`). `bakery/settings.py:59,61`은 `Asia/Seoul`, `USE_TZ=True`.
- `reservations/status.py:daily_status`는 표시 전용이다. 날짜별로 더하므로 「한도 초과」가 정확히 보인다.

## 원인 A — 휴무 요일 번호 체계 불일치 (`reservations/views.py:51`)
`int(pickup_date.strftime("%w")) == setting.closed_weekday`. `%w`는 일=0, 월=1 … 토=6이고 `closed_weekday`는 월=0 … 일=6이라 하루씩 밀린다. 거절 문구(52줄)의 `WEEKDAYS[setting.closed_weekday]`는 설정값 0에서 나오므로 항상 「월」이다.

| 입력(본점, `closed_weekday=0`) | 코드를 따라간 값 | 결과 |
|---|---|---|
| 월요일 11:00, 2개 | `%w`=1 ≠ 0 → 51줄 통과, 영업시간 · 2시간 · 한도 통과 | 저장, 「예약 완료」 — 사람이 본 것과 같다 |
| 일요일 11:00, 2개 | `%w`=0 == 0 → 52줄 | 「선택한 날(월요일)은 본점 휴무일입니다」 — 같다 |

## 원인 B — 하루 한도를 「같은 시각」으로 센다 (`reservations/views.py:65-68`)
`Reservation.objects.filter(store=store, product=product, pickup_at=pickup_at).aggregate(Sum("quantity"))`. `pickup_at=`은 날짜 + 시각이 완전히 같은 예약만 더한다. RP6은 「그날 하루」 합계다. 한도 조회(63~64줄, 호두 깜빠뉴 12)는 맞다.

| 입력 | 코드를 따라간 값 | 결과 |
|---|---|---|
| 같은 날 11:00에 10개 후 12:00에 3개 | 11:00 예약은 조건 불일치 → `already`=0, 0+3 ≤ 12 | 저장(규칙대로면 「남은 수량 2개」 거절) |
| 같은 날 11:00 10개 후 12:00 10개 | 둘째도 `already`=0 | 저장, 합계 20개, 「예약 현황」 표에 「한도 초과」(`status.py:27`) — 사람이 본 20개와 같다 |
| 11:00 10개 후 12:00 2개 · 다른 날 10개씩 | 합계 0 | 저장 — 규칙과 우연히 같다 |

CONTRACT-3 「재현」 표 5행 모두 코드 계산과 일치한다.

## 두 증상은 한 원인인가 → 서로 다른 원인
A는 휴무 비교(51줄, 비교하는 두 값의 요일 번호 체계가 다름), B는 한도 합계 필터(66줄, 비교 조건이 「같은 시각」)다. 위치 · 쓰는 데이터(`pickup_date`와 `closed_weekday` / `pickup_at`과 `Reservation`) · 규칙(RP1 / RP6)이 모두 달라 하나를 고쳐도 다른 하나는 그대로다. 같은 함수에 있을 뿐이다.

## 고칠 방법 비교
| 구분 | 방법 1(추천): `views.py` 두 줄 | 방법 2: 규칙 판단을 새 모듈로 뽑는다 |
|---|---|---|
| 내용 | 51줄 → `pickup_date.weekday() == setting.closed_weekday`, 66줄 → 같은 서울 날짜(`pickup_at__date=pickup_date` 또는 서울 하루 범위)로 합산 | `reservations/rules.py` 같은 새 파일에 휴무 · 한도 판단을 두고 views가 부른다 |
| 바꾸는 파일 | 1개 | 2개 이상 |
| 화면 값이 그대로일 가능성 | 높음(순서 · 문구 · 저장 코드를 건드리지 않음) | 옮기다 우선순위 · 문구가 바뀔 위험 |
| 규칙의 자리 | 지금과 같음(views의 if 체인) | 전용 모듈 |
| 위험 | 한도 필터의 서울 자정 경계 | 범위를 넘는 구조 변경 |

### 고칠 때 조심할 점
- 51줄만 고치면 문구(52줄)도 맞는다. 위치와 문구는 바꾸지 않는다(제약 1 · 3).
- 한도는 **서울 날짜** 기준이다. `pickup_at`은 UTC로 저장되어 08:00 서울 예약은 UTC로 전날이다(`status.py` 독스트링이 같은 이유). 08:00 서울 예약을 테스트에 넣어 경계를 확인한다.
- `store` · `product` 조건과 `already + quantity > daily_limit`(69줄), 「남은 수량」 문구(70줄)는 건드리지 않는다(10+3 거절 / 10+2 허용).

## 영향
수정은 `reservation_new`의 51줄과 66줄 두 곳이다. 이 함수를 쓰는 화면은 `/reservations/new/`의 POST뿐이다. 「예약 현황」 표(`status.py`)는 코드가 그대로이고 저장된 예약이 달라질 뿐이다. `PickupSetting`을 읽는 다른 곳은 `models.py:18`의 `label`과 `status.py:30`이며 수정 대상이 아니다.

## 확인하지 못한 것
- 앱 실행과 테스트는 하지 않았다(코드로 따라간 값).
- 추측: `pickup_at__date`가 sqlite에서 서울 날짜로 비교되는지 직접 확인하지 못했다. 걱정되면 서울 하루의 시작 · 끝 범위 필터가 대안이다.
- `harness/problems/p3_pickup.py`와 `reservations/tests/*`는 열어 보지 않았다.
