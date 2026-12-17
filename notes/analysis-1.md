# 문제 1 상품 목록 — 원인 분석 (코드는 고치지 않았다)

근거: `docs/request-1.md` · `docs/rules-1.md` · `notes/problems.md` · `harness/CONTRACT-1.md` 「재현」 · 직접 읽은 코드.

## 1. 요청이 지나가는 길

| 순서 | 위치 | 하는 일 |
|---|---|---|
| 주소 | `bakery/urls.py:5` → `catalog/urls.py:9` | `/products/`를 `views.product_list`로 보낸다 |
| 뷰 | `catalog/views.py:27-40` | 판매 중 상품(R1)을 종류 순서 · 이름순(R2)으로 가져와 템플릿에 넘긴다. `select_related` · `prefetch_related` 없음. `?category=`이면 `get_object_or_404`(1번) |
| 뷰 | `catalog/views.py:9-13` | 종류 필터용 `category_nav()` — `annotate`로 쿼리 1번 (상품 수와 무관) |
| 공통 | `catalog/context_processors.py:8-14` | 세션 값만 읽는다. 쿼리 없음(세션 쿠키가 없을 때; 측정 클라이언트는 쿠키 없음) |
| 템플릿 | `templates/catalog/product_list.html:17-31` | 상품마다 한 줄. 줄 안에서 아래 속성을 부른다 |
| 모델 | `catalog/models.py:52-71` | 속성 3개가 호출될 때마다 DB를 부른다 |

## 2. 왜 느린가 — 상품 한 줄마다 쿼리 5번

| 템플릿 위치 | 코드 | 쿼리 |
|---|---|---|
| `product_list.html:20` | `product.category.name` — 뷰가 `category`를 미리 가져오지 않아 줄마다 종류를 다시 읽는다 | 1 |
| `product_list.html:23` → `models.py:54` | `ingredient_names` — `self.ingredients.order_by("name")`는 미리 가져온 값을 못 쓰고 줄마다 조회한다 | 1 |
| `product_list.html:24` → `models.py:62` | `stock_total` — `self.stocks.filter(store__is_open=True).aggregate(...)` | 1 (`{% with %}`로 한 번만 부름) |
| `product_list.html:27` ×2 → `models.py:68` | `rating_summary` — `if`에서 한 번, 출력에서 한 번 부른다. 부를 때마다 집계 쿼리 | 2 |
| 합계 | | **5 / 상품** |

고정 쿼리: 상품 목록 1 + `category_nav` 1 = 2 (`?category=`이면 `get_object_or_404` 1 더해 3).
세 화면을 계산하면 측정값과 같다.

| 화면 | 코드에서 읽은 계산 | 잰 쿼리 수 (`harness/CONTRACT-1.md` 재현 표) | 일치 |
|---|---|---|---|
| 케이크 | 20 × 5 + 3 = 103 | 103개 | 맞음 |
| 식빵·하드빵 | 120 × 5 + 3 = 603 | 603개 | 맞음 |
| 전체 | 600 × 5 + 2 = 3,002 | 3,002개 | 맞음 |

→ 원인: **상품마다 지연 조회(N+1)**. 시간도 같은 이유로 상품 수에 비례해 늘어난다(20개 20ms → 600개 590ms).

## 3. 어떻게 고칠까 — 두 방법 비교

고치는 조건: 보이는 값은 R1~R7 그대로, 페이지를 나누지 않는다(제약 1), 화면 결과를 저장해 두지 않는다(제약 2).

| | 방법 A: 미리 가져오기 + 모델 속성이 미리 가져온 값을 쓴다 | 방법 B: 뷰에서 DB 집계(`annotate`)로 값을 같이 계산한다 |
|---|---|---|
| 하는 일 | 뷰에서 `select_related("category")` · `prefetch_related`(재료 이름순 · 재고+매장 · 리뷰). 속성은 `.all()`로 미리 가져온 것을 읽어 같은 규칙으로 파이썬에서 계산 | 뷰에서 재고 합 · 별점 합 · 리뷰 수를 `annotate`(서브쿼리)로 붙이고, 템플릿이 그 값을 쓴다 |
| 바꾸는 파일 | `catalog/views.py` · `catalog/models.py` (2개). 템플릿은 그대로 | `catalog/views.py` · `templates/catalog/product_list.html` + 표시 형식(「외 N개」 · 반올림 R5)을 만들 템플릿 필터 파일 (3개 이상) |
| 쿼리 수(전체 화면) | 약 6개(상품 + 재료 + 재고 + 매장 + 리뷰 + 종류 필터), 상품 수와 무관 | 약 3~4개 |
| 규칙 계산의 자리 | 모델 한 곳 그대로(상세 화면과 같은 코드) | 모델 속성과 필터 두 곳에 같은 규칙이 생긴다(둘이 어긋날 위험) |
| 위험 | 상세 화면도 같은 속성을 쓴다 → 미리 가져오지 않은 곳에서도 같은 값이 나와야 한다. 반올림은 `ROUND_HALF_UP` Decimal 그대로 | 재고와 리뷰를 한 번에 `annotate`(JOIN)하면 행이 곱해져 합이 부풀려진다 → 서브쿼리 필수. 템플릿 변경이 커서 회원가 칸(요청 2)과 닿는다 |

