import {Tile} from './Identity'
import {Destination} from "./Destination"
import {useState,type ReactNode} from 'react'
import {useQuery} from '@tanstack/react-query'
import {Link,useSearchParams} from 'react-router-dom'
import {ArrowLeft} from 'lucide-react'
import {Button} from './Button'
import {useBusinessDate} from './business'
import './platform.css'

type Check={name:string,status:string,at:string|null,success:string|null,minutes:number,facts:Record<string,string|number|null>}
type Report={web:{version:string,build:string},checks:Check[],operation?:{id:string,state:string}}
type Entry={position:number,at:string,area:string,actor:string,action:string,outcome:string,record:string,reference:string,link:string}

export async function platform<T>(path:string,csrf?:string,data?:object):Promise<T>{
  const r=await fetch('/api/admin/'+path,{cache:'no-store',signal:AbortSignal.timeout(12000),
    method:csrf?'POST':'GET',headers:csrf?{'X-CSRFToken':csrf,'Content-Type':'application/json'}:{},
    body:data?JSON.stringify(data):undefined})
  if(!r.ok) throw Error(r.status===403?'Administrator access required.':r.status===409?'Request changed or already active. Review current status.':'Request unavailable. Check the selection and retry.')
  return r.json()
}

export function Area({title,children}:{title:string,children:ReactNode}){
  return <section className="systemPage identities platform">
    <Link className="backLink" to="/admin"><ArrowLeft aria-hidden size={17}/> Admin</Link>
    <h1 className="moduleHead"><Tile of="/admin" size={43}/><span>{title}</span></h1>{children}
  </section>
}
export function Failure({retry}:{retry:()=>void}){
  return <p role="alert">Evidence unavailable. Check access or use the local recovery guide. <Button onClick={retry}>Retry</Button></p>
}
function useHealth(){
  return useQuery({queryKey:['platform'],queryFn:()=>platform<Report>('platform'),retry:false,
    refetchInterval:q=>q.state.data?.operation?.state==='queued'?5000:60000})
}
const issue=(row:Check)=>!['verified','running','unconfigured'].includes(row.status)
export function AdminAttention(){
  const q=useHealth()
  const first=q.data?.checks.find(issue)
  return q.isError||first?<Link className="backLink" to="/system">System details · {q.isError?'unavailable':first?.name+' '+first?.status}</Link>:null
}

export function System({csrf,children,setup}:{csrf:string,children:ReactNode,setup?:boolean}){
  const recovery=useRecovery()
  const release=useQuery({enabled:!setup,queryKey:["development"],queryFn:()=>platform<Release>("development"),retry:false})
  const q=useHealth(), date=useBusinessDate()
  const [preview,show]=useState(''),[busy,wait]=useState(false),[error,fail]=useState('')
  async function run(action:string){
    wait(true);fail('');show('')
    try{
      const data=await platform('platform',csrf,action==='preview'?{action}:{action,id:crypto.randomUUID()})
      if(action==='preview')show(JSON.stringify(data,null,2))
      else await q.refetch()
    }catch(e){fail((e as Error).message)}finally{wait(false)}
  }
  const d=q.data
  return <Area title="System details">
    {q.isError?<Failure retry={()=>q.refetch()}/>:!d?<p role="status">Loading observations…</p>:<>
    <section className="panel"><h2>Running installation</h2>
    {!setup&&<p>Installed · {release.data?.installed?.version||"Unknown"} · {release.data?.state}</p>}
    <p>Web · {d.web.version} · {d.web.build.slice(0,12)}</p>
    <Link to="/admin/recovery">Last backup · {recovery.data?.success?date(recovery.data.success):"Unknown"} · {recovery.data?.status}</Link>
    <div className="idLine"><Button variant="primary" disabled={busy||d.operation?.state==='queued'} onClick={()=>run('refresh')}>Check again</Button>
    <Button disabled={busy} onClick={()=>run('preview')}>Preview redacted diagnostics</Button>
    <Link to="/admin/audit">Global audit</Link></div>
    {d.operation&&<Link to={'/admin/audit?operation='+d.operation.id}>Last request · {d.operation.state}</Link>}
    {error&&<p role="alert">{error}</p>}
    {preview&&<pre aria-label="Redacted diagnostics">{preview}</pre>}
    </section>
    <section className="panel"><h2>Local evidence</h2>
    {[...d.checks].sort((a,b)=>Number(issue(b))-Number(issue(a))).map(r=><details key={r.name}>
      <summary><strong>{r.name} · {r.status}</strong> {r.at&&date(r.at)}</summary>
      <p>Last success · {r.success?date(r.success):'Unknown'} · Fresh for {r.minutes} minutes</p>
      {issue(r)&&<p role="alert">{r.name==='integrity'||r.name==='storage'?'Avoid cleanup. Verify the last recovery point before repairs.':r.name==='scheduler'?'Work may be delayed. Check the workflow timer and worker.':r.name==='database'?'Check PostgreSQL locally before attempting an upgrade.':'Provider status is uncertain. Review Integrations before retrying.'}</p>}
      {r.name==='storage'&&<p>Configuration sizes are logical and included in PostgreSQL. Journal size is a dated host measurement. Other disk usage is unclassified.</p>}
      {Object.entries(r.facts).map(([k,v])=><p key={k}>{k.replaceAll('_',' ')} · {v==null?'Unknown':typeof v==='string'&&/^\d{4}-\d\d-\d\dT/.test(v)?date(v):String(v)}</p>)}
    </details>)}</section></>}
    {children}
  </Area>
}

