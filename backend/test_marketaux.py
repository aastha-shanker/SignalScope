
from app.services.news_service import (
    fetch_financial_news,
    normalize_article
)


articles = fetch_financial_news(
    symbols=["NVDA", "MSFT"],
    limit=3
)

print("\n========== NORMALIZED MARKET NEWS ==========\n")

for article in articles:
    normalized = normalize_article(article)

    for key, value in normalized.items():
        print(f"{key}: {value}")

    print("-" * 60)
