# 기능 · 코드 · 테스트 매핑

- 읽는 법(선별): 바뀐 파일을 아래 표의 「코드」 칸에서 찾아, 그 행 기능의 테스트(`manage.py test <라벨>`)만 먼저 돌린다. 파일이 표에 없거나 「공용」 표에 있으면 전부 돌린다. 끝에는 늘 `check.py all`을 돌린다.
- 「공용」 = 모든 화면이 실행하는 파일이다. 바꾸면 어느 기능이든 영향을 받으므로 선별하지 않고 전부 돌린다.
- 쓰는 사람은 메인 대화다(담당 서브에이전트는 쓰지 않고 보고만 한다). 수정이 생길 때마다 바뀐 파일을 고쳐 적는다. ID 형식과 중복은 `catalog/tests/test_2_ids.py`가 검사한다.
- 문제 1 테스트 파일은 baseline-1로 잠겨 있어 주석에 ID가 없다. 문제 1의 T-ID는 이 표에만 있다.

## 기능

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-CATALOG-001 | 판매 중인 상품만 목록에 보인다 | `catalog/views.py:product_list`<br>`templates/catalog/product_list.html`<br>`catalog/urls.py` | T-CATALOG-001-FUNC-001 → test_r1_inactive_not_listed<br>T-CATALOG-001-FUNC-002 → test_r1_inactive_not_listed_in_category_filter | R1 |
| F-CATALOG-002 | 종류 순서대로, 같은 종류 안에서는 상품명 가나다순으로 나열한다 | `catalog/views.py:product_list`<br>`templates/catalog/product_list.html` | T-CATALOG-002-FUNC-001 → test_r2_category_order_then_name | R2 |
| F-CATALOG-003 | 주요 재료는 가나다순 3개까지 보이고, 더 있으면 「외 N개」로 줄인다 | `catalog/models.py:Product.ingredient_names`<br>`templates/catalog/product_list.html` | T-CATALOG-003-FUNC-001 → test_r3_three_ingredients_all_shown<br>T-CATALOG-003-FUNC-002 → test_r3_four_ingredients_one_more<br>T-CATALOG-003-FUNC-003 → test_r3_five_ingredients_two_more_sorted<br>T-CATALOG-003-FUNC-004 → test_r3_ingredients_sorted_by_name_not_by_registration | R3 |
| F-CATALOG-004 | 재고는 영업 중인 매장만 더하고, 0이면 「품절」로 보인다 | `catalog/models.py:Product.stock_total`<br>`templates/catalog/product_list.html`<br>`catalog/views.py:product_list` | T-CATALOG-004-FUNC-001 → test_r4_sum_of_open_stores_only<br>T-CATALOG-004-FUNC-002 → test_r4_sum_not_inflated_by_other_rows<br>T-CATALOG-004-FUNC-003 → test_r4_only_closed_store_has_stock_is_soldout<br>T-CATALOG-004-FUNC-004 → test_r4_open_zero_closed_five_is_soldout<br>T-CATALOG-004-FUNC-005 → test_r4_boundary_one_vs_zero | R4 |
| F-CATALOG-005 | 별점은 숨김 리뷰를 뺀 평균과 리뷰 수로 보이고, 없으면 「리뷰 없음」이다 | `catalog/models.py:Product.rating_summary`<br>`templates/catalog/product_list.html`<br>`catalog/views.py:product_list` | T-CATALOG-005-FUNC-001 → test_r5_hidden_review_excluded_and_half_up<br>T-CATALOG-005-FUNC-002 → test_r5_rounds_down_below_half<br>T-CATALOG-005-FUNC-003 → test_r5_no_review<br>T-CATALOG-005-FUNC-004 → test_r5_only_hidden_reviews_is_no_review<br>T-CATALOG-005-FUNC-005 → test_r5_single_review_shows_one_decimal | R5 |
| F-CATALOG-006 | 상품명을 누르면 그 상품의 상세 화면으로 간다 | `catalog/views.py:product_list`<br>`templates/catalog/product_list.html` | T-CATALOG-006-FUNC-001 → test_r6_name_links_to_detail | R6 |
| F-CATALOG-007 | 재고 · 리뷰를 바꾸면 다음 요청에 바로 보인다 | `catalog/views.py:product_list`<br>`catalog/models.py:Product.stock_total`<br>`catalog/models.py:Product.rating_summary` | T-CATALOG-007-FUNC-001 → test_r7_stock_change_visible_on_next_request<br>T-CATALOG-007-FUNC-002 → test_r7_review_change_visible_on_next_request<br>T-CATALOG-007-FUNC-003 → test_r7_category_filter_list_also_fresh | R7 |
| F-CATALOG-008 | 상품 상세의 별점도 목록과 같게 보인다 | `catalog/shop_views.py:product_detail`<br>`catalog/models.py:Product.rating_summary`<br>`templates/catalog/product_detail.html` | T-CATALOG-008-FUNC-001 → test_c1_detail_rating_matches_list | C1 |
| F-CATALOG-009 | 상품 목록의 종류 칸에 그 상품의 종류 이름이 보인다 | `catalog/views.py:product_list`<br>`templates/catalog/product_list.html` | T-CATALOG-009-FUNC-001 → test_c2_category_name_shown_and_filter_keeps_only_that_category | C2 |
| F-CATALOG-010 | 목록을 여는 쿼리 수가 상품 수와 무관하다 | `catalog/views.py:product_list`<br>`catalog/models.py:Product.ingredient_names`<br>`catalog/models.py:Product.stock_total`<br>`catalog/models.py:Product.rating_summary` | T-CATALOG-010-REG-001 → test_g1_query_count_does_not_grow_with_products | G1 |

