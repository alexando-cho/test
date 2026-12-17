"""회원 등급의 할인율과 회원가를 정하는 한 곳. 뷰와 템플릿이 모두 여기서 읽는다.

    {% load member %}
    {{ product.price|member_price:member_tier|won }}
    골드 회원 {% member_rate member_tier %}% 할인
"""

from django import template
from django.conf import settings

register = template.Library()


@register.simple_tag
def member_rate(tier):
    """회원 등급의 할인율(%)을 운영 설정에서 읽는다. 할인율을 읽는 유일한 곳이다."""
    return settings.MEMBER_DISCOUNT_RATES[tier]


@register.filter
def member_price(price, tier):
    """정가와 회원 등급으로 회원가(원)를 계산한다. 화면 · 장바구니 · 주문이 모두 이 값을 쓴다."""
    rate = member_rate(tier)
    discounted = price * (100 - rate) // 100
    return discounted - discounted % 10  # 10원 미만 버림
