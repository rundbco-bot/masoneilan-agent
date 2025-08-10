import os, requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
from pydantic import BaseModel
from core import storage
from storage import init_db, SessionLocal, Product, Listing
from notifier.email_smtp import send_email_alert

load_dotenv()
init_db()
session = SessionLocal()

threshold = float(os.getenv("PRICE_DROP_THRESHOLD", 5))
alert_email = os.getenv("ALERT_EMAIL")

class ListingData(BaseModel):
    name: str
    model: str
    condition: str
    source: str
    url: str
    price: float
    currency: str

def fetch_ebay_listings(keywords):
    listings = []
    api_key = os.getenv("EBAY_API_KEY")
    headers = {"Authorization": f"Bearer {api_key}"} 
    url = "https://api.ebay.com/buy/browse/v1/item_summary/search"
    for kw in keywords:
        params = {"q": kw, "limit": "5"}
        resp = requests.get(url, headers=headers, params=params)
        if resp.status_code == 200:
            for item in resp.json().get("itemSummaries", []):
                listings.append(ListingData(
                    name=item["title"],
                    model=kw,
                    condition=item.get("condition", "Unknown"),
                    source="eBay",
                    url=item["itemWebUrl"],
                    price=float(item["price"]["value"]),
                    currency=item["price"]["currency"]
                ))
    return listings

def fetch_dp_listings():
    listings = []
    url = "https://www.dpvalvespares.co.uk/store/masoneilan"
    resp = requests.get(url)
    if resp.status_code == 200:
        soup = BeautifulSoup(resp.text, "html.parser")
        for prod in soup.select(".product-item"):
            title = prod.select_one(".product-title").get_text(strip=True)
            price_text = prod.select_one(".price").get_text(strip=True).replace("£", "").strip()
            listings.append(ListingData(
                name=title,
                model=title,
                condition="Unknown",
                source="DP Valve Spares",
                url=url,
                price=float(price_text),
                currency="GBP"
            ))
    return listings

def run_monitor():
    keywords = ["Masoneilan", "Masoneilan 78-40", "Masoneilan SVI II AP"]
    all_listings = fetch_ebay_listings(keywords) + fetch_dp_listings()

    for l in all_listings:
        product = session.query(Product).filter_by(name=l.name).first()
        if not product:
            product = Product(name=l.name, model=l.model, condition=l.condition)
            session.add(product)
            session.commit()
        latest_listing = session.query(Listing).filter_by(product_id=product.id).order_by(Listing.date_found.desc()).first()
        if latest_listing and l.price < latest_listing.price * (1 - threshold/100):
            send_email_alert(alert_email, "Price Drop Alert", f"{l.name} dropped to {l.price} {l.currency}\n{l.url}")
        new_listing = Listing(product_id=product.id, source=l.source, url=l.url, price=l.price, currency=l.currency)
        session.add(new_listing)
    session.commit()