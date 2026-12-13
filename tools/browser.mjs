import {chromium} from 'playwright-core';
import {pathToFileURL} from 'node:url';
import {readFile} from 'node:fs/promises';
import assert from 'node:assert/strict';

const browser=await chromium.launch({headless:true,channel:"chrome"});
const errors=[];
try{
 const folder=process.argv[2]||'artifacts/en';
 const p=await browser.newPage({offline:true,viewport:{width:1210,height:880}});
 // Deliberately disable real clipboard access. Assert the local manual-copy fallback instead.
 await p.addInitScript(()=>Object.defineProperty(navigator,'clipboard',{value:undefined}));
 const requests=[];
 p.on("pageerror",e=>errors.push(e.message));
 p.on("console",m=>{if(m.type()==="error")errors.push(m.text().slice(0,120));});
 p.on('request',r=>{if(!r.url().startsWith('data:'))requests.push(r.url().substring(0,100))});
 await p.goto(pathToFileURL(folder+'/index.html').href);
 await p.screenshot({path:folder+'/desktop.png',fullPage:true});
 assert.deepEqual(errors,[]);
 const demo=await p.evaluate(()=>JSON.parse(document.querySelector('#data').textContent).demo);
 if(demo){
  const value=async id=>JSON.parse(await p.locator('#'+id).textContent());
  const pair=async()=>Promise.all(['beforeValue','afterValue'].map(async id=>parseInt(await p.locator('#'+id).textContent())));
  const choose=width=>p.locator('#band button[title^="width = '+width+' "]').click();
  assert.equal(await p.locator('#band button').count(),17);
  assert.deepEqual(await pair(),[2,1]);
  if(await p.locator('html').getAttribute('lang')==='en'){
    assert.equal(await p.locator('#beforeValue').textContent(),'2 columns');
    assert.equal(await p.locator('#afterValue').textContent(),'1 column');
  }
  assert.deepEqual(await value('input'),{width:768});
  assert.equal(await p.locator('#oldTiles i').count(),4);
  assert.equal(await p.locator('#newTiles i').count(),2);
  await choose(767);assert.deepEqual(await pair(),[1,1]);
  assert.equal(await p.locator('#reducer').isVisible(),false);
  await choose(769);assert.deepEqual(await pair(),[2,2]);
  await p.locator('#back').click();
  assert.equal(await p.locator('#reducer').isVisible(),true);
  await p.locator('#shrink').press('Home');
  assert.equal(Object.keys(await value('input')).length,7);
  await p.locator('#shrink').press('End');
  assert.deepEqual(await value('input'),{width:768});
  await p.locator('#copy').click();
  assert.deepEqual(JSON.parse(await p.locator('#fallback').inputValue()),{width:768});
  await p.locator('#sample').selectOption('2');
  assert.deepEqual(await pair(),[1,1]);
  await p.locator('#back').click();
  await p.locator('#rawTitle').click();
  assert.equal((await value('all')).status,'changed');
  await p.locator('#rawTitle').click();
  console.log('Both neighbors, compact input, copy, row and original payload verified.');
 }else{
  assert.equal(await p.locator('#oldTiles').isVisible(),false);
  assert.equal(await p.locator('#newTiles').isVisible(),false);
  const changed=await p.evaluate(()=>JSON.parse(document.querySelector('#data').textContent).summary.changed);
  assert.equal(await p.locator('#back').isVisible(),Boolean(changed));
  assert.ok((await p.locator('#input').textContent()).length);
  console.log('Custom comparison with',changed,'differences.');
 }

 for(const width of [1280,940,768,390,320]){
  await p.setViewportSize({width,height:824});
  if(width===390)await p.screenshot({path:folder+'/mobile.png',fullPage:true});
  assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'overflow '+width);
 }
 console.log(requests);assert.equal(requests.length,1);
 assert.deepEqual(errors,[]);
}finally{await browser.close()}
