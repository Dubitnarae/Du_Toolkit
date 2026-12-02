"""쪽 범위 해석 테스트."""

import pytest

from pdf_toolkit.core.common import PageRangeError, parse_page_ranges


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1", [[0]]),
        ("1-3", [[0, 1, 2]]),
        ("1-3,5,8-", [[0, 1, 2], [4], [7, 8, 9]]),
        (" 2 - 4 , 6 ", [[1, 2, 3], [5]]),
        ("-2", [[0, 1]]),
        ("10-", [[9]]),
        ("3-3", [[2]]),
        ("1-10", [list(range(10))]),
        ("1-3,2-4", [[0, 1, 2], [1, 2, 3]]),  # 겹쳐도 그대로
        ("5,1", [[4], [0]]),  # 입력 순서 유지
        ("007", [[6]]),
    ],
)
def test_valid(text, expected):
    assert parse_page_ranges(text, 10) == expected


@pytest.mark.parametrize(
    "text, message",
    [
        ("", "입력하세요"),
        ("   ", "입력하세요"),
        ("0", "0쪽은 없습니다"),
        ("0-3", "0쪽은 없습니다"),
        ("11", "11쪽은 없습니다(전체 10쪽)"),
        ("5-12", "12쪽은 없습니다"),
        ("3-1", "앞 번호가 뒤 번호보다 큽니다"),
        ("1,,3", "빈 칸"),
        ("1,", "빈 칸"),
        ("a", "알 수 없는 범위"),
        ("1~3", "알 수 없는 범위"),
        ("1 2", "알 수 없는 범위"),
        ("-", "알 수 없는 범위"),
        ("1-2-3", "알 수 없는 범위"),
        ("-1-", "알 수 없는 범위"),
        ("1.5", "알 수 없는 범위"),
        ("-0", "0쪽은 없습니다"),
    ],
)
def test_invalid(text, message):
    with pytest.raises(PageRangeError, match=message.replace("(", r"\(").replace(")", r"\)")):
        parse_page_ranges(text, 10)
