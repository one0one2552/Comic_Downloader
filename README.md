# Comics Downloader

Simple Python script to download comics from a WordPress category listing (e.g. The Walking Dead Deluxe on readallcomics.com).

## Requirements

```bash
pip install -r requirements.txt
```

## Usage

```bash
python comics_downloader.py <category-url> -o <output-directory> [--range START-END]
```

- `--range 1-5` downloads only issues numbered 1 through 5 (range refers to the episode numbers encoded in the URLs).

Example:
```bash
python comics_downloader.py https://readallcomics.com/category/the-walking-dead-deluxe/ -o twd --range 1-10 --cbr
```
(This will download issues 1–10, create `twd/<slug>.cbr` archives and remove
the corresponding temporary folders so only the CBR files remain.)

The script will crawl through paginated category pages, collect links whose URLs match the comic slug pattern, fetch each post page and look for images hosted on `blogger.googleusercontent.com` (the site uses obfuscated HTML). It downloads *all* of the comic page images for each issue, saving them into a subdirectory named after the issue slug. Filenames are cleaned (spaces converted to underscores, URL‑encoded characters decoded).

Using `--range` you can limit which episodes are fetched; the range refers to the numeric issue identifier in the URL, not the order in which they appear.
