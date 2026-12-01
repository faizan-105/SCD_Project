from src.main import validate_url


def test_official_hacker_news_item_is_allowed():
    host, path = validate_url("https://hacker-news.firebaseio.com/v0/item/123.json")
    assert host == "hacker-news.firebaseio.com"
    assert path.endswith("123.json")


def test_github_search_endpoint_is_allowed():
    host, _ = validate_url("https://api.github.com/search/repositories?q=education")
    assert host == "api.github.com"


def test_arbitrary_hosts_and_schemes_are_denied():
    import pytest

    for url in ("https://example.com/", "http://api.github.com/search/repositories", "https://api.github.com/users"):
        with pytest.raises(ValueError):
            validate_url(url)
