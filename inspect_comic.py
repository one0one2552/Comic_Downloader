import requests
from bs4 import BeautifulSoup

url='https://readallcomics.com/the-walking-dead-deluxe-131-2026/'
resp=requests.get(url)
print('status', resp.status_code)
s=BeautifulSoup(resp.text,'html.parser')
print('title', s.title.string)
imgs=[img.get('src') for img in s.select('div.entry-content img')]
print('images', imgs[:5])
print('entry-content HTML snippet:')
print(s.select_one('div.entry-content').prettify()[:1000])
