import requests

resp=requests.get('https://readallcomics.com/wp-json/wp/v2/categories?slug=the-walking-dead-deluxe')
print('status', resp.status_code)
print('text', resp.text[:1000])
try:
    cats=resp.json()
    print(cats)
    if cats:
        print('id',cats[0]['id'])
        posts=requests.get(f"https://readallcomics.com/wp-json/wp/v2/posts?categories={cats[0]['id']}&per_page=5").json()
        print('posts sample keys', posts[0].keys())
        for p in posts:
            print(p['link'])
except Exception as e:
    print('json error', e)
