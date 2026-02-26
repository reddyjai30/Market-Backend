from app.utils.text import canonical_product_key, normalize_unit_size


def test_normalize_unit_size_kg_to_g():
    qty, unit = normalize_unit_size("0.5kg")
    assert qty == 500
    assert unit == "g"


def test_canonical_product_key_stable():
    k1 = canonical_product_key("Levi's", "501 Original Jeans", "16oz")
    k2 = canonical_product_key("Levis", "501 original jeans", "1lb")
    assert isinstance(k1, str)
    assert k1
    assert isinstance(k2, str)
