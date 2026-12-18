// Run against an isolated local instance. Two replay records are created; leave the real work alone.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');

/* A browser smoke test is the final sanity check, not another benchmark. */ async function run() {
  const url = new URL(process.env.B198_URL || 'http://127.0.0.1:8000/');
  assert.equal(url.hostname, '127.0.0.1');
  const browser = await chromium.launch({executablePath:process.env.CHROME_BIN, headless:true});
  try {
    const page = await browser.newPage({viewport:{width:1380,height:960}});
    page.setDefaultTimeout(18000);
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.goto(url.href);
    await page.waitForSelector('.trace');
    assert.equal(await page.locator('.trace').count(), 5);
    await page.waitForFunction(()=>document.querySelector('#chart').naturalWidth>0);
    for(const [name,count] of [['sustained',2],['verification',12],['',12]]) {
      await page.selectOption('#campaign',name);
      await page.waitForFunction(([n,size])=>document.querySelectorAll('tbody tr').length===size &&
        document.querySelector('#notes').innerText.startsWith(n),[name==='sustained'?'60 seconds':name?'Same':'Two',count]);
    }
    /* Exercise both write paths and download the actual evidence. */ const register = page.locator('#register');
    for(const mode of ['sync','async']){
      const previous = await register.evaluate(s=>s.value);
      await page.selectOption('#mode',mode);
      await page.fill('#duration','2');
      await page.click('#start');
      await page.waitForFunction(before=>document.querySelector('#register').value!==before &&
        document.querySelector('#health').innerText.startsWith('Complete'),previous);
      await page.click('#verify');
      await page.waitForFunction(()=>document.querySelector('#verdict').innerText.includes('424 of 424'));
      console.log(mode,await page.innerText('#verdict'));
      const key = await register.inputValue();
      for(const id of ['inspection','export']) {
        const [file]=await Promise.all([page.waitForEvent('download'),page.click('#'+id)]);
        const content=await fs.readFile(await file.path(),'utf8');
        assert.ok(file.suggestedFilename().includes(key));
        if(id==='inspection'){
          const report=JSON.parse(content);
          assert.equal(report.disposition,'Matched');
          assert.equal(report.matched,424);
          assert.equal(report.run.config.mode,mode);
        } else {
          const rows=content.trim().split(/\r?\n/);
          assert.equal(rows.length,425);
          assert.ok(rows.slice(1).every(row=>row.startsWith(key+',final,')));
        }
      }
    }
    /* Now check the small screen. No need for the phone to become a horizontal conveyor belt. */ await page.evaluate(()=>window.scrollTo(0,0));
    if(process.env.B198_CAPTURE)await page.screenshot({path:process.env.B198_CAPTURE,fullPage:true});
    await page.setViewportSize({width:390,height:844});
    const width=await page.evaluate(()=>document.documentElement.scrollWidth);
    console.log('Mobile page width',width);
    assert.equal(width,390);
    assert.deepEqual(errors,[]);
  } finally {await browser.close()}
}
run().catch(error=>{console.error(error);process.exitCode=1});
