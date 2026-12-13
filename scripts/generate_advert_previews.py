import urllib.request, json, pathlib, html
base='https://yrvrnfhiavtgdyqkgytk.supabase.co'
key="sb_publishable_9_G8ewkYoTFOt4P94O3YMg_QpDxu94t"
url=base+'/rest/v1/listings?select=id,title,price,description,photo_url,photo_gallery&status=eq.active&moderation_hidden=eq.false&order=id.asc'
rows=[]
for offset in range(0,1000000,500):
    req=urllib.request.Request(url,headers={'apikey':key,'Range':f'{offset}-{offset+499}'})
    with urllib.request.urlopen(req,timeout=30) as res: batch=json.load(res)
    rows.extend(batch)
    if len(batch)<500: break
else: raise RuntimeError('Too many adverts')
folder=pathlib.Path('share');folder.mkdir(exist_ok=True)
e=lambda x:html.escape(str(x),quote=True)
keep=set()
for row in rows:
    id=str(int(row['id']))
    title=e(row['title'] or 'Advert')+' — €'+format(float(row['price'] or 0),'.2f')
    desc=e(' '.join((row['description'] or '').split())[:220])
    image=(row['photo_gallery'] or [row['photo_url']])[0] or ''
    image_tag='<meta property="og:image" content="'+e(image)+'">' if image.startswith('https://') else ''
    target='https://myhobbyspace.ie/?advert='+id
    canonical='https://myhobbyspace.ie/share/'+id+'.html'
    page=f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="description" content="{desc}"><link rel="canonical" href="{canonical}"><title>{title}</title><meta property="og:type" content="website"><meta property="og:title" content="{title}"><meta property="og:description" content="{desc}"><meta property="og:url" content="{canonical}"><meta property="og:site_name" content="MyHobbySpace.ie">{image_tag}</head><body><h1>{title}</h1><p>{desc}</p><a href="{target}">View advert on MyHobbySpace.ie</a></body></html>'
    path=folder/(id+'.html');path.write_text(page,encoding='utf-8');keep.add(path)
for path in folder.glob('*.html'):
    if path.stem.isdigit() and path not in keep: path.unlink()

# Publish only currently public advert pages in the sitemap.
import xml.etree.ElementTree as ET
root=ET.Element('urlset',xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
for address in ['https://myhobbyspace.ie/','https://myhobbyspace.ie/hobby-services.html']+['https://myhobbyspace.ie/share/'+p.name for p in sorted(keep)]:
    ET.SubElement(ET.SubElement(root,'url'),'loc').text=address
ET.ElementTree(root).write('sitemap.xml',encoding='utf-8',xml_declaration=True)
