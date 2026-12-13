"""Exercise 13.2: the fact checker at work."""
from workforce.shop import CATALOG
from workforce.team import fact_check_listing

draft = {
    "title": "Birch Smoke, 8 oz",
    "bullets": [
        "Birch and cedar.",
        "About 50 hours of burn time.",
        "A clean-burning soy blend.",
    ],
}
for problem in fact_check_listing(draft, CATALOG[0]):
    print("-", problem)
