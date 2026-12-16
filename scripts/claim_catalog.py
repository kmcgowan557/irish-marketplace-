import re,json,pathlib
html=pathlib.Path("index.html").read_text()
rows=re.findall(r'const (rows|fishingClubDirectory|directory)=(\[\[.*?\]\]);',html)
assert len(rows)==39,len(rows)
keys=set()
for group,data in rows:
    for name,county,*rest in json.loads(data):
        keys.add(json.dumps(['shop' if group=='rows' else 'club',name,county]+(['directory',rest[0]] if group=='rows' else []),ensure_ascii=False,separators=(',',':')))
pathlib.Path('supabase/functions/listing-claims/catalog.js').write_text('export default new Set('+json.dumps(sorted(keys),ensure_ascii=False)+');\n')