**추천: 방법 A.** 이유: 바꾸는 파일이 적고(2개) 템플릿 · 표시 형식 · 반올림 규칙을 건드리지 않아 화면 값이 그대로일 가능성이 가장 높다. 규칙 계산이 모델 한 곳에 남는다.
고칠 때 주의(수정 단계에서 확인):
- 재고: 휴업 매장을 빼려면 `stocks`와 `store`를 함께 가져와 `store.is_open`으로 거른다(R4). 재고 0이면 「품절」은 템플릿이 그대로 처리한다.
- 별점: 숨김 리뷰를 뺀 평균과 개수(R5). 반올림은 지금처럼 `Decimal` + `ROUND_HALF_UP`(`round()` 쓰지 않는다).
- 재료: 이름순은 `Prefetch(queryset=...order_by("name"))`로 DB 정렬을 유지한다(R3).
- 미리 가져오지 않은 호출(상품 상세)에서도 지금과 같은 값이 나오게 한다. 상세 별점이 달라지면 안 된다.
- 매 요청마다 새로 읽으므로 R7 · 제약 2를 지킨다(캐시 없음).

## 4. 어디까지 영향이 가나

수정 파일: `catalog/models.py` · `catalog/views.py`

바꿀 코드를 쓰는 곳 (검색: `ingredient_names|stock_total|rating_summary|category_nav|Product.objects|product_list.html`)

| 바꿀 코드 | 쓰는 곳 | 영향을 받는 화면 · 기능 |
|---|---|---|
| `views.product_list` | `catalog/urls.py:9` 한 곳. 링크: `home.html` 종류 필터, 목록의 종류 필터, 상세의 「← 목록」 | 상품 목록(전체 · 종류별)의 행 목록 · 순서 · 종류 칸 |
| `Product.ingredient_names` | `product_list.html:23` 한 곳 | 목록의 주요 재료 칸 (R3) |
| `Product.stock_total` | `product_list.html:24` 한 곳 | 목록의 재고 칸 · 품절 표시 (R4) |
| `Product.rating_summary` | `product_list.html:27` · **`product_detail.html:21`** | 목록의 별점 칸 (R5) **과 상품 상세의 리뷰 제목 옆 별점(새 기능)** |

- **함께 영향받는 화면: 상품 상세 `/products/<slug>/`** — `rating_summary`를 같이 쓴다(`catalog/shop_views.py:14-26`이 렌더).
- 같은 템플릿을 쓰지만 이번에 바꾸지 않는 것: 회원가 칸(`product_list.html:14,22`, `catalog/templatetags/member.py`) — 요청 2. 홈(`views.home`) · `category_nav` · 장바구니 · 주문 · 픽업 예약(`reservations/views.py:21`은 `Product`를 읽지만 위 속성 셋을 쓰지 않는다 — 검색으로 확인).
- 이번 수정으로 깨지기 쉬운 값(★ 후보): R3 · R4 · R5 · R7, 그리고 R1 · R2 · R6(행을 만드는 뷰가 바뀐다).

### 지킬 기능 후보

| 후보 | `notes/keep-1.md`에 있나 |
|---|---|
| R1 판매 중인 상품만 | 없음(예시 한 줄만 있다) — 추가 필요 |
| R2 종류 순서 · 이름 가나다순 | 없음 — 추가 필요 |
| ★ R3 재료 3개까지 + 「외 N개」 (3개와 4개 경계) | 없음 — 추가 필요 |
| ★ R4 영업 매장만 더하고 0이면 품절 | 예시로 있음(0개 · 1개) — 휴업 매장 제외 · 영업 매장 합산 데이터를 더해야 한다 |
| ★ R5 숨김 리뷰 뺀 평균 · 리뷰 수, 4.25→4.3, 없으면 「리뷰 없음」 | 없음 — 추가 필요 |
| R6 상품명 링크 | 없음 — 추가 필요 |
| ★ R7 재고 · 리뷰를 바꾸면 다음 요청에 바로 | 없음 — 추가 필요 |
| ★ **상품 상세 화면의 별점** | **없음(새 기능)** — 이 수정으로 영향받으므로 테스트로 지켜야 한다 |
| 종류 칸 · 종류 필터 개수 | 업무 규칙에 번호가 없음. 종류 칸은 `select_related`가 바뀌는 곳이라 확인 권장 |

테스트 규모(`G1`): 상품 5개와 25개에서 쿼리 수가 같고 8개 이하 — 방법 A는 약 6개라 기준 안.

## 5. 이 분석이 확인하지 못한 것 (추측)

- 방법 A의 약 6개는 코드 구조로 센 추측이다. 고친 뒤 `check.py 1 --label after`로 확인한다.
- 시드 데이터의 재료 · 매장 · 리뷰 분포에 따라 미리 가져오는 데이터 양이 달라진다(전체 화면 리뷰 약 2천 개, 재고 약 2.8천 개 — 크지 않다).
