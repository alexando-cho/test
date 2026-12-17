# 문제 2 원인 분석 — 골드 회원 금액이 화면마다 다르다

담당 서브에이전트의 분석을 메인 대화가 옮겨 적었다. 코드는 고치지 않았다. 파일:줄은 메인 대화가 `shop_views.py:15-19,66-72,90-94` · `member.py:14-18` · `header_extra.html:11`을 열어 확인했다.

## 길
| 화면 | URL → 뷰 | 금액을 만드는 곳 | 계산식 |
|---|---|---|---|
| 상세 | `catalog/urls.py:11` → `shop_views.product_detail` | `catalog/shop_views.py:17-19` | 설정을 읽고 `정가×(100−rate)//100`, 10원 미만 버림. 템플릿 `product_detail.html:9`는 값을 찍기만 한다 |
| 목록 | `catalog/urls.py:10` → `views.product_list` | `catalog/templatetags/member.py:14-18` | 상세와 같은 정수 식. 쓰는 곳 `product_list.html:22` |
| 장바구니 | `catalog/urls.py:13` → `shop_views.cart_view` | `shop_views.py:68-72` | 골드면 `int(Decimal(price*0.9).quantize(Decimal("1E1"), ROUND_HALF_UP))`. 설정을 읽지 않고 **반올림** |
| 주문 | `catalog/urls.py:15` `order_create` | `shop_views.py:91-94` | `int(price*0.9)//10*10`. 설정을 읽지 않는다. 값은 `OrderLine`에 저장되고 `order_complete`가 그대로 보여 준다 |
| 헤더 배너 | `base.html` → `partials/header_extra.html` | `header_extra.html:11` | 「골드 회원 10% 할인」을 글자로 적었다 |
| 설정 | `bakery/settings.py:69` | `MEMBER_DISCOUNT_RATES = {"basic": 0, "gold": 10}` | 읽는 곳은 `shop_views.py:17`과 `member.py:16` 두 곳뿐 |

`won` 필터(`bakery_format.py:26-30`)는 값만 찍고 계산에 관여하지 않는다.

## 원인
같은 회원가 계산이 네 곳에 따로 적혀 있다(상세 · 목록의 정수 식, 장바구니의 반올림 식, 주문의 float 버림 식). 배너 문구는 숫자까지 직접 적혀 있다.

정가 4,350원 · 할인율 10%로 사람이 본 두 금액을 재현했다.
- 상세 · 목록: `4350*90//100 = 3915`, `3915 − 3915%10 = 3,910원` (`shop_views.py:18-19`)
- 장바구니: `4350*0.9 = 3915.0`(실행해 확인), 일의 자리 5를 HALF_UP 반올림 → **3,920원**, 2개 7,840원 (`shop_views.py:70`)
- 주문: `int(3915.0)//10*10 = 3,910원`, 2개 7,820원 (`shop_views.py:92`) — 요청서의 「주문하고 나니 7,820원」과 같다
- CONTRACT-2 「재현」 표의 측정값(목록 3,910 · 상세 3,910 · 장바구니 3,920/7,840 · 주문 7,820 · 배너 10%)과 모두 일치한다.

후보에서 뺀 것: 세션 등급 문제(목록 · 상세 · 주문은 같은 세션으로 맞고 장바구니만 틀림), `won` 필터(네 화면 공통, 값만 찍음).

## 할인율을 15%로 바꾸려면 고칠 곳: 4곳 (설정 1 + 코드 3)
검색: `grep -rnE "MEMBER_DISCOUNT|0\.9|10%|\* *10|round|floor"`(py · html, tests · migrations · seeding · diagnostics 제외), `grep -rn "member_price\|member_tier\|MEMBER"`.

