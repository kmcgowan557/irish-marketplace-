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

# Public directory profiles only; never export owner IDs or contact details.
import re
from urllib.parse import quote
directory=pathlib.Path('directory');directory.mkdir(exist_ok=True)
directory_keep=set()
from PIL import Image, ImageOps, ImageDraw, ImageFont
import io
def club_preview(identifier, item, image, kind='club'):
    canvas=Image.new('RGB',(1200,630),'#123d2c')
    draw=ImageDraw.Draw(canvas)
    draw.rectangle((0,610,1200,630),fill='#f58220')
    if image:
        try:
            with urllib.request.urlopen(image,timeout=15) as response:
                raw=response.read(16000001)
            if len(raw)>16000000: raise ValueError('Image too large')
            with Image.open(io.BytesIO(raw)) as original:
                logo=ImageOps.exif_transpose(original).convert('RGBA')
                logo.thumbnail((440,270),Image.Resampling.LANCZOS)
                canvas.paste(logo,((1200-logo.width)//2,55+(270-logo.height)//2),logo)
        except Exception as exc:
            print('Club image unavailable:',identifier,type(exc).__name__)
    name=str(item.get('name') or 'Hobby Club')
    fontpath='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
    size=48
    font=ImageFont.truetype(fontpath,size)
    while draw.textlength(name,font=font)>570 and size>18:
        size-=2
        font=ImageFont.truetype(fontpath,size)
    while draw.textlength(name,font=font)>570:
        name=name[:-2]+'…'
    draw.text((600,390),name,font=font,anchor='mm',fill='white')
    draw.text((600,490),'MyHobbySpace.ie',font=ImageFont.truetype(fontpath,28),anchor='mm',fill='#f58220')
    path=directory/(kind+'-'+identifier+'-preview.jpg')
    canvas.save(path,quality=90,optimize=True)
    directory_keep.add(path)
    return 'https://myhobbyspace.ie/'+path.as_posix()

for kind,table,fields,filter_query in [
    ('shop','business_shops','id,name,slug,county,category,description,logo_url,cover_url','&published=eq.true'),
    ('club','hobby_clubs','id,name,county,category,description,logo_url,photo_urls','')]:
    records=[]
    for offset in range(0,100000,500):
        req=urllib.request.Request(base+'/rest/v1/'+table+'?select='+fields+filter_query+'&order=id.asc',headers={'apikey':key,'Range':f'{offset}-{offset+499}'})
        with urllib.request.urlopen(req,timeout=30) as res: batch=json.load(res)
        records.extend(batch)
        if len(batch)<500: break
    else: raise RuntimeError('Directory limit exceeded')
    for item in records:
        identifier=str(item['id'])
        if not re.fullmatch(r'[a-zA-Z0-9-]+',identifier): continue
        path=directory/(kind+'-'+identifier+'.html')
        canonical='https://myhobbyspace.ie/'+path.as_posix()
        target='https://myhobbyspace.ie/?'+kind+'='+quote(str(item.get('slug') or identifier),safe='')
        title=e(item['name'])+' | '+e(item.get('category') or 'Hobbies')+' | '+e(item.get('county') or 'Ireland')
        desc=e(' '.join(str(item.get('description') or '').split())[:1000])
        og=''
        if kind in ('club','shop'):
            image=next((v for v in [item.get('logo_url'),*(item.get('photo_urls') or [])] if isinstance(v,str) and v.startswith(base+'/storage/v1/object/public/club-photos/')), '')
            if kind=='shop':
                image=next((v for v in [item.get('logo_url'),item.get('cover_url')] if isinstance(v,str) and v.startswith(base+'/storage/v1/object/public/')), '')
            og=f'<meta property="og:type" content="website"><meta property="og:title" content="{title}"><meta property="og:description" content="{desc}"><meta property="og:url" content="{canonical}"><meta property="og:site_name" content="MyHobbySpace.ie">'
            image=club_preview(identifier,item,image,kind)
            og+=f'<meta property="og:image" content="{e(image)}"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:type" content="image/jpeg">'
        page=f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><meta name="description" content="{desc}"><link rel="canonical" href="{canonical}">{og}</head><body style="font:16px system-ui;max-width:760px;margin:40px auto;padding:20px;color:#123d2c"><a href="https://myhobbyspace.ie/">MyHobbySpace.ie</a><h1>{title}</h1><p>{desc}</p><a href="{e(target)}">View full {kind} profile</a></body></html>'
        path.write_text(page,encoding='utf-8')
        directory_keep.add(path)
        ET.SubElement(ET.SubElement(root,'url'),'loc').text=canonical
for path in list(directory.glob('club-*-preview.jpg'))+list(directory.glob('shop-*-preview.jpg')):
    if path not in directory_keep: path.unlink()
for path in directory.glob('*.html'):
    if re.fullmatch(r'(shop|club)-[a-zA-Z0-9-]+',path.stem) and path not in directory_keep: path.unlink()
ET.ElementTree(root).write('sitemap.xml',encoding='utf-8',xml_declaration=True)

# Index upcoming public events only.
from datetime import datetime
from zoneinfo import ZoneInfo
today=datetime.now(ZoneInfo('Europe/Dublin')).date().isoformat()
event_keep=set()
for offset in range(0,100000,500):
    req=urllib.request.Request(base+'/rest/v1/hobby_events?select=id,title,event_date,county,venue,description,club_id&event_date=gte.'+today+'&order=id.asc',headers={'apikey':key,'Range':f'{offset}-{offset+499}'})
    with urllib.request.urlopen(req,timeout=30) as res: batch=json.load(res)
    for item in batch:
        identifier=str(item['id'])
        if not re.fullmatch(r'[a-zA-Z0-9-]+',identifier): continue
        path=directory/('event-'+identifier+'.html')
        canonical='https://myhobbyspace.ie/'+path.as_posix()
        target='https://myhobbyspace.ie/?club='+quote(str(item['club_id']),safe='')
        title=e(item['title'])+' | '+e(item.get('county') or 'Ireland')
        desc=e(' '.join(str(item.get('description') or '').split())[:1000])
        date=e(item['event_date'])
        venue=e(item.get('venue') or '')
        page=f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><meta name="description" content="{desc}"><link rel="canonical" href="{canonical}"></head><body style="font:16px system-ui;max-width:760px;margin:40px auto;padding:20px;color:#123d2c"><a href="https://myhobbyspace.ie/">MyHobbySpace.ie</a><h1>{title}</h1><p>Date: {date}</p><p>Venue: {venue}</p><p>{desc}</p><a href="{e(target)}">View organising club and events</a></body></html>'
        path.write_text(page,encoding='utf-8')
        event_keep.add(path)
        ET.SubElement(ET.SubElement(root,'url'),'loc').text=canonical
    if len(batch)<500: break
else: raise RuntimeError('Event limit exceeded')
for path in directory.glob('event-*.html'):
    if path not in event_keep: path.unlink()
ET.ElementTree(root).write('sitemap.xml',encoding='utf-8',xml_declaration=True)

# Starter guides with practical buying advice and direct hobby search links.
guides=[
('fishing','Fishing','Fishing','Choose tackle for the type of fishing you enjoy. Shore anglers should check rod casting ratings and reel condition; inspect rod rings for cracks and reels for corrosion. Freshwater and sea fishing have different equipment and local rules.'),
('cycling','Cycling','Cycling','Choose a bike that fits your height and riding style. When buying used, inspect the frame, brakes, tyres and drivetrain, and ask about service history and proof of ownership.'),
('photography','Photography','Photography','Check lens mount compatibility before buying a camera or lens. Inspect glass for scratches or fungus, test autofocus and controls, and ask about battery condition and included accessories.'),
('gardening','Gardening','Garden','Start with plants suited to your soil, light and available space. Inspect used tools for loose handles, rust and damaged blades. Check whether powered tools include compatible batteries or chargers.'),
('camping','Camping','Camping','Choose shelter and sleeping equipment suited to Irish weather. Check tent seams, poles and waterproofing, and inspect sleeping bags for damage or damp before buying used.')]
# Cover every homepage hobby tile, preserving existing guide URLs.
from html import unescape
tile_names=list(dict.fromkeys(unescape(v) for v in re.findall(r'data-hobby-search="([^"]+)"',pathlib.Path('index.html').read_text(encoding='utf-8'))))
existing={g[2] for g in guides}
names={'Model':'Model Railways and Model Making','3D Print':'3D Printing','Garden':'Gardening','Crafts':'Arts and Crafts','Coins':'Coin Collecting','Collectables':'Collectables'}
tips={'Photography':'Check camera and lens compatibility.','Model':'Check model scale, track gauge and controller compatibility.','3D Print':'Check build volume, filament compatibility and spare parts.','Golf':'Check club length, shaft flex and grip condition.','Gaming':'Check platform compatibility and controller condition.','Astronomy':'Choose a stable mount and suitable aperture.','Woodworking':'Check guards, tool condition and dust extraction.','Pottery':'Check clay and glaze firing temperatures.','Birdwatching':'Compare binocular magnification and weight.','LEGO':'Check set numbers and whether pieces are complete.','Tabletop Gaming':'Check edition, components and player count.','Vinyl Records':'Inspect records for scratches and check pressing details.','Darts':'Compare dart weight, grip and board condition.','Knitting':'Check yarn weight and needle sizes.','Coins':'Check authenticity, condition and provenance.','Music':'Test instruments and check condition and accessories.','Bonsai':'Choose species suited to your growing conditions.','Beekeeping Equipment':'Check hive dimensions and equipment hygiene.','Kayaking':'Choose equipment suited to your experience and water conditions.'}
for search in tile_names:
    if search in existing: continue
    name=names.get(search,search)
    slug=re.sub(r'[^a-z0-9]+','-',name.lower()).strip('-')
    advice=tips.get(search,'Compare equipment condition, suitability and compatibility before buying. Ask sellers about included accessories and check relevant local rules before taking part.')
    guides.append((slug,name,search,advice))

for slug,name,search,advice in guides:
    path=directory/('guide-'+slug+'.html')
    canonical='https://myhobbyspace.ie/'+path.as_posix()
    target='https://myhobbyspace.ie/?hobby='+quote(search,safe='')
    title=name+' equipment and hobbies in Ireland | MyHobbySpace'
    page=f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><meta name="description" content="{e(advice)}"><link rel="canonical" href="{canonical}"></head><body style="font:16px system-ui;max-width:760px;margin:40px auto;padding:20px;color:#123d2c"><a href="/">MyHobbySpace.ie</a><h1>{name} in Ireland</h1><h2>Choosing equipment</h2><p>{e(advice)}</p><p><a href="{e(target)}">Browse {name.lower()} adverts</a></p><p><a href="/hobby-services.html">Explore hobby services</a> or <a href="/">find shops and clubs on MyHobbySpace</a>.</p></body></html>'
    path.write_text(page,encoding='utf-8')
    ET.SubElement(ET.SubElement(root,'url'),'loc').text=canonical
ET.ElementTree(root).write('sitemap.xml',encoding='utf-8',xml_declaration=True)
