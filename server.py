"""Wildberries MCP server.

Exposes Wildberries marketplace research as MCP tools so an LLM/agent can
search products, inspect a product card, read its price history and reviews,
and compare several products side by side.

Run (stdio):  python server.py
"""
import logging

from mcp.server.fastmcp import FastMCP

from wb import WildberriesClient, WildberriesError

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")

mcp = FastMCP("wildberries")
client = WildberriesClient()


@mcp.tool()
def search_products(query: str, limit: int = 10) -> list[dict]:
    """Search Wildberries for products by keyword.

    Returns a list of products with article, name, brand, price, rating and
    review count — enough for an agent to pick candidates to compare.
    """
    return client.search(query, limit=limit)


@mcp.tool()
def get_product(article: int) -> dict:
    """Get a detailed card for one product by its Wildberries article number:
    name, brand, category, description, current price and aggregate rating.
    """
    card = client.get_card(article)
    imt_id = card.get("imt_id")

    price_history = client.get_price_history(article)
    current_price = price_history[-1]["price_rub"] if price_history else None

    rating, review_count = None, None
    if imt_id:
        try:
            fb = client.get_feedbacks(imt_id)
            rating = fb.get("valuation")
            review_count = fb.get("feedbackCount")
        except WildberriesError:
            pass

    return {
        "article": article,
        "imt_id": imt_id,
        "name": card.get("imt_name"),
        "brand": (card.get("selling") or {}).get("brand_name"),
        "category": card.get("subj_name"),
        "description": card.get("description"),
        "current_price_rub": current_price,
        "rating": rating,
        "review_count": review_count,
        "url": f"https://www.wildberries.ru/catalog/{article}/detail.aspx",
    }


@mcp.tool()
def get_price_history(article: int) -> list[dict]:
    """Get the price history of a product as a list of {date (unix), price_rub}
    points, so an agent can reason about price trends and discounts.
    """
    return client.get_price_history(article)


@mcp.tool()
def get_reviews(article: int, limit: int = 15) -> dict:
    """Get aggregate rating, star distribution and a sample of review texts for
    a product. Reviews are keyed internally by imt_id, resolved from the article.
    """
    card = client.get_card(article)
    imt_id = card.get("imt_id")
    if not imt_id:
        raise WildberriesError(f"No imt_id for article {article}")

    fb = client.get_feedbacks(imt_id)
    texts = [f.get("text") for f in (fb.get("feedbacks") or []) if f.get("text")]
    return {
        "article": article,
        "rating": fb.get("valuation"),
        "review_count": fb.get("feedbackCount"),
        "reviews_with_text": fb.get("feedbackCountWithText"),
        "reviews_with_photo": fb.get("feedbackCountWithPhoto"),
        "star_distribution_percent": fb.get("valuationDistributionPercent"),
        "sample_reviews": texts[:limit],
    }


@mcp.tool()
def compare_products(articles: list[int]) -> list[dict]:
    """Compare several products by article number side by side (name, brand,
    price, rating, review count) — the core of cross-product research.
    """
    result = []
    for article in articles:
        try:
            result.append(get_product(article))
        except WildberriesError as e:
            result.append({"article": article, "error": str(e)})
    return result


if __name__ == "__main__":
    mcp.run()