## 문제 2 기능 (2단계 분석에서 채움 — 테스트 칸은 3단계에 채운다)

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PRICING-001 | 일반 등급에는 모든 화면에서 정가가 보인다 | `catalog/templatetags/member.py:member_price`<br>`catalog/shop_views.py:product_detail`<br>`catalog/shop_views.py:cart_view`<br>`catalog/shop_views.py:order_create`<br>`templates/catalog/product_list.html` | T-PRICING-001-FUNC-001 → test_p1_basic_sees_list_price | P1 |
| F-PRICING-002 | 골드 회원가는 정가에서 할인율만큼 깎고 10원 미만을 버린 값이다 | `catalog/templatetags/member.py:member_price`<br>`catalog/shop_views.py:product_detail`<br>`catalog/shop_views.py:cart_view`<br>`catalog/shop_views.py:order_create`<br>`templates/catalog/product_list.html`<br>`templates/catalog/product_detail.html`<br>`templates/catalog/cart.html`<br>`templates/catalog/order_complete.html` | T-PRICING-002-FUNC-001 → test_p2_gold_price_floors_to_ten | P2 |
| F-PRICING-003 | 줄 금액은 단가 × 수량이고, 합계는 줄 금액을 더한 값이다 | `catalog/shop_views.py:cart_view`<br>`catalog/shop_views.py:order_create`<br>`catalog/shop_views.py:order_complete`<br>`templates/catalog/cart.html`<br>`templates/catalog/order_complete.html` | T-PRICING-003-FUNC-001 → test_p3_line_total_and_order_total | P3 |
| F-PRICING-004 | 헤더 배너의 할인율은 실제로 적용하는 할인율과 같다 | `templates/partials/header_extra.html`<br>`catalog/templatetags/member.py:member_rate`<br>`catalog/context_processors.py:member`<br>`templates/reservations/new.html`(배너가 그려지는 예약 화면)<br>`templates/reservations/done.html`(배너가 그려지는 예약 완료 화면) | T-PRICING-004-FUNC-001 → test_p4_banner_matches_rate | P4 |
| F-PRICING-005 | 장바구니 단가도 상세 화면의 회원가와 같다 | `catalog/shop_views.py:cart_view`<br>`catalog/shop_views.py:product_detail`<br>`catalog/shop_views.py:order_create` | T-PRICING-005-REG-001 → test_c1_cart_unit_equals_detail_price | C1 |
| F-PRICING-006 | 할인율 설정만 바꾸면 다섯 화면이 모두 따라간다 | `bakery/settings.py`(값만 읽음)<br>`catalog/templatetags/member.py:member_price`<br>`catalog/shop_views.py:product_detail`<br>`catalog/shop_views.py:cart_view`<br>`catalog/shop_views.py:order_create`<br>`templates/partials/header_extra.html` | T-PRICING-006-REG-001 → test_g1_five_screens_follow_setting | G1 |
| F-PRICING-007 | 할인율은 설정 한 곳에서만 읽고 화면 코드에 숫자를 적지 않는다 | `catalog/templatetags/member.py:member_rate`<br>`catalog/shop_views.py`<br>`templates/partials/header_extra.html` | T-PRICING-007-REG-001 → test_g2_one_setting_read_no_hardcoding | G2 |

