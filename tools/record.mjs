// Record the bundled report in offline Chrome for each README.
import {mkdir,writeFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {chromium} from 'playwright-core';
import gifenc from 'gifenc';
import {PNG} from 'pngjs';
const {GIFEncoder,quantize,applyPalette}=gifenc;
const browser=await chromium.launch({channel:'chrome',headless:true});
try{
  await mkdir('docs',{recursive:true});
  for (const lang of ['en','zh']){
    const page=await browser.newPage({offline:true,reducedMotion:'reduce',viewport:{width:992,height:735}});
    await page.goto(pathToFileURL('artifacts/'+lang+'/index.html').href);
    const gif=GIFEncoder();
    async function frame(delay){
      await page.evaluate(()=>Promise.all([...document.images].filter(i=>i.src).map(i=>i.decode())));
      const {data,width,height}=PNG.sync.read(await page.screenshot());
      const palette=quantize(data,256);
      gif.writeFrame(applyPalette(data,palette),width,height,{palette,delay,repeat:0});
    }
    await page.addStyleTag({content:`
      main{width:94%;padding:12px 0 5px}header,details,footer{display:none}
      .lead{margin:6px 0 14px}h1{font-size:32px;margin-bottom:3px}.slab{margin:12px 0;padding:15px 20px}
      #band{margin:8px -5px 1px}#band button{height:40px}.sampleRow{margin:11px 0}
      .pane{padding:13px 17px}.pane pre{margin:4px 0}.tiles i{height:14px}.tiles{margin-top:8px}
      #why{margin-top:9px}.progress{margin:3px 0}.num b{font-size:27px}
      #input{min-height:107px;margin:6px 0;white-space:pre-wrap;font-size:15px;line-height:1.55;padding:14px 18px}
      .slab:last-of-type{min-height:229px}#hint{font-size:13px}
    `});
    // Only compact the preview's whitespace. Every displayed value comes from the report.
    const compact=async()=>page.locator('#input').evaluate(el=>{
      el.textContent=JSON.stringify(JSON.parse(el.textContent)).replaceAll(',"',', "');
    });
    const select=async width=>{
      await page.locator('#band button[title^="width = '+width+' "]').click();
      await page.mouse.move(0,0);await compact();
    };
    await select(768);await frame(1600);
    for (const w of [767,769,768]) {await select(w);await frame(w===768?850:1000);}
    const count=Number(await page.locator('#shrink').getAttribute('max'));
    for (let i=0;i<=count;i++){
      await page.locator('#shrink').evaluate((el,x)=>{
        el.value=x;el.dispatchEvent(new Event('input'));
      },i);
      await compact();await frame(i===0?1500:i===count?900:950);
    }
    gif.finish();
    await writeFile('docs/demo-'+lang+'.gif',gif.bytes());
    console.log(lang,gif.bytes().length,'bytes');
    await page.close();
  }
}finally{await browser.close()}