| # | 파일:줄 | 무엇 | 15%를 따라가나 |
|---|---|---|---|
| 1 | `bakery/settings.py:69` | 설정 `"gold": 10` | 바꾸는 자리(제약 3) |
| 2 | `catalog/shop_views.py:70` | 장바구니 `price*0.9` | 따라가지 않는다 |
| 3 | `catalog/shop_views.py:92` | 주문 `price*0.9` | 따라가지 않는다 |
| 4 | `templates/partials/header_extra.html:11` | 배너 `10%` | 따라가지 않는다 |

상세 · 목록의 식(`shop_views.py:17-19`, `member.py:16-18`)은 설정을 읽어 따라가므로 세지 않았다. 15%로만 바꾸면 목록 · 상세만 3,690원이 되어 화면이 더 어긋난다. 제약 1 위반이다.

## 고칠 방법 비교
| 구분 | 방법 A: 새 `catalog/pricing.py`에 규칙을 모으고 모두 거기서 읽는다 | 방법 B(추천): `templatetags/member.py`를 규칙의 유일한 자리로 삼는다 |
|---|---|---|
| 바꾸는 파일 | 5개(`pricing.py` 새 파일 · `shop_views.py` · `member.py` · `context_processors.py` · `header_extra.html`) | 3개(`shop_views.py` · `member.py` · `header_extra.html`) |
| 방법 | 상세 · 장바구니 · 주문 · 필터가 같은 함수를 부르고 배너는 컨텍스트로 할인율을 받는다 | `member.py`에 `member_rate(tier)`(설정을 읽는 유일한 곳)를 두고 `shop_views`가 기존 `member_price`를 부른다. 배너는 `member_rate` 태그로 「골드 회원 N% 할인」을 만든다 |
| 화면 값이 그대로일 가능성 | 높음 | 높음(장바구니만 3,920 → 3,910으로 바뀜, 이게 수정 목적) |
| 규칙의 자리 | 전용 모듈이라 가장 깔끔 | 뷰가 템플릿 필터 모듈을 가져다 쓰는 구조라 어색 |
| 위험 | 파일 5개, 공용 `header_extra.html` · `context_processors.py` 변경 | 공용 `header_extra.html` 변경, 태그 모듈이 모든 화면에서 로드됨 |
| G2(설정 참조 1곳 · 하드코딩 0곳) | 충족 가능 | 충족 가능 |

바꾸는 파일이 적은 B를 추천한다.

### 고칠 때 조심할 점
1. float이 아니라 정수 식 `price*(100-rate)//100`에서 `−(값%10)`을 쓴다. 규칙은 10원 미만 **버림**이다(`docs/rules-2.md`).
2. 설정을 읽는 곳을 `member_rate` 하나로 줄인다(G2).
3. 배너는 `10%` 글자가 아니라 설정값으로 만든다. 한 자리 정수를 가정하지 않는다.
4. `settings.py:69`의 gold 값은 바꾸지 않는다(제약 3).
5. 일반 등급(rate 0)은 정가 그대로다(P1).
6. 방법 B에서 `header_extra.html`이 `{% load member %}`를 하면 `member` 태그를 모든 화면이 쓰게 된다. 수정 뒤 `notes/FEATURE_MAP.md`의 템플릿 태그 안내를 고쳐 적는다.

## 영향
바꾸는 코드는 상세 · 목록 · 장바구니 · 주문과 배너뿐이다. 목록과 주문 완료(`order_complete`는 저장된 값을 보여 준다)는 값이 그대로여야 한다. `header_extra.html`은 `base.html`을 쓰는 모든 화면(홈 · 예약 화면 포함)에서 그려진다.

## 확인하지 못한 것
- 추측: 다른 정가에서 `price*0.9`(float)가 `x.9999…`로 내려 1단위를 잃는지는 읽지 못했다. 4,350원에서는 정확히 3915.0이다.
- 추측: 뷰가 `templatetags.member`를 가져다 써도 Django가 문제없이 로드하는지는 실행하지 않았다(일반 파이썬 임포트라 문제없을 것으로 본다).
- `check.py 2` 등 검사 명령은 이 분석에서 돌리지 않았다.
