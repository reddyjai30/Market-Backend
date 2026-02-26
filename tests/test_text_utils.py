from app.utils.text import extract_pack_size, parse_price, text_similarity


def test_extract_pack_size():
    assert extract_pack_size("Premium pasta 454g pack") == "454g"


def test_parse_price_dollar():
    price, currency = parse_price("Now only $5.99 for 454g")
    assert price == 5.99
    assert currency == "USD"


def test_text_similarity_bounds():
    score = text_similarity("premium durum wheat pasta", "authentic premium durum wheat pasta")
    assert 0 <= score <= 1
    assert score > 0.5
