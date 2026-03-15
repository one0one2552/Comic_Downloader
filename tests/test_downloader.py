import os
import comics_downloader
import pytest
from comics_downloader import sanitize_filename, extract_comic_links, extract_image_from_comic, fetch_soup


def test_sanitize_filename():
    assert sanitize_filename("a/b\\c:d*") == "a_b_c_d_"


def test_extract_image_from_comic():
    html = """
    <html><body>
    <img src="https://blogger.googleusercontent.com/img/fake/The%20Walking%20Dead%20Deluxe%201-0001.jpg" />
    <img src="https://bp.blogspot.com/someimage.jpg" />
    <img src="https://readallcomics.com/wp-content/uploads/logo.png" />
    </body></html>
    """
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    original = fetch_soup
    try:
        comics_downloader.fetch_soup = lambda url: soup  # type: ignore
        imgs = extract_image_from_comic("http://foo")
        assert isinstance(imgs, list)
        assert imgs == [
            "https://blogger.googleusercontent.com/img/fake/The%20Walking%20Dead%20Deluxe%201-0001.jpg",
            "https://bp.blogspot.com/someimage.jpg",
        ]
    finally:
        comics_downloader.fetch_soup = original  # type: ignore


def test_extract_comic_links():
    # emulate two pages with overlapping and unique links
    html1 = '<a href="https://readallcomics.com/the-walking-dead-deluxe-1/">1</a>'
    html2 = '<a href="https://readallcomics.com/the-walking-dead-deluxe-2/">2</a>'
    from bs4 import BeautifulSoup
    soups = [BeautifulSoup(html1, "html.parser"), BeautifulSoup(html2, "html.parser")]
    call = {1: soups[0], 2: soups[1]}
    orig = fetch_soup
    try:
        def fake_fetch(url):
            if "page/2" in url:
                return call.pop(2)
            elif "page/" in url:
                # return empty page for later pages
                from bs4 import BeautifulSoup
                return BeautifulSoup("", "html.parser")
            else:
                return call.pop(1)
        comics_downloader.fetch_soup = fake_fetch  # type: ignore
        links = extract_comic_links("https://readallcomics.com/category/the-walking-dead-deluxe/")
        assert "https://readallcomics.com/the-walking-dead-deluxe-1/" in links
        assert "https://readallcomics.com/the-walking-dead-deluxe-2/" in links
    finally:
        comics_downloader.fetch_soup = orig  # type: ignore


def test_parse_issue_number():
    from comics_downloader import parse_issue_number
    assert parse_issue_number("https://readallcomics.com/the-walking-dead-deluxe-131-2026/") == 131
    assert parse_issue_number("https://readallcomics.com/the-walking-dead-deluxe-5/") == 5
    assert parse_issue_number("https://example.com/no-number") is None


def test_filter_by_range():
    links = [
        "https://readallcomics.com/the-walking-dead-deluxe-1/",
        "https://readallcomics.com/the-walking-dead-deluxe-5/",
        "https://readallcomics.com/the-walking-dead-deluxe-10/",
    ]
    from comics_downloader import filter_by_range
    assert filter_by_range(links, "1-5") == links[:2]
    assert filter_by_range(links, "2-9") == [links[1]]
    assert filter_by_range(links, "20-30") == []
    with pytest.raises(ValueError):
        filter_by_range(links, "bad")


def test_create_cbr(tmp_path):
    from comics_downloader import create_cbr
    folder = tmp_path / "issue"
    folder.mkdir()
    # create a few files
    for i in range(3):
        (folder / f"page{i}.jpg").write_text("data")
    output = str(tmp_path / "test.cbz")
    create_cbr(str(folder), output)
    assert os.path.exists(output)
    # ensure zip structure
    import zipfile
    with zipfile.ZipFile(output, 'r') as z:
        names = z.namelist()
    assert sorted(names) == [f"page{i}.jpg" for i in range(3)]
    # simulate download_category cleanup: create again then rmtree after
    # verify cleanup logic
    from comics_downloader import download_category
    # prepare fake download folder
    test_dest = tmp_path / "dest"
    # monkeypatch extract_comic_links and extract_image_from_comic to avoid network
    orig_links = comics_downloader.extract_comic_links
    orig_imgs = comics_downloader.extract_image_from_comic
    try:
        comics_downloader.extract_comic_links = lambda url: [str(folder)]
        comics_downloader.extract_image_from_comic = lambda url: [str(folder / f"page0.jpg")]
        # monkeypatch download_image to copy file instead of HTTP
        orig_dl = comics_downloader.download_image
        def fake_download(url, dest):
            import shutil
            shutil.copy(url, os.path.join(dest, os.path.basename(url)))
        comics_downloader.download_image = fake_download  # type: ignore
        download_category("url", str(test_dest), None, make_cbr=True)
        # after call, issue subfolder should be removed but cbz exists
        # The folder name should match the new format: name_issue_(jahr)
        # Since folder is named "issue", the slug will be "issue", issue will be "unknown", year will be "unknown"
        expected_name = "issue_unknown_(unknown).cbz"
        assert not (test_dest / os.path.basename(str(folder))).exists()
        assert (test_dest / expected_name).exists()
    finally:
        comics_downloader.extract_comic_links = orig_links
        comics_downloader.extract_image_from_comic = orig_imgs
        comics_downloader.download_image = orig_dl