export function Audit(){
  const [params,set]=useSearchParams(), date=useBusinessDate()
  const q=useQuery({queryKey:['audit',params.toString()],queryFn:()=>platform<{entries:Entry[],before:number|null}>('audit?'+params),retry:false})
  return <Area title="Global audit">
    <form key={params.toString()} className="panel" onSubmit={e=>{
      e.preventDefault();const next=new URLSearchParams()
      new FormData(e.currentTarget).forEach((value,k)=>{if(String(value).trim())next.set(k,String(value).trim())});set(next)
    }}>
    <div className="platformFields">{['from','to','actor','area','action','outcome','reference','operation'].map(k=>
      <label key={k}>{k==='reference'?'Customer reference or record ID':k==='operation'?'Operation ID':k}
        <input name={k} type={['from','to'].includes(k)?'date':'text'} defaultValue={params.get(k)||''}/></label>)}</div>
    <Button variant="primary">Filter audit</Button><Button type="button" onClick={()=>set({})}>Clear</Button></form>
    {q.isError?<Failure retry={()=>q.refetch()}/>:!q.data?<p>Loading history…</p>:<section className="panel">
    {!q.data.entries.length&&<p>No matching events.</p>}
    {q.data.entries.map(e=><details key={e.position}><summary>{e.action} · {e.actor} · {date(e.at)}</summary>
      <p>#{e.position} · {e.area} · Outcome {e.outcome}</p><p>{e.record}</p>
      {e.link?<Link to={e.link}>{e.reference}</Link>:<p>No available record link</p>}</details>)}
    {q.data.before&&<Button onClick={()=>set({...Object.fromEntries(params),before:String(q.data!.before)})}>Older events</Button>}
    </section>}
  </Area>
}

