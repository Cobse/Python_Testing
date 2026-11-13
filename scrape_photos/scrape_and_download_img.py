import json
import os
import re
import time
from io import BytesIO
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from PIL import Image

# Tuple format: (category, url)
# Vitra (403 on every request) and Allsteel (empty, script-rendered pages) are
# left out: they can't be scraped without circumventing bot protection.
ITEMS = [
    # --- 40 Office Chairs ---
    ("chair", "https://hag-office.com/products/capisco-8106"),
    ("chair", "https://hag-office.com/products/capisco-puls-8010"),
    ("chair", "https://hag-office.com/products/hag-capisco-8107"),
    ("chair", "https://hag-office.com/products/capisco-8126"),
    ("chair", "https://hag-office.com/products/capisco-puls-8020"),
    ("chair", "https://www.ikea.com/no/en/p/alefjaell-office-chair-glose-black-70367458/"),
    ("chair", "https://www.ikea.com/no/en/p/flintan-office-chair-black-10489028/"),
    ("chair", "https://www.ikea.com/no/en/p/groenfjaell-office-chair-with-armrests-letafors-grey-black-00503440/"),
    ("chair", "https://www.ikea.com/no/en/p/hattefjaell-office-chair-with-armrests-gunnared-dark-grey-black-30538971/"),
    ("chair", "https://www.ikea.com/no/en/p/jaervfjaellet-office-chair-with-armrests-glose-black-80510639/"),
    ("chair", "https://www.hermanmiller.com/products/seating/office-chairs/aeron-chair/"),
    ("chair", "https://www.hermanmiller.com/products/seating/office-chairs/embody-chairs/"),
    ("chair", "https://www.hermanmiller.com/products/seating/office-chairs/sayl-chairs/"),
    ("chair", "https://www.hermanmiller.com/products/seating/office-chairs/cosm-chairs/"),
    ("chair", "https://www.hermanmiller.com/products/seating/office-chairs/lino-chairs/"),
    ("chair", "https://www.hermanmiller.com/products/seating/office-chairs/mirra-2-chair/"),
    ("chair", "https://www.hermanmiller.com/products/seating/office-chairs/setu-chair/"),
    ("chair", "https://www.hermanmiller.com/products/seating/office-chairs/verus-chairs/"),
    ("chair", "https://www.hermanmiller.com/products/seating/office-chairs/eames-aluminum-group-chairs/"),
    ("chair", "https://www.steelcase.com/products/office-chairs/gesture/"),
    ("chair", "https://www.steelcase.com/products/office-chairs/leap/"),
    ("chair", "https://www.steelcase.com/products/office-chairs/think/"),
    ("chair", "https://www.steelcase.com/products/office-chairs/steelcase-series-1/"),
    ("chair", "https://www.steelcase.com/products/office-chairs/amia-amia-air/"),
    ("chair", "https://www.haworth.com/na/en/products/seating/office-chairs/fern-office-chair"),
    ("chair", "https://www.haworth.com/na/en/products/seating/office-chairs/zody-ii-office-chair"),
    ("chair", "https://www.haworth.com/na/en/products/seating/office-chairs/soji-office-chair"),
    ("chair", "https://www.haworth.com/na/en/products/seating/office-chairs/very-office-chair"),
    ("chair", "https://www.haworth.com/na/en/products/seating/office-chairs/breck-office-chair"),
    ("chair", "https://www.humanscale.com/products/seating/freedom-headrest-executive-chair"),
    ("chair", "https://www.humanscale.com/products/seating/diffrient-smart-task-office-chair"),
    ("chair", "https://www.humanscale.com/products/seating/liberty-ocean-office-chair"),
    ("chair", "https://www.humanscale.com/products/seating/freedom-task-office-chair"),
    ("chair", "https://www.humanscale.com/products/seating/path-task-office-chair"),
    ("chair", "https://www.knoll.com/product/generation-by-knoll"),
    ("chair", "https://www.knoll.com/product/tulip-chair"),
    ("chair", "https://www.autonomous.ai/office-chairs/ergonomic-chair"),
    ("chair", "https://www.autonomous.ai/office-chairs/ergochair-core"),
    ("chair", "https://www.autonomous.ai/office-chairs/ergochair-mesh"),
    ("chair", "https://www.autonomous.ai/office-chairs/autonomous-chair-ultra-v2"),

    # --- 5 Office Desks ---
    ("desk", "https://www.ikea.com/no/en/p/alex-desk-white-10473555/"),
    ("desk", "https://www.ikea.com/no/en/p/idasen-desk-sit-stand-black-dark-grey-s49280990/"),
    ("desk", "https://www.hermanmiller.com/products/tables/sit-to-stand-tables/renew-sit-to-stand-tables/"),
    ("desk", "https://www.steelcase.com/products/height-adjustable-desks/migration-se/"),
    ("desk", "https://www.autonomous.ai/standing-desks/autonomous-desk-core"),

    # --- 5 Office & Conference Tables ---
    ("table", "https://www.hermanmiller.com/products/tables/conference-tables/eames-tables/"),
    ("table", "https://www.hermanmiller.com/products/tables/conference-tables/headway-conference-tables/"),
    ("table", "https://www.steelcase.com/products/conference-tables/potrero415/"),
    ("table", "https://www.haworth.com/na/en/products/desks-tables/conference-collaborative-tables/planes-conference-table"),
    ("table", "https://www.haworth.com/na/en/products/desks-tables/conference-collaborative-tables/jive-conference-table"),
]

