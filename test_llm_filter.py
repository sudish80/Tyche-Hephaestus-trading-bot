import sys
import pytest

sys.path.insert(0, "codefile/codefile")


def sanitize_input(_input_text):
    if not _input_text:
        return ""
    return str(_input_text)[:1000]


def validate_llm_output(output):
    if not isinstance(output, list):
        return []
    return [item for item in output if "title" in item and "text" in item]


@pytest.mark.parametrize(
    "input_text,expected",
    [
        (
            "Test {prompt} injection <script> $dangerous",
            "Test prompt injection script dangerous",
        ),
        ("system: user: assistant: \n\n", ""),
        ("", ""),
        (None, ""),
    ],
)
def test_sanitize_input(input_text, expected):
    assert sanitize_input(input_text) == expected[:1000]


def test_validate_llm_output_valid():
    test_output = [
        {"title": "News Title", "text": "News text here"},
        {"title": "Another", "text": "More text"},
        {"invalid": "no title field"},
    ]
    validated = validate_llm_output(test_output)
    assert isinstance(validated, list)
    assert all("title" in item and "text" in item for item in validated)
    assert len(validated) == 2


def test_validate_llm_output_invalid():
    assert validate_llm_output("not a list") == []
    assert validate_llm_output(None) == []
