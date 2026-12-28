import {useState} from 'react'
import {useQuery} from '@tanstack/react-query'
import {Area, Failure, platform} from './Platform'
import {Button} from './Button'

type Network = {revision:number, domains:string[], fixed:string[], current:string}
type Change = {action:'add'|'remove', domain:string, revision:number}

export function NetworkAccess({csrf}:{csrf:string}){
  const [input,setInput]=useState('')
  const [pending,review]=useState<Change|null>(null)
  const [busy,setBusy]=useState(false)
  const [error,fail]=useState('')
  const [notice,report]=useState('')
  const q=useQuery({queryKey:['admin-network'],queryFn:()=>platform<Network>('network'),
    refetchOnWindowFocus:false,retry:false,staleTime:0})
  const d=q.data
  function propose(action:Change['action'],domain:string){
    if(!d)return
    fail('');report('')
    review({action,domain:domain.trim().toLowerCase(),revision:d.revision})
  }
  async function apply(){
    if(!pending || busy)return
    setBusy(true);fail('')
    try{
      const r=await fetch('/api/admin/network',{method:'POST',cache:'no-store',
        headers:{'X-CSRFToken':csrf,'Content-Type':'application/json'},
        body:JSON.stringify({...pending,confirm:true}),signal:AbortSignal.timeout(12000)})
      const data=await r.json()
      if(!r.ok) fail(data.detail || 'Unable to apply this change.')
      else {
        setInput('')
        report(pending.domain+(pending.action==='add'?' is now allowed.':' was removed.')+' Local health check passed.')
      }
    }catch{fail('Unable to confirm the change. Check the current list before retrying.')}
    finally{review(null);await q.refetch();setBusy(false)}
  }
  return <Area title="Network access">
    {q.isError?<Failure retry={()=>q.refetch()}/>:!d?<p role="status">Loading addresses…</p>:<>
      <section className="panel networkPanel">
        <h2>Custom domains</h2>
        <p>Allow an exact hostname you control. Configure DNS, trusted HTTPS and your tunnel or proxy separately. Forward the original Host header.</p>
        {d.domains.length===0 && <p>No custom domains added.</p>}
        {d.domains.map(domain=><div key={domain} className="networkRow">
          <strong>{domain}</strong>
          {domain===d.current?<span>In use · sign in at another address to remove</span>:
            <Button disabled={busy || !!pending} aria-label={'Remove '+domain} onClick={()=>propose('remove',domain)}>Remove</Button>}
        </div>)}
        {!pending && <form onSubmit={e=>{e.preventDefault();propose('add',input)}}>
          <label htmlFor="network-domain">Domain name</label>
          <div className="networkRow">
            <input id="network-domain" type="text" placeholder="office.example.com" autoComplete="off"
              autoCapitalize="none" spellCheck={false} required maxLength={253} value={input}
              disabled={busy} onChange={e=>setInput(e.target.value)}/>
            <Button type="submit" disabled={busy || !input.trim()}>Add domain</Button>
          </div>
        </form>}
        {pending && <div role="group" aria-label="Review domain change">
          <p>{pending.action==='add'?'Allow requests to':'Stop accepting requests to'} <strong>{pending.domain}</strong>?</p>
          <div className="networkRow">
            <Button disabled={busy} variant="primary" onClick={apply}>{busy?'Checking…':'Apply change'}</Button>
            <Button disabled={busy} onClick={()=>review(null)}>Cancel</Button>
          </div>
        </div>}
        {error && <p role="alert">{error}</p>}
        {notice && <p role="status">{notice}</p>}
      </section>
      <section className="panel networkPanel">
        <h2>Server-managed addresses</h2>
        <p>These stay available for local access and recovery.</p>
        {d.fixed.map((host,i)=><div key={host}><strong>{host}</strong>{i===0?' · LAN':''}{host===d.current?' · In use':''}</div>)}
      </section>
    </>}
  </Area>
}
