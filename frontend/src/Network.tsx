import {useState} from 'react'
import {useQuery, useQueryClient} from '@tanstack/react-query'
import {Area, Failure, platform} from './Platform'
import {Button} from './Button'

const labels={inkvoice:'Inkvoice', docuseal:'DocuSeal'}
type Provider=keyof typeof labels
type Network = {providers:Record<Provider,string>,revision:number, domains:string[], fixed:string[], current:string}
type Change = {provider?:Provider, action:'add'|'remove', domain:string, revision:number}

export function NetworkAccess({csrf}:{csrf:string}){
  const cache=useQueryClient()
  const [editing,edit]=useState<Provider|null>(null)
  const [providerMessage,setProviderMessage]=useState(false)
  const [site,setSite]=useState('')
  const [input,setInput]=useState('')
  const [pending,review]=useState<Change|null>(null)
  const [busy,setBusy]=useState(false)
  const [error,fail]=useState('')
  const [notice,report]=useState('')
  const q=useQuery({queryKey:['admin-network'],queryFn:()=>platform<Network>('network'),
    refetchOnWindowFocus:false,retry:false,staleTime:0})
  const d=q.data
  function propose(action:Change['action'],domain:string,provider?:Provider){
    if(!d)return
    setProviderMessage(!!provider);fail('');report('')
    review({action,provider,domain:domain.trim().toLowerCase(),revision:d.revision})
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
        cache.setQueryData(['admin-network'],data)
        if(pending.provider){
          edit(null);setSite('')
          await cache.invalidateQueries({queryKey:['integration-setup']})
        }else setInput('')
        report(pending.provider ? labels[pending.provider]+' address '+(pending.action==='add'?'saved.':'removed.') : pending.domain+(pending.action==='add'?' is now allowed.':' was removed.')+' Local health check passed.')
      }
    }catch{fail('Unable to confirm the change. Check the current list before retrying.')}
    finally{review(null);await q.refetch();setBusy(false)}
  }
  const feedback=<>
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
  </>
  const confirm=pending && <div role="group" aria-label="Review domain change">
    <p>{pending.provider
      ? (pending.action==='add'?'Approve the HTTPS destination for ':'Remove the approved address for ')+labels[pending.provider]
      : pending.action==='add'?'Allow requests to':'Stop accepting requests to'} <strong>{pending.domain}</strong>?</p>
    {pending.provider && pending.action==='add' && <p>Verify this address before sending credentials. Matching saved integrations may resume scheduled work.</p>}
    <div className="networkRow">
      <Button disabled={busy} variant="primary" onClick={apply}>{busy?'Checking…':'Apply change'}</Button>
      <Button disabled={busy} onClick={()=>review(null)}>Cancel</Button>
    </div>
  </div>
  return <Area title="Network access">
    {q.isError?<Failure retry={()=>q.refetch()}/>:!d?<p role="status">Loading addresses…</p>:<>
      <section className="panel networkPanel">
        <h2>Custom domains</h2>
        <p>Allow an exact hostname you control. Configure DNS, trusted HTTPS and your tunnel or proxy separately. Forward the original Host header.</p>
        {d.domains.length===0 && <p>No custom domains added.</p>}
        {d.domains.map(domain=><div key={domain} className="networkRow">
          <strong>{domain}</strong>
          {domain===d.current?<span>In use · sign in at another address to remove</span>:
            <Button disabled={busy || !!pending || !!editing} aria-label={'Remove '+domain} onClick={()=>propose('remove',domain)}>Remove</Button>}
        </div>)}
        {!pending && <form onSubmit={e=>{e.preventDefault();propose('add',input)}}>
          <label htmlFor="network-domain">Domain name</label>
          <div className="networkRow">
            <input id="network-domain" type="text" placeholder="office.example.com" autoComplete="off"
              autoCapitalize="none" spellCheck={false} required maxLength={253} value={input}
              disabled={busy || !!editing} onChange={e=>setInput(e.target.value)}/>
            <Button type="submit" disabled={busy || !!editing || !input.trim()}>Add domain</Button>
          </div>
        </form>}
        {!pending?.provider && confirm}
        {!providerMessage && feedback}
      </section>
      <section className="panel networkPanel">
        <h2>Provider addresses</h2>
        <p>Approve a separate HTTPS hostname for each service before adding credentials in Integrations. Leave unused services blank.</p>
        {(Object.keys(labels) as Provider[]).map(key=>{
          const address=d.providers[key], title=labels[key]
          return <div className="providerAddress" key={key}>
            <div className="networkRow">
              <strong>{title}</strong>
              <span>{address?'https://'+address:'Not configured'}</span>
              {editing!==key && <Button disabled={busy||!!editing||!!pending} onClick={()=>{
                edit(key);setSite(address);setProviderMessage(true);fail('');report('')
              }}>{address?'Edit':'Configure'} {title}</Button>}
            </div>
            {editing===key && (pending?confirm:<form onSubmit={e=>{e.preventDefault();propose('add',site,key)}}>
              <label htmlFor={key+'-host'}>{title} hostname</label>
              <div className="networkRow">
                <input id={key+'-host'} type="text" autoComplete="off" autoCapitalize="none" spellCheck={false}
                  maxLength={262} required placeholder={key==='inkvoice'?'billing.example.com':'sign.example.com'}
                  value={site} disabled={busy} onChange={e=>setSite(e.target.value)}/>
                <Button type="submit" disabled={busy||!site.trim()||site===address}>Review address</Button>
                {address && <Button type="button" disabled={busy} onClick={()=>propose('remove',address,key)}>Remove address</Button>}
                <Button type="button" disabled={busy} onClick={()=>{edit(null);fail('')}}>Cancel</Button>
              </div>
            </form>)}
          </div>
        })}
        {providerMessage && feedback}
      </section>
      <section className="panel networkPanel">
        <h2>Server-managed addresses</h2>
        <p>These stay available for local access and recovery.</p>
        {d.fixed.map((host,i)=><div key={host}><strong>{host}</strong>{i===0?' · LAN':''}{host===d.current?' · In use':''}</div>)}
      </section>
    </>}
  </Area>
}
