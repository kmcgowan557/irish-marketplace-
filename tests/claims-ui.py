from playwright.sync_api import sync_playwright
from pathlib import Path
src=Path('index.html').read_text()
ui=src[src.index('  const verifiedTargets'):src.index('\n',src.index('  function shopNode('))]
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':375,'height':750})
    page.set_content('<section id="adminPanel"></section>')
    page.add_script_tag(content="""
    const $=id=>document.getElementById(id), configured=true;
    let currentUser={id:'me'},requests=[];
    const supabase={rpc:async()=>({data:['["shop","Verified","Cork"]']}),
    functions:{invoke:async(_,opts)=>{
        requests.push(opts.body);
        return {data:{sent:true,rows:[{target:'["club","Test","Cork"]',status:'pending',notified:'pending',email:'test',evidence:'<img>',id:'1'}]}};
    }}};
    """+ui)
    for kind in ['shop','club']:
        page.evaluate("kind=>listingClaim(document.body,kind,'Test','Cork')",kind)
        page.get_by_text('Claim this '+kind).click()
        page.locator('textarea').fill('Official role and reference')
        page.get_by_text('Submit claim').click()
    assert len(page.evaluate('requests'))==2
    page.evaluate("listingClaim(document.body,'shop','Verified','Cork')")
    assert page.get_by_text('Verified owner').is_visible()
    page.evaluate("listingClaim(document.body,'shop','Other','Cork',{id:'1',owner_id:'other'})")
    assert page.get_by_text('Claim this shop').count()==1
    page.evaluate('reviewClaims()')
    assert page.get_by_text('Approve').is_visible() and not page.locator('img').count()
    browser.close()
    print('UI passed')
