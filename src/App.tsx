import {useEffect,useState} from 'react'
import {createRoot} from 'react-dom/client'
import {ReplayGrid} from './Charts'
import {clock} from './types'
import type {Replay} from './types'
import './style.css'

function App(){
 const [r,set]=useState<Replay>(),[index,seek]=useState<number>(),[play,run]=useState(false),[tab,select]=useState('Decision'),[path,pick]=useState(0),[choice,choose]=useState(-1),[error,fail]=useState('')
 useEffect(()=>{const ctrl=new AbortController();fetch('/api/replay'+(index===undefined?'':'?index='+index),{signal:ctrl.signal}).then(x=>{if(!x.ok) throw Error('Replay service unavailable');return x.json()}).then(set).catch(e=>{if(!ctrl.signal.aborted) {fail(String(e));run(false)}});return ()=>ctrl.abort()},[index])
 useEffect(()=>{if(!play||!r)return;if(r.index===r.last){run(false);return}const id=setTimeout(()=>seek(r.index+1),240);return ()=>clearTimeout(id)},[play,r])
 if(error||!r)return <main>{error||'Loading replay…'}</main>
 const bar=r.bars.at(-1)!,s=r.setups[choice]??r.setups.at(-1),p=s?.paths[path],q=p?.contract??r.candidate
 function move(i:number){run(false);seek(i)}
 return <main><nav><strong><i>≋</i> Options Strategy Lab</strong><span className="badge">● Replay only</span></nav>
 <div className="heading"><div><label>STRATEGY WORKSPACE</label><h1>Sweep &amp; reclaim</h1></div><span className="fixture">{r.source} · {r.engine} · {r.storage}</span></div>
 <div className="stats">{[['Underlying',r.symbol],['Last close',bar.close.toFixed(2)],['Intended hold',r.hold+' min'],['Option expiry',r.expiry]].map(([k,v])=><div key={k}><label>{k}</label><strong>{v}</strong></div>)}</div>
 <div className="workspace"><section><h2>Market structure <small>Linked charts · UTC</small></h2><ReplayGrid rows={r.bars} symbol={r.symbol}/>
 <div className="transport"><div><label>REPLAY CLOCK</label><strong>{clock(bar.time)} UTC</strong></div><button onClick={()=>{run(false);seek(undefined);choose(-1)}}>Reset</button><button disabled={!r.index} onClick={()=>move(r.index-1)}>Back</button><button disabled={r.index===r.last} onClick={()=>move(r.index+1)}>Step</button><button className="primary" disabled={r.index===r.last} onClick={()=>run(!play)}>{play?'Pause':'▶ Play'}</button><input aria-label="Replay minute" type="range" min="0" max={r.last} value={r.index} onChange={e=>move(+e.target.value)}/></div></section>
 <aside><div className="tabs">{['Decision','Ledger'].map(t=><button key={t} aria-pressed={tab===t} onClick={()=>select(t)}>{t}</button>)}</div>
 {r.setups.length>1&&<select aria-label="Setup" value={choice<0?r.setups.length-1:choice} onChange={e=>choose(+e.target.value)}>{r.setups.map((x,i)=><option key={i} value={i}>{clock(x.time)} setup</option>)}</select>}
 {s&&p?<><label>SETUP AT {clock(s.time)} UTC</label><h2>Bullish reclaim</h2><dl>{[['Swept level',s.level.toFixed(2)],['Underlying stop',s.stop.toFixed(2)],['Entry timeout',clock(s.timeout)+' UTC']].map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl><label htmlFor="path">Decision path</label><select id="path" value={path} onChange={e=>pick(+e.target.value)}>{s.paths.map((x,i)=><option key={i} value={i}>{x.entry}{x.entry==='Pass'?'':' / '+x.management}</option>)}</select>
 {tab==='Decision'?<><h3>{p.contract?'Entry quote':'Current candidate'}</h3>{q?<><strong>{r.symbol} {q.strike} C</strong><p>{q.expiry} · {clock(q.time)} UTC</p><dl>{[['Bid / ask',q.bid.toFixed(2)+' / '+q.ask.toFixed(2)],['Spread',(q.ask-q.bid).toFixed(2)],['Volume / IV',q.volume+' / '+Math.round(q.iv*100)+'%'],['Δ / Γ',q.delta+' / '+q.gamma],['Θ / ν',q.theta+' / '+q.vega]].map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl></>:<p>No eligible quote</p>}</>:<><h3>Execution ledger</h3><p>{p.status}{p.deadline?' · hold ends '+clock(p.deadline)+' UTC':''}</p>{p.events.length?p.events.map((e,i)=><p key={i}><b>{clock(e.time)}</b>　{e.label} {e.price?.toFixed(2)}</p>):<p>No executions at this time.</p>}</>}</>:<p>Scanning completed bars for a reclaim.</p>}</aside></div>
 <section className="results"><h2>Strategy comparison <small>{r.setups.length} original setup{r.setups.length===1?'':'s'}</small></h2><div className="scroll"><table><thead><tr>{['Entry','Management','Net R / setup','Missed fills','10× premium','Winners retained'].map(k=><th key={k}>{k}</th>)}</tr></thead><tbody>{s?.paths.map((x,i)=>{const all=r.setups.map(a=>a.paths[i]);return <tr key={i}><td>{x.entry}</td><td>{x.entry==='Pass'?'—':x.management}</td><td>{all.some(a=>a.net===null)?'Pending':(all.reduce((n,a)=>n+a.net!,0)/all.length).toFixed(3)+' R'}</td><td>{all.reduce((n,a)=>n+a.missed,0)}</td><td>{all.filter(a=>a.tenfold).length}</td><td>{all.filter(a=>a.retained).length}</td></tr>})}</tbody></table></div></section></main>
}
createRoot(document.getElementById('root')!).render(<App/>)
