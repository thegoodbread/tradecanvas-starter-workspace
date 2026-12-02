import assert from 'node:assert/strict'
import {chromium} from 'playwright-core'
const base = process.env.REPLAY_URL ?? 'http://127.0.0.1:5173'
const frame = async (index='') => (await fetch(base+'/api/replay'+(index===''?'':'?index='+index))).json()
const initial = await frame()
assert.match(initial.source,/ThetaData sample/)
assert.equal(initial.last,389)
if (!process.env.REPLAY_URL) {
  assert.equal(initial.engine,'LEAN')
  assert.equal(initial.storage,'DuckDB / Parquet')
}
const final = await frame(initial.last)
const expectedStart = Date.parse('2025-08-19T13:31:00Z')/1000
assert.equal(final.bars.length,390)
for(const [i,bar] of final.bars.entries()) assert.equal(bar.time,expectedStart+i*60)
for(const s of final.setups){
  const index=(s.time-expectedStart)/60
  const before=await frame(index-1), decision=await frame(index)
  assert.ok(!before.setups.some(x=>x.time===s.time))
  assert.ok(decision.setups.some(x=>x.time===s.time))
  assert.ok(decision.chain.every(q=>q.time===s.time && q.expiry===final.expiry))
  assert.ok(decision.setups.at(-1).paths.every(p=>!p.events.length))
}
const browser=await chromium.launch({executablePath:process.env.CHROME_PATH})
try {
  const page=await browser.newPage()
  const errors=[]
  page.on('pageerror',e=>errors.push(e.message))
  await page.goto(base)
  await page.getByText('Bullish reclaim').waitFor()
  assert.ok(await page.locator('.trade-workspace canvas').count()>=4)
  await page.getByRole('button',{name:'Back',exact:true}).click()
  await page.getByText('Scanning completed bars for a reclaim.').waitFor()
  await page.getByRole('button',{name:'Step',exact:true}).click()
  await page.getByText('Bullish reclaim').waitFor()
  await page.getByRole('button',{name:'▶ Play'}).click()
  await page.waitForFunction(()=>document.querySelector('.transport .primary')?.disabled,undefined,{timeout:210000})
  await page.getByRole('button',{name:'Ledger',exact:true}).click()
  console.log(final.source,final.engine,final.storage,final.setups.length+' setups')
  console.log(await page.locator('tbody').innerText())
  assert.ok(final.setups.some(s=>s.paths.some(p=>p.contract)))
  assert.deepEqual(errors,[])
} finally {await browser.close()}