# Gets the directory where this script file is currently located
SCRIPT_DIR = Path(__file__).resolve().parent

# Creates 'office_furniture_photos' in the same folder as the script
OUTPUT_DIR = SCRIPT_DIR / "office_furniture_photos"
os.makedirs(OUTPUT_DIR, exist_ok=True)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}

MIN_WIDTH = 400
MIN_HEIGHT = 400
MAX_SIDE = 1920
IMAGES_PER_ITEM = 3
MAX_CANDIDATES_CHECKED = 40

# Minimum seconds between requests to the same host (hag-office.com answers 429 if hit faster)
DEFAULT_DELAY = 0.3
HOST_DELAYS = {"hag-office.com": 4.0}
# hag-office.com rejects browser-like User-Agents with 429 but serves plain API clients
HOST_HEADERS = {"hag-office.com": {"User-Agent": "furniture-photo-scraper/1.0"}}
_last_request = {}
STRICT_RELEVANCE_HOSTS = ("ikea.com",)

# Image URLs containing these are never product photos
URL_BLOCKLIST = re.compile(
    r"logo|icon|sprite|favicon|flag|badge|banner|avatar|social|swatch|thumb|placeholder|"
    r"\.svg|\.gif|og_|_og\.|pixel|tracking|symbol|drawing|diagram|dimension|schematic|"
    r"feature|cross-sell|partner|mobile|detail|close-?up|poster_images|pvid",
    re.I,
)
IMAGE_URL_RE = re.compile(
    r"""(?:https?:)?//[^"'\s\\<>()]+?\.(?:jpe?g|png|webp)(?:\?[^"'\s\\<>()]*)?"""
    r"""|/[^"'\s\\<>()]+?\.(?:jpe?g|png|webp)(?:\?[^"'\s\\<>()]*)?""",
    re.I,
)
# Words in a product URL that don't identify the product itself
GENERIC_WORDS = {
    "office", "chair", "chairs", "desk", "desks", "table", "tables", "task", "stand", "sit",
    "products", "product", "seating", "conference", "collaborative", "height", "adjustable",
    "executive", "standing", "knoll", "ikea", "dark", "grey", "gray", "black", "white", "beige",
    "medium", "light", "with", "from", "the", "and", "for", "headrest", "ocean", "mesh", "core",
}


def polite_get(url, retries=5, **kwargs):
    """GET with per-host throttling and backoff on 429/503."""
    host = urlparse(url).netloc.lower().removeprefix("www.")
    delay = HOST_DELAYS.get(host, DEFAULT_DELAY)
    response = None
    for attempt in range(retries):
        wait = _last_request.get(host, 0) + delay - time.time()
        if wait > 0:
            time.sleep(wait)
        response = requests.get(url, headers={**HEADERS, **HOST_HEADERS.get(host, {})}, timeout=20, **kwargs)
        _last_request[host] = time.time()
        if response.status_code not in (429, 503):
            return response
        retry_after = response.headers.get("Retry-After", "")
        time.sleep(min(float(retry_after), 60) if retry_after.isdigit() else 5 * (attempt + 1))
    return response


