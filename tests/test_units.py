import pytest

from app.connectors import UnsafeUrlError, assert_public_https, canonical_url, html_to_text
from app.pipeline import jaccard, no_dash, slugify, title_hash, tokens


def test_canonical_url_strips_tracking():
    assert canonical_url("https://www.Example.com/a/?utm_source=x&id=3&fbclid=y") == "https://example.com/a?id=3"


@pytest.mark.parametrize("url", ["http://example.com", "https://127.0.0.1/x", "https://localhost/", "https://169.254.169.254/latest", "file:///etc/passwd"])
def test_ssrf_guard_rejects(url):
    with pytest.raises(UnsafeUrlError):
        assert_public_https(url)


def test_title_hash_ignores_order_and_case():
    assert title_hash("OpenAI launches GPT-6") == title_hash("gpt 6 launches openai")


def test_tokens_and_jaccard():
    assert jaccard(tokens("Mistral sort un modèle"), tokens("Mistral sort un nouveau modèle")) > 0.5


def test_no_dash():
    assert no_dash("Un modèle — très rapide – et sobre - vraiment") == "Un modèle, très rapide, et sobre, vraiment"
    assert no_dash("GPT-5 et open-source") == "GPT-5 et open-source"


def test_slugify():
    assert slugify("L'IA générative : état des lieux", 7) == "l-ia-generative-etat-des-lieux-7"


def test_html_to_text():
    assert html_to_text("<p>Bonjour&nbsp;<b>monde</b></p>") == "Bonjour monde"
