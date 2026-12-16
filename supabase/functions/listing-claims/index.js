import catalog from './catalog.js';
const env = key => Deno.env.get(key);
const base = env('SUPABASE_URL');
const key = env('SUPABASE_SERVICE_ROLE_KEY');
const headers = {apikey:key,Authorization:'Bearer '+key,'Content-Type':'application/json'};
const cors = {'Access-Control-Allow-Origin':'*','Access-Control-Allow-Headers':'authorization, apikey, content-type, x-client-info','Cache-Control':'no-store'};
const reply = (data,status=200)=>Response.json(data,{headers:cors,status});

async function notify(row){
  const [kind,name,county]=JSON.parse(row.target);
  const title=kind+' listing for '+name+' ('+county+')';
  const pending=row.status==='pending';
  const recipients=[row.email];
  if(pending) recipients.push(...(row.admins||[]));
  for(const [index,to] of recipients.entries()){
    const response=await fetch('https://api.resend.com/emails',{
      method:'POST',headers:{Authorization:'Bearer '+env('RESEND_API_KEY'),'Content-Type':'application/json',
        'Idempotency-Key':row.id+'-'+row.status+'-'+index},
      body:JSON.stringify({from:'MyHobbySpace <alerts@myhobbyspace.ie>',to:[to],
        subject:'MyHobbySpace listing claim · '+row.status,
        text:index?'A listing claim needs independent verification. Open the Admin Dashboard at https://myhobbyspace.ie/':
          'Your claim for the '+title+' is '+row.status+'. '+(pending?'We will check your role using official contact details.':'Visit https://myhobbyspace.ie/ for the directory.')})
    });
    if(!response.ok)return false;
  }
  return (await fetch(base+'/rest/v1/listing_claims?id=eq.'+row.id+'&status=eq.'+row.status,{
    method:'PATCH',headers,body:JSON.stringify({notified:row.status})
  })).ok;
}

Deno.serve(async req=>{
  if(req.method==='OPTIONS')return new Response('ok',{headers:cors});
  if(req.method!=='POST')return reply({},405);
  try{
    const Authorization=req.headers.get('authorization');
    if(!Authorization)return reply({},401);
    const auth=await fetch(base+'/auth/v1/user',{headers:{apikey:key,Authorization}});
    if(!auth.ok)return reply({},401);
    const user=await auth.json();
    if(!user.id||!user.email_confirmed_at)return reply({},403);
    const payload=await req.json();
    if(payload.action==='submit'){
      const parts=JSON.parse(payload.target);
      if(!catalog.has(payload.target) && !(Array.isArray(parts)&&parts.length===4&&
        parts.every(x=>typeof x==='string')&&['shop','club'].includes(parts[0])&&
        /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/.test(parts[3])&&
        JSON.stringify(parts)===payload.target))return reply({},400);
    }
    const result=await fetch(base+'/rest/v1/rpc/process_listing_claim',{
      method:'POST',headers,body:JSON.stringify({actor:user.id,payload})
    });
    if(!result.ok)return reply({failed:true},403);
    const row=await result.json();
    if(payload.action==='queue')return reply({rows:row});
    return reply({sent:await notify(row).catch(()=>false)});
  }catch{return reply({},400)}
});