type Run={id:string,updated:string,state:string}
type Package={group:string,name:string,pin:string|null,installed:string|null,notice?:string,candidate?:string,severity?:string}
type Packages={items?:Package[],observed?:string}
export function ConfirmOperation({csrf,path,target,refresh,children}:{csrf:string,path:string,target:string,refresh:()=>void,children:ReactNode}){
  const [ticket,set]=useState(''), [busy,wait]=useState(false),[message,say]=useState('')
  async function send(password?:string){
    wait(true);say('')
    try{
      const result=await platform<{ticket?:string,id:string}>(path,csrf,password===undefined?{preview:target}:{ticket,password,confirmation:target})
      set(result.ticket||'')
      if(result.id){say('Requested · '+result.id);refresh()}
    }catch{set('');say('Request could not be confirmed. Check the password, current evidence and operation history before retrying.')}
    finally{wait(false)}
  }
  return <>
    {!ticket?<Button disabled={busy} onClick={()=>send()}>Review {target.replaceAll('-',' ')}</Button>:
    <form onSubmit={e=>{e.preventDefault();const password=String(new FormData(e.currentTarget).get('password'));e.currentTarget.reset();void send(password)}}>
      {children}
      <label>Current Administrator password<input type="password" name="password" autoComplete="current-password" maxLength={1024} required/></label>
      <Button type="button" disabled={busy} onClick={()=>set('')}>Cancel</Button>
      <Button variant="primary" disabled={busy}>Confirm {target.replaceAll('-',' ')}</Button>
    </form>}
    {message&&<p role="status">{message}</p>}
  </>
}
export function Runs({rows}:{rows:Run[]}){
  const date=useBusinessDate()
  return rows.length?<>{rows.map(r=><p key={r.id}><Link to={'/admin/audit?operation='+r.id}>{r.state} · {date(r.updated)}</Link></p>)}</>:<p>No requests recorded.</p>
}
export function Maintenance({csrf}:{csrf:string}){
  const q=useQuery({queryKey:['maintenance'],queryFn:()=>platform<{status:string,success?:string,runs:Run[],inventory:Packages,cached:Packages}>('maintenance'),refetchInterval:15000,retry:false})
  const d=q.data,date=useBusinessDate()
  const items=d?.inventory.items||[]
  const candidates=(list:Package[])=>list.filter(x=>x.notice).map(x=><p key={x.name+x.notice}>{x.name} · {x.severity} · {x.notice} · Review {x.candidate}</p>)
  return <Area title="Maintenance">
    {q.isError?<Failure retry={()=>q.refetch()}/>:!d?<p>Loading evidence…</p>:<>
    <section className="panel"><h2>PostgreSQL</h2><Link to="/system">Review current system checks</Link>
    <p>A retest requires evidence from the last 15 minutes. Restarts and restores require separate owner approval.</p>
    <ConfirmOperation path="maintenance" csrf={csrf} target="database-retest" refresh={()=>q.refetch()}>
      <p>Run a connection probe and verify migrations on the next cycle. No interruption or changes to business records. If verification fails, inspect PostgreSQL locally.</p>
    </ConfirmOperation>
    <Runs rows={d.runs}/></section>
    <section className="panel"><h2>Dependency advisories · {d.status}</h2>
    <p>Last successful check · {d.success?date(d.success):'Unknown'}</p>
    <p>Coverage is unknown without an exact reviewed match. Pinned versions describe the source.</p>
    {candidates(items)}
    {d.cached.observed&&<details><summary>Previous evidence · {date(d.cached.observed)}</summary>{candidates(d.cached.items||[])}</details>}
    {['runtime','os','python','npm'].map(group=><details key={group}><summary>{group} · {items.filter(x=>x.group===group).length}</summary>
      {items.filter(x=>x.group===group).map((x,i)=><p key={i}>{x.name} · Installed {x.installed||'unknown'} · Pin {x.pin||'unknown'}</p>)}
    </details>)}</section></>}
  </Area>
}

