import requests
from bs4 import BeautifulSoup

url='https://readallcomics.com/category/the-walking-dead-deluxe/'
r=requests.get(url)
print(r.status_code)
s=BeautifulSoup(r.text,'html.parser')
print(s.title.string if s.title else 'no')
print('posts', len(s.select('article.post a[rel="bookmark"]')))
print('contains article?', '<article' in r.text)
print('contains entry-title?', 'entry-title' in r.text)
# search for possible post href patterns deeper
import re
anchors = re.findall(r'<a[^>]+href="(https://readallcomics.com/[^"]+)"', r.text)
print('found anchors', len(anchors))
# print a sample of anchors excluding known static resources
sample=[u for u in anchors if '/wp-content/' not in u and '/category/' not in u][:20]
print('sample anchors', sample)