def product_tokens(page_url):
    """Distinctive words from the product slug (e.g. 'markus', 'vissle', 'aeron')."""
    path = urlparse(page_url).path.rstrip("/")
    segment = path.rsplit("/", 1)[-1]
    if "product=" in page_url:
        segment = page_url.split("product=")[-1]
    words = re.split(r"[^a-z0-9]+", segment.lower())
    return {w for w in words if len(w) >= 4 and w not in GENERIC_WORDS and not w.isdigit()}


def size_hint(url):
    """Rough pixel-area hint parsed from the URL, so larger renditions are tried first."""
    match = re.search(r"rendition\.(\d+)\.(\d+)", url) or re.search(r"[wW]_(\d+),.*?[hH]_(\d+)", url)
    if match:
        return int(match.group(1)) * int(match.group(2))
    match = re.search(r"[?&](?:w|width)=(\d+)", url)
    return int(match.group(1)) ** 2 if match else 0


def image_key(url):
    """Identity of an image regardless of rendition/size variant."""
    path = unquote(urlparse(url).path)
    path = re.sub(r"\.rendition\.\d+\.\d+", "", path)
    path = re.sub(r"/(?:c_|w_|h_|t_|q_|f_|dpr_)[^/]*", "", path)
    return path.lower()


def collect_candidates(page_url, html):
    """Return [(image_url, alt_text)] in page order, from structured data first."""
    soup = BeautifulSoup(html, "html.parser")
    found = []

    def add(src, alt=""):
        if src and not src.startswith("data:"):
            found.append((urljoin(page_url, src.strip()), alt or ""))

    def walk(node):
        if isinstance(node, dict):
            if "Product" in (node.get("@type") if isinstance(node.get("@type"), list) else [node.get("@type")]):
                images = node.get("image", [])
                for image in images if isinstance(images, list) else [images]:
                    add(image.get("url") if isinstance(image, dict) else image)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)

    for script in soup.find_all("script", type="application/ld+json"):
        try:
            walk(json.loads(script.string or ""))
        except (ValueError, TypeError):
            pass

    og = soup.find("meta", property="og:image")
    if og:
        add(og.get("content"))

    for img in soup.find_all("img"):
        alt = img.get("alt", "")
        for attr in ("src", "data-src", "data-lazy-src", "data-original"):
            add(img.get(attr), alt)
        for attr in ("srcset", "data-srcset"):
            for part in (img.get(attr) or "").split(","):
                if part.strip():
                    add(part.split()[0], alt)

    # Many sites (Herman Miller, Steelcase, IKEA) only expose gallery images inside inline JSON/JS
    for match in IMAGE_URL_RE.findall(html):
        add(match.replace("\\/", "/"))

    return found


def shopify_candidates(page_url):
    """Shopify stores expose clean product images through <product-url>.json."""
    response = polite_get(page_url.rstrip("/") + ".json")
    if response.status_code != 200:
        return None, response.status_code
    product = response.json().get("product", {})
    title = product.get("title", "")
    return [(image["src"], title) for image in product.get("images", [])], 200


def rank_candidates(page_url, candidates):
    """Dedupe size variants, drop junk, and put images that name the product first."""
    tokens = product_tokens(page_url)
    best = {}
    for order, (url, alt) in enumerate(candidates):
        if URL_BLOCKLIST.search(urlparse(url).path):
            continue
        key = image_key(url)
        if key in best and size_hint(best[key][2]) >= size_hint(url):
            continue
        haystack = (unquote(url) + " " + alt).lower()
        score = sum(token in haystack for token in tokens)
        best[key] = (score, order, url)
    ranked = sorted(best.values(), key=lambda c: (-c[0], c[1]))
    # Pages also show related/recommended products; on sites that name image files after the
    # product (IKEA), keep only the images that name this one
    if ranked and ranked[0][0] > 0 and any(h in page_url for h in STRICT_RELEVANCE_HOSTS):
        ranked = [c for c in ranked if c[0] > 0]
    return [url for _, _, url in ranked]


def upgrade_resolution(url):
    """Herman Miller serves several renditions of the same asset; ask for a large one."""
    return re.sub(r"\.rendition\.\d+\.\d+", ".rendition.1920.1920", url) if "hermanmiller.com" in url else url


