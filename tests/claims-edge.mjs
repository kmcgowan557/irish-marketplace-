import assert from 'node:assert/strict';
import catalog from '../supabase/functions/listing-claims/catalog.js';
let handler,fail=false,emails=[],status='pending';
globalThis.Deno={env:{get:()=> 'mock'},serve:f=>handler=f};
globalThis.fetch=async (url,options)=>{
 if(url.endsWith('/user'))return Response.json({id:'uid',email_confirmed_at:'today'});
 if(url.includes('/rpc/')){
   assert.equal(JSON.parse(options.body).actor,'uid');
   return Response.json({target:catalog.values().next().value,email:'test',admins:['admin'],status,id:'1'});
 }
 if(url.includes('resend')){
   emails.push(JSON.parse(options.body).to[0]);
   return new Response('',{status:fail?500:200});
 }
 assert.equal(options.method,'PATCH');
 return Response.json({});
};
await import('../supabase/functions/listing-claims/index.js');
const send=(payload,auth=true)=>handler(new Request('https://example.org',{method:'POST',headers:auth?{Authorization:'Bearer fake'}:{},body:JSON.stringify(payload)}));
assert.equal((await send({},false)).status,401);
assert.equal((await send({action:'submit',target:'[]'})).status,400);
const payload={action:'submit',target:catalog.values().next().value};
assert.ok((await (await send(payload)).json()).sent);
assert.deepEqual(emails,['test','admin']);
for(status of ['approved','rejected']){
 assert.ok((await (await send({action:'retry'})).json()).sent);
}
assert.deepEqual(emails,['test','admin','test','test']);
fail=true;
assert.equal((await (await send({action:'retry'})).json()).sent,false);
console.log('Edge passed');
