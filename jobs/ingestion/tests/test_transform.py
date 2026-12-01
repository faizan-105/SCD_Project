from ingest_public import github_card, hn_card, producthunt_card


def test_hacker_news_public_item_becomes_cited_card():
    card = hn_card({"id": 42, "type": "story", "title": "A student planning tool", "time": 1790000000})
    assert card["id"] == "hn_42"
    assert card["source"] == "hackernews"
    assert "item?id=42" in card["url"]


def test_github_card_uses_public_repository_url():
    card = github_card({"node_id": "R_123", "full_name": "example/project", "html_url": "https://github.com/example/project", "description": "A planning tool"})
    assert card["id"] == "gh_R_123"
    assert card["source"] == "github"


def test_product_hunt_card_keeps_attribution_url():
    card = producthunt_card({"id": "991", "name": "Planwise", "tagline": "Plan study time", "url": "https://www.producthunt.com/posts/planwise", "createdAt": "2026-11-01T00:00:00Z"})
    assert card["source"] == "producthunt"
    assert card["url"].startswith("https://www.producthunt.com/")