type RecoveryData={attempted?:string,retention:{keep:number,review:number},enabled:boolean,status:string,success:string|null,next:string|null,cutoff:string|null,repository:string|null,snapshot:string|null,size:number|null,verified?:{verified:string,snapshot:string},rehearsal?:{rehearsed:string,snapshot:string},runs:Run[]}
function useRecovery(){
  return useQuery({queryKey:['recovery'],queryFn:()=>platform<RecoveryData>('recovery'),retry:false,refetchInterval:60000})
}
export function Recovery({csrf}:{csrf:string}){
  const q=useRecovery(),d=q.data,date=useBusinessDate()
  return <Area title="Backup and recovery">
    {q.isError?<Failure retry={()=>q.refetch()}/>:!d?<p>Loading recovery evidence…</p>:<>
    <div className="recoveryColumns">
    <section className="panel"><h2>Independent backup · {d.status}</h2>
      {d.enabled&&<p>Last result · {d.attempted?date(d.attempted):'Unknown'}. Destination and repository checks run at capture. Verify physical independence separately.</p>}
      <p>Last successful transfer · {d.success?date(d.success):'Unknown'}</p>
      {d.cutoff&&<p>Cutoff {date(d.cutoff)} · Repository {d.repository} · Snapshot {d.snapshot} · {d.size?.toLocaleString()} bytes</p>}
      <p>Full integrity check · {d.verified?date(d.verified.verified)+' · '+d.verified.snapshot.slice(0,12):'No verified snapshot'}</p>
      <p>Restore rehearsal · {d.rehearsal?date(d.rehearsal.rehearsed)+' · '+d.rehearsal.snapshot.slice(0,12):'No independent restore recorded'}</p>
      <p>Next backup · {d.next?date(d.next):'Not scheduled'}</p>
      {!d.enabled?<p role="alert">An owner-configured independent destination is required. Keep the recovery passphrase separately.</p>:
      <ConfirmOperation path="recovery" target="backup" csrf={csrf} refresh={()=>q.refetch()}>
        <p>Save your work first. The web service and scheduler pause during capture. Transfer runs after capture. If interrupted, verify service state before retrying.</p>
      </ConfirmOperation>}
      <details><summary>Schedule and retention</summary>Daily at 02:00 business time. Weekly full verification. Keep 7 daily, 4 weekly and 6 monthly points plus protected copies. Preview · Keep {d.retention.keep}, review {d.retention.review}. Automatic pruning is disabled.</details>
    </section>
    <Destination csrf={csrf} refresh={()=>q.refetch()}/>
    </div>
    <section className="panel"><h2>Recent requests</h2><Runs rows={d.runs}/></section></>}
  </Area>
}

type Evidence={at:string,branch?:string,version?:string,build?:string,main?:string,phase?:string,tests?:string,acceptance?:string}
type Release={state:string,installed?:Evidence,published?:Evidence,worker?:Evidence,web:Evidence,activation?:Evidence,workerFresh:boolean}
export function Development({children}:{children:ReactNode}){
 const q=useQuery({queryKey:['development'],queryFn:()=>platform<Release>('development'),retry:false,refetchInterval:60000})
 const d=q.data,date=useBusinessDate()
 function row(label:string,value?:Evidence){
   return <details><summary>{label} · {value?.version||'Unknown'} {value?.phase}</summary>
     {value?<><p>{date(value.at)} · {value.branch||'Branch unknown'}</p><p>Revision · {value.build||'Unknown'}</p>
       {value.main&&<p>Observed main · {value.main}</p>}</>:<p>No local evidence.</p>}</details>
 }
 return <Area title="Development Center">
   {q.isError?<Failure retry={()=>q.refetch()}/>:!d?<p>Reading local evidence…</p>:<>
     <section className="panel"><h2>{d.state}</h2>
       {row('Installed manifest',d.installed)}{row('Web process',d.web)}
       {row(d.workerFresh?'Worker':'Worker · stale or missing',d.worker)}
       {row('Publication record',d.published)}{row('Installer',d.activation)}
       <p>Owner acceptance · {d.installed?.acceptance||'Unknown'}</p>
       <Link to="/system">System details</Link>
     </section>
     <section className="panel"><details><summary>Verification and recovery</summary>
       <p>Published test count · {d.published?.tests||'Unknown'}. Installation checks verify migrations, protected storage and the audit chain. Review the source verification register for browser scope and outstanding device checks.</p>
       <p>Stage 9 adds system checks, operation history, recovery points and backup notifications. An incomplete upgrade must stay paused. Use the same pinned build for a forward repair after reviewing the recorded step.</p>
       <Link to="/admin/recovery">Review recovery points</Link></details></section>
   </>}
   {children}
 </Area>
}