def load_on_white(content):
    """Open image bytes; transparent areas become white instead of black."""
    img = Image.open(BytesIO(content))
    img.load()
    if img.mode in ("RGBA", "LA", "P"):
        rgba = img.convert("RGBA")
        canvas = Image.new("RGB", rgba.size, (255, 255, 255))
        canvas.paste(rgba, mask=rgba.split()[3])
        return canvas
    return img.convert("RGB")


def is_clean_product_shot(img):
    """True for a product on a plain light studio background (no room, people or text overlay)."""
    grid = 64
    small = img.resize((grid, grid))
    pixels = list(small.get_flattened_data())
    margin = 3
    border = [
        pixels[y * grid + x]
        for y in range(grid)
        for x in range(grid)
        if y < margin or y >= grid - margin or x < margin or x >= grid - margin
    ]
    bg = tuple(sorted(p[c] for p in border)[len(border) // 2] for c in range(3))
    if sum(bg) / 3 < 200:
        return False

    def near_bg(p, tol=22):
        return all(abs(p[c] - bg[c]) <= tol for c in range(3))

    if sum(near_bg(p) for p in border) / len(border) < 0.95:
        return False

    # Close-up crops run off opposite edges; tiny products and line drawings (no dark pixels) aren't useful
    def touches(cells):
        return any(not near_bg(pixels[i]) for i in cells)

    top = [y * grid + x for y in range(2) for x in range(grid)]
    bottom = [y * grid + x for y in range(grid - 2, grid) for x in range(grid)]
    left = [y * grid + x for y in range(grid) for x in range(2)]
    right = [y * grid + x for y in range(grid) for x in range(grid - 2, grid)]
    if (touches(top) and touches(bottom)) or (touches(left) and touches(right)):
        return False
    coverage = sum(not near_bg(p) for p in pixels) / len(pixels)
    darkest = sorted(sum(p) / 3 for p in pixels)[len(pixels) // 100]
    return coverage >= 0.05 and darkest < 150


def download_clean_images(category, idx, page_url, image_urls):
    saved = 0
    for img_url in image_urls[:MAX_CANDIDATES_CHECKED]:
        if saved >= IMAGES_PER_ITEM:
            break
        if "ikea.com" in img_url:
            img_url = re.sub(r"([?&])f=\w+", r"\1f=xl", img_url)
        try:
            response = polite_get(upgrade_resolution(img_url), retries=2)
            if response.status_code != 200:
                response = polite_get(img_url, retries=2)
            if response.status_code != 200:
                continue
            img = load_on_white(response.content)
            width, height = img.size
            if max(width, height) > 2.2 * min(width, height):
                continue  # banners/panoramas
            if width < MIN_WIDTH or height < MIN_HEIGHT or not is_clean_product_shot(img):
                continue
            img.thumbnail((MAX_SIDE, MAX_SIDE))
            filename = f"{category}_{idx}_{saved + 1}.jpg"
            img.save(OUTPUT_DIR / filename, quality=92)
            print(f"  -> Saved: {filename} ({width}x{height}) {img_url}")
            saved += 1
        except Exception:
            continue  # unparseable or blocked image
    return saved


def scrape_and_download_images():
    # Remove output from earlier runs so noisy images don't linger
    for old in OUTPUT_DIR.glob("*_*_*.*"):
        old.unlink()

    total_items = len(ITEMS)
    for idx, (category, url) in enumerate(ITEMS, start=1):
        print(f"\n[Processing {idx}/{total_items} - {category.upper()}]: {url}")
        try:
            candidates = None
            if urlparse(url).netloc.endswith("hag-office.com"):
                candidates, status = shopify_candidates(url)
            else:
                response = polite_get(url)
                status = response.status_code
                # A dead product URL redirects to a generic page that no longer names the product
                if response.history and not product_tokens(url) & set(
                    re.split(r"[^a-z0-9]+", urlparse(response.url).path.lower())
                ):
                    print(f"  -> Dead link, redirected to {response.url}")
                    continue
                if status == 200:
                    candidates = collect_candidates(url, response.text)
            if candidates is None:
                print(f"  -> Failed to load page (Status: {status})")
                continue

            saved = download_clean_images(category, idx, url, rank_candidates(url, candidates))
            if saved == 0:
                print("  -> Warning: No clean product images found.")
        except Exception as e:
            print(f"  -> Error fetching URL: {e}")


if __name__ == "__main__":
    scrape_and_download_images()