- 문제 2 수정 파일 3개 중 `templates/partials/header_extra.html`은 아래 「공용」이라 고치면 전부 돌린다(문제 2 수정 때 실제로 `manage.py test` 전체를 돌렸다).

## 문제 3 기능 (2단계 분석에서 채움 — 테스트 칸은 3단계에 채운다)

| 기능 ID | 기능 | 코드(파일:함수) | 테스트(ID → 이름) | 검증 기준 번호 |
|---|---|---|---|---|
| F-PICKUP-001 | 규칙을 모두 지킨 예약은 받고, 예약 1건과 매장 알림 1건을 저장한다 | `reservations/views.py:reservation_new`<br>`reservations/models.py:Reservation`<br>`reservations/models.py:Notification`<br>`templates/reservations/done.html` | T-PICKUP-001-FUNC-001 → test_ok_valid_reservation_saved | OK |
| F-PICKUP-002 | 픽업 시각은 영업시간 안, 마감 30분 전까지만 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-002-FUNC-001 → test_rp2_pickup_time_within_hours | RP2 |
| F-PICKUP-003 | 픽업은 지금부터 2시간 뒤부터 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-003-FUNC-001 → test_rp3_pickup_two_hours_ahead | RP3 |
| F-PICKUP-004 | 픽업 날짜는 오늘부터 7일 이내만 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-004-FUNC-001 → test_rp4_pickup_within_seven_days | RP4 |
| F-PICKUP-005 | 한 번에 1~10개만 받는다 | `reservations/views.py:reservation_new` | T-PICKUP-005-FUNC-001 → test_rp5_quantity_one_to_ten | RP5 |
| F-PICKUP-006 | 같은 시각에 몰린 예약이 하루 한도를 넘으면 남은 수량을 안내하고 거절한다 | `reservations/views.py:reservation_new`<br>`reservations/models.py:DailyCapacity` | T-PICKUP-006-FUNC-001 → test_rp6_same_time_over_limit_rejected | RP6 |
| F-PICKUP-007 | 여러 규칙을 함께 어기면 우선순위가 가장 높은 안내 하나만 보인다 | `reservations/views.py:reservation_new` |  | PRIO |
| F-PICKUP-008 | 휴무 요일에는 거절하고, 휴무가 아닌 요일에는 받는다 | `reservations/views.py:reservation_new`<br>`reservations/models.py:PickupSetting` | T-PICKUP-008-REG-001 → test_c1_closed_day_rejected_other_day_accepted | C1 |
| F-PICKUP-009 | 하루 한도는 시각이 달라도 그날 합계로 센다 | `reservations/views.py:reservation_new`<br>`reservations/models.py:DailyCapacity`<br>`reservations/models.py:Reservation` | T-PICKUP-009-REG-001 → test_c2_daily_limit_counts_whole_day | C2 |

## 공용 (모든 화면이 실행한다 — 바뀌면 전부 돌린다)

| 공용 | 파일 |
|---|---|
| 공용 | `templates/base.html` |
| 공용 | `templates/partials/header_extra.html` |
| 공용 | `templates/partials/nav_extra.html` |
| 공용 | `catalog/context_processors.py:member` |
| 공용 | `bakery/settings.py` |
| 공용 | `bakery/urls.py` |
| 공용 | `bakery/diagnostics.py` |
| 공용 | `catalog/templatetags/member.py:member_rate` · `member_price` |

- 문제 2 수정으로 `catalog/templatetags/member.py`는 공용 `header_extra.html`이 `{% load member %}`로 불러 모든 화면이 실행한다. 그래서 위 「공용」 표에 더했다(`member_rate` · `member_price`).
- `catalog/templatetags/bakery_format.py`는 화면마다 `{% load %}`가 달라(목록 · 상세 · 장바구니 · 주문 완료) 모든 화면이 쓰지 않는다. 공용이 아니라 쓰는 화면의 기능 행에 넣는다.
