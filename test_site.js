// Exercise the report UI logic against a small DOM substitute. Node 18+.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm')
const nodes={},buttons=['leak','fixed','base'].map(run=>({dataset:{run},setAttribute(){}}))
const document={querySelectorAll:()=>buttons,getElementById:id=>nodes[id]??={
 replaceChildren(){this.rows=[]},
 insertRow(){const r={insertCell(){return this.lastChild={}}};this.rows.push(r);return r}
}}
const page=fs.readFileSync('public/index.html','utf8')
const external=new Set(['https://github.com/KDreynolds/TrashLoaf','https://github.com/KDreynolds/TrashLoaf/issues'])
for(const [,link] of page.matchAll(/href="([^"#]+)"/g)){
 if(external.delete(link))continue
 assert(fs.existsSync('public/'+link),link)
}
assert.equal(external.size,0,'GitHub source and feedback links are present')
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0],{document})
async function load(text){
 await nodes.upload.onchange({target:{files:[{size:text.length,text:()=>text}]}})
}
;(async()=>{
 let fixed
 for(const b of buttons){
   b.onclick()
   assert.equal(nodes.status.textContent,b.dataset.run==='fixed'?'PASS':'BLOCK')
   assert.equal(nodes.rows.rows.length,3)
   if(b.dataset.run==='fixed')fixed=nodes.raw.textContent
 }
 await load(fixed)
 assert.equal(nodes.status.textContent,'PASS')
 const legacy=JSON.parse(fixed)
 for(const schema of ['provepatch/1','proofbeam/1','proofrail/1']){
   legacy.schema=schema
   await load(JSON.stringify(legacy))
   assert.equal(nodes.status.textContent,'PASS')
   assert.equal(JSON.parse(nodes.raw.textContent).schema,schema)
 }
 await load(fixed)
 const invalid=JSON.parse(fixed)
 invalid.cases[0].actual.after=[]
 for(const bad of ['{','{}',JSON.stringify(invalid),'a'.repeat(5000001)]){
   await load(bad)
   assert(nodes.detail.textContent.includes('Import failed'))
   assert.equal(nodes.raw.textContent,fixed)
 }
 console.log('Report checks passed')
})().catch(e=>{console.error(e);process.exitCode=1})
