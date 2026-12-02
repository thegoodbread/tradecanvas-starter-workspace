import assert from 'node:assert/strict'
import {chromium} from 'playwright-core'
const base = 'http://127.0.0.1:5173'
const initial = await (await fetch(base+'/api/replay')).json()
assert.equal(initial.engine, process.env.REPLAY_ENGINE === 'python' ? 'Python' : 'LEAN')
assert.equal(initial.storage, 'DuckDB / Parquet')
assert.equal(initial.index,124)
for(let i=0;i<=initial.last;i++){
  const frame=await (await fetch(base+'/api/replay?index='+i)).json()
  const now=initial.bars[0].time+i*60
  assert.equal(frame.bars.length,i+1)
  assert.equal(frame.bars.at(-1).time,now)
  assert.ok(frame.chain.every(q=>q.time===now))
  for(const setup of frame.setups) for(const path of setup.paths){
    assert.ok(path.events.every(event=>event.time<=now))
  }
}
const browser = await chromium.launch({executablePath:process.env.CHROME_PATH})
try {
  const page=await browser.newPage({viewport:{width:1600,height:1000}})
  const errors=[]
  page.on('pageerror',error=>errors.push(error.message))
  await page.goto(base)
  await page.getByText('Bullish reclaim').waitFor()
  assert.ok(await page.locator('.trade-workspace canvas').count()>=4)
  await page.getByRole('button',{name:'Back',exact:true}).click()
  await page.getByText('Scanning completed bars for a reclaim.').waitFor()
  await page.getByRole('button',{name:'Step',exact:true}).click()
  await page.getByText('Bullish reclaim').waitFor()
  await page.getByRole('button',{name:'▶ Play'}).click()
  await page.getByText('8.891 R',{exact:true}).waitFor()
  await page.getByText('9.827 R',{exact:true}).waitFor()
  await page.getByRole('button',{name:'Ledger',exact:true}).click()
  await page.getByText(/10R partial/).waitFor()
  await page.locator('#path').selectOption('1')
  await page.getByText(/Buy back 1 short/).waitFor()
  console.log(initial.engine,initial.storage,await page.locator('tbody').innerText())
  assert.deepEqual(errors,[])
} finally {await browser.close()}
