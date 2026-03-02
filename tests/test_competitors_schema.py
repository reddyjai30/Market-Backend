from app.schemas.competitors import CompetitorRecord


def test_competitor_record_coerces_ingredient_lists_to_string():
    record = CompetitorRecord(
        competitor_id="cmp-1",
        product_name="Test Product",
        ingredients=["Carbonated Water", "Sugar", "Natural Flavors"],
    )

    assert record.ingredients == "Carbonated Water, Sugar, Natural Flavors"
