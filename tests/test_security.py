from src.insights import format_insight

def test_format_insight_escapes_html():
    malicious = "<script>alert('xss')</script> **bold**"
    result = format_insight(malicious)
    assert "&lt;script&gt;" in result
    assert "<b>bold</b>" in result
    assert "<script>" not in result

def test_format_insight_basic():
    text = "Normal text with **bold** parts."
    result = format_insight(text)
    assert result == "Normal text with <b>bold</b> parts."

def test_format_insight_no_bold():
    text = "Just plain text."
    result = format_insight(text)
    assert result == "Just plain text."
