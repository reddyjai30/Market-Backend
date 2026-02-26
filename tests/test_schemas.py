from app.schemas.jobs import JobCreateRequest


def test_job_create_defaults():
    payload = JobCreateRequest(product_idea="Premium pasta 100% durum wheat 454g")
    assert payload.sources.ecommerce is True
    assert payload.sources.social is False
