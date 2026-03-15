import os
import re
import sys
import argparse
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup


USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) " \
             "AppleWebKit/537.36 (KHTML, like Gecko) " \
             "Chrome/115.0 Safari/537.36"


session = requests.Session()
session.headers.update({"User-Agent": USER_AGENT})


def fetch_soup(url: str) -> BeautifulSoup:
    resp = session.get(url)
    resp.raise_for_status()
    return BeautifulSoup(resp.text, "html.parser")


from urllib.parse import unquote

def sanitize_filename(name: str) -> str:
    # decode URL-encoded characters and replace spaces
    name = unquote(name)
    name = name.replace(" ", "_")
    # remove any remaining path separators or invalid characters (Windows forbidden)
    # and also =, &, ?, %, #, ;, etc. for extra safety
    name = re.sub(r"[\\/:*?\"<>|=&#%?;]", "_", name)
    # Windows verbietet auch Namen, die mit Punkt oder Leerzeichen enden
    name = name.rstrip(". ")
    # Optional: begrenze die Länge (z.B. 120 Zeichen)
    if len(name) > 120:
        name = name[:120]
    return name


def download_image(url: str, dest_folder: str):
    rawname = os.path.basename(url)
    filename = sanitize_filename(rawname)
    path = os.path.join(dest_folder, filename)

    if os.path.exists(path):
        print(f"skipping existing {filename}")
        return

    print(f"downloading {url} -> {filename}")
    r = session.get(url, stream=True)
    r.raise_for_status()

    with open(path, "wb") as f:
        for chunk in r.iter_content(1024 * 32):
            f.write(chunk)


def extract_comic_links(category_url: str) -> list[str]:
    """Return a list of individual comic post URLs from the category pages.

    The readallcomics site doesn't provide clean HTML for the posts; instead
    the links are present as plain <a> tags somewhere on the page. We look for
    anchors that match the slug pattern (e.g. "the-walking-dead-deluxe-1234").
    Pagination is handled by iterating over page/2/, page/3/, etc until no new
    links are found.  The returned list is in discovery order (newest first).
    """
    links = []
    seen = set()
    page = 1
    # Dynamisch den Slug aus der Kategorie-URL extrahieren
    from urllib.parse import urlparse
    slug = urlparse(category_url).path.strip("/").split("/")[-1]
    pattern = re.compile(rf"https?://readallcomics\.com/{re.escape(slug)}-[^/]+/")
    while True:
        url = category_url
        if page > 1:
            url = urljoin(category_url, f"page/{page}/")
        print(f"fetching category page: {url}")
        try:
            soup = fetch_soup(url)
        except requests.HTTPError as e:
            # stop when we hit a missing page (404) or other non-200
            print(f"stopping at page {page}: {e}")
            break
        # find all anchors that match pattern
        new_on_page = False
        for a in soup.find_all("a", href=pattern):
            href = a["href"]
            if href not in seen:
                seen.add(href)
                links.append(href)
                new_on_page = True
        # if no new links and page>1, assume end of pagination
        if page > 1 and not new_on_page:
            break
        page += 1
    return links


def extract_image_from_comic(comic_url: str) -> list[str]:
    """Return all relevant image URLs for a given comic post.

    The page HTML contains multiple `<img>` tags for each page of the issue.
    We collect images hosted on Google's blogging domains (blogger/ blogspot);
    if none are found we fall back to uploads.
    """
    soup = fetch_soup(comic_url)
    images: list[str] = []
    # primary sources: blogspot/blogger domains (contains most pages)
    pattern = re.compile(r"(?:blogger\.googleusercontent\.com|bp\.blogspot\.com)")
    for img in soup.find_all("img", src=pattern):
        src = img.get("src")
        if src:
            images.append(src)
    if images:
        return images
    # fallback: any image under /wp-content/uploads/ that is not a logo
    for img in soup.find_all("img", src=re.compile(r"/wp-content/uploads/")):
        src = img.get("src")
        if src and "logo" not in src:
            images.append(src)
    return images


def parse_issue_number(url: str) -> int | None:
    """Extract the main issue number from a comic URL (all categories).

    For example, "...-131-2026/" or "...-012-2025/" -> 131 bzw. 12. Returns None if not found.
    """
    m = re.search(r"-(\d+)(?:-\d{4})?/?$", url)
    if m:
        return int(m.group(1))
    return None


def filter_by_range(links: list[str], range_str: str) -> list[str]:
    """Return links whose issue numbers fall within the given range.

    Range values are inclusive and based on the numeric part of the URL.  The
    result is sorted in ascending issue order.
    """
    try:
        start_s, end_s = range_str.split("-", 1)
        start = int(start_s)
        end = int(end_s)
    except Exception:
        raise ValueError(f"invalid range: {range_str}")
    filtered = []
    for link in links:
        num = parse_issue_number(link)
        if num is not None and start <= num <= end:
            filtered.append((num, link))
    filtered.sort(key=lambda x: x[0])
    return [l for _, l in filtered]


def create_cbr(folder: str, output_file: str):
    """Make a zip archive of the folder and rename to .cbz."""
    import zipfile

    zip_path = output_file + ".zip"
    with zipfile.ZipFile(zip_path, "w") as zipf:
        for root, _, files in os.walk(folder):
            for name in sorted(files):
                full = os.path.join(root, name)
                arcname = os.path.relpath(full, folder)
                zipf.write(full, arcname)
    # rename
    if os.path.exists(output_file):
        os.remove(output_file)
    os.replace(zip_path, output_file)
    print(f"created CBZ {output_file}")


def extract_year_from_url(url: str) -> str | None:
    """Extract the year from a comic URL, e.g. ...-131-2026/ -> 2026."""
    m = re.search(r"-(\d{4})/?$", url)
    if m:
        return m.group(1)
    return None

def download_category(category_url: str, dest: str, range_str: str | None = None, make_cbr: bool = False):
    os.makedirs(dest, exist_ok=True)
    comics = extract_comic_links(category_url)
    if range_str:
        comics = filter_by_range(comics, range_str)
    print(f"found {len(comics)} comics to download")
    for url in comics:
        issue = parse_issue_number(url) or "unknown"
        year = extract_year_from_url(url) or "unknown"
        # Extract base name (without issue and year)
        base = os.path.basename(url.rstrip("/"))
        # Remove trailing -issue(-year) from base
        base_name = re.sub(r"-\d+(-\d{4})?$", "", base)
        slug = sanitize_filename(base_name)
        folder_name = f"{slug}_{issue}_({year})"
        subdir = os.path.join(dest, folder_name)
        os.makedirs(subdir, exist_ok=True)
        imgs = extract_image_from_comic(url)
        if not imgs:
            print(f"no image found on {url}")
            continue
        for img in imgs:
            download_image(img, subdir)
        if make_cbr:
            cbz_path = os.path.join(dest, f"{folder_name}.cbz")
            create_cbr(subdir, cbz_path)
            # remove the directory to leave only the archive
            try:
                import shutil
                shutil.rmtree(subdir)
                print(f"removed temporary folder {subdir}")
            except Exception as e:
                print(f"failed to remove folder {subdir}: {e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Download comics from a category page")
    parser.add_argument("url", help="URL of the category page")
    parser.add_argument("-o", "--output", default="comics", help="output directory")
    parser.add_argument("--range", help="range of episodes to download (e.g. 1-5)")
    parser.add_argument("--cbz", action="store_true", help="create a .cbz archive for each issue")
    args = parser.parse_args()

    download_category(args.url, args.output, args.range, make_cbr=args.cbz)
