import {useWebsiteDraft} from './useWebsiteDraft'
import {Tile} from './Identity'
import {useEffect, useRef, useState, type FormEvent} from 'react'
import {Link} from 'react-router-dom'
import {useQuery, useQueryClient} from '@tanstack/react-query'
import {ShieldCheck, UserPlus, UserRound} from 'lucide-react'
import { Button } from './Button'
import { InstallPanel } from './Pwa'
import {LayoutEditor, storedDashboard, type DashboardPreference, type Destination} from './DashboardSettings'
import './accounts.css'

export type Account = {
  id:string, username:string, display:string, email:string, administrator:boolean, vault_access:boolean, photo:boolean,
  status:string, created:string, last:string|null, version:number, required:boolean,
  accent?:string,motion?:string,theme:string, landing:string, activity:boolean,
  dashboard:DashboardPreference, destinations:Destination[]
}
export type Session = {setup?:boolean, production?:boolean, csrf:string, user:string|null, account:Account}
type Entry = {at:string, actor:string, action:string}
const time = (s:string|null)=>s?new Date(s).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'}):'Never'
const operations = {
  create:'Create Power User', edit:'Edit account', reset:'Reset password', require:'Require password change',
  grant_vault:'Grant vault access', remove_vault:'Remove vault access',
  revoke:'Revoke sessions', disable:'Disable account', reactivate:'Reactivate account', retire:'Retire account'
}
type Operation = keyof typeof operations

export async function accountRequest<T>(path:string,csrf?:string,body?:FormData):Promise<T>{
  const response=await fetch('/api/'+path,{method:body?'POST':'GET',body,headers:csrf?{'X-CSRFToken':csrf}:{},cache:'no-store'})
  const result=await response.json().catch(()=>null)
  if(!response.ok||!result)throw Error(result?.detail||'Request failed. Refresh and try again.')
  return result
}
export function Portrait({a}:{a:Account}){
  return a.photo?<img className="portrait" alt="" src={'/api/photo/'+a.id+'?v='+a.version}/>:<span className="portrait">{a.administrator?<ShieldCheck/>:<UserRound/>}</span>
}
function Identity({a}:{a?:Account}){
  return <>
    {!a&&<label>Username<input name="username" required maxLength={150} autoComplete="off"/></label>}
    <label>Display name<input name="display" required maxLength={100} defaultValue={a?.display}/></label>
    <label>Email (optional)<input type="email" name="email" maxLength={254} defaultValue={a?.email}/></label>
    <label>Profile photo (up to 4 MiB)<input name="photo" type="file" accept="image/png,image/jpeg,image/webp"/></label>
    {a?.photo&&<label className="tick"><input type="checkbox" name="remove" value="yes"/>Remove photo</label>}
  </>
}
function NewPassword({temporary=false}:{temporary?:boolean}){
  return <>
    <label>{temporary?'Temporary password':'New password'}<input type="password" name="password" required autoComplete="new-password" minLength={14} maxLength={1024}/></label>
    <label>Confirm password<input type="password" name="repeat" required autoComplete="new-password" minLength={14} maxLength={1024}/></label>
    <p>Use at least 14 characters. {temporary&&'Share it privately. The user must change it at sign-in.'}</p>
  </>
}
function form(e:FormEvent<HTMLFormElement>){
  e.preventDefault()
  const data=new FormData(e.currentTarget)
  if(data.has('repeat')&&data.get('repeat')!==data.get('password'))throw Error('The passwords differ.')
  data.delete('repeat')
  if(!(data.get('photo') as File)?.size)data.delete('photo')
  return data
}
const hues={business:'Business default',blue:'Jasper blue',violet:'Violet',teal:'Teal',berry:'Berry',orange:'Warm orange'}
function Appearance({a}:{a:Account}){
  const [accent,choose]=useState(a.accent||'business')
  return <div className="appearance" data-tone={accent}>
    <h2>Appearance</h2><p className="profileWarning" role="alert" hidden>Save or cancel profile edits before switching the theme.</p>
    <fieldset><legend>Theme</legend><div className="sampleGrid">
      {['System','Light','Dark'].map(mode=><label key={mode}>
        <input type="radio" aria-label={mode} name="theme" value={mode.toLowerCase()} defaultChecked={a.theme===mode.toLowerCase()}/>
        <span aria-hidden className={'miniScreen '+mode}><span><Tile size={24} of="/projects"/><Tile size={24} of="/customers"/></span><i/><b/></span>
        {mode}</label>)}
    </div></fieldset>
    <fieldset><legend>Personal accent</legend><div className="swatches">
      {Object.entries(hues).map(([key,text])=><label key={key} data-tone={key}>
        <input type="radio" aria-label={text} name="accent" value={key} checked={key===accent} onChange={()=>choose(key)}/>
        <i aria-hidden/>{text}</label>)}
    </div></fieldset>
    <fieldset><legend>Motion</legend><div className="swatches">
      {['Expressive','Gentle','Reduced'].map(mode=><label key={mode}>
        <input type="radio" aria-label={mode} name="motion" value={mode.toLowerCase()} defaultChecked={(a.motion||'expressive')===mode.toLowerCase()}/>{mode}</label>)}
    </div></fieldset>
    <small>Preview only until you save your profile. Your device’s Reduce Motion setting always takes priority.</small>
  </div>
}

export function Profile({session}:{session:Session}){
  const [snapshot,hold]=useState<Account>()
  const a=snapshot||session.account
  useWebsiteDraft(!!snapshot,true)
  const cache=useQueryClient()
  const [busy,setBusy]=useState(false),[error,fail]=useState(''),[notice,say]=useState('')
  const [epoch,reset]=useState(0)
  const [layout,setLayout]=useState<DashboardPreference>(a.dashboard)
  useEffect(()=>{setLayout(a.dashboard)},[a.dashboard])
  async function save(e:FormEvent<HTMLFormElement>,path:string){
    const node=e.currentTarget
    setBusy(true);fail('');say('')
    try{
      const d=form(e)
      if(path==='profile'){
        d.set('version',String(a.version))
        d.set('dashboard',JSON.stringify(storedDashboard(layout)))
      }
      const account=await accountRequest<Account>(path,session.csrf,d)
      if(a.required){location.replace(account.landing);return}
      if(path==='profile')hold(undefined)
      cache.setQueryData(['session'],{...session,account})
      if(path==='password')node.reset()
      say(path==='profile'?'Profile saved.':'Password changed. Other sessions have been revoked.')
    }catch(ex){
      fail(ex instanceof TypeError?'Changes not saved. Check your connection and try again.':(ex as Error).message)
    }finally{setBusy(false)}
  }
  return <section className={'identities'+(a.required?' forced':'')}>
    <p className="eyebrow">{a.username}</p><h1>{a.required?'Change your password':'Your profile'}</h1>
    {!a.required&&<form className="panel" data-profile-draft={snapshot?'true':undefined} onChange={()=>hold(a)} key={a.version+'-'+epoch} onSubmit={e=>save(e,'profile')}>
      <div className="idLine"><Portrait a={a}/><h2>{a.administrator?'Administrator':'Power User'}</h2></div>
      <div className="idFields"><Identity a={a}/>
        <label>Start after sign-in<select name="landing" defaultValue={a.landing}>{(a.destinations||[]).map(d=><option key={d.url} value={d.url}>{d.label}</option>)}</select></label>
      </div>
      <Appearance a={a}/>
      <LayoutEditor value={layout} destinations={a.destinations||[]} onChange={value=>{setLayout(value);hold(a)}}/>
      {a.version!==session.account.version&&<p role="alert">Profile changed elsewhere. Cancel to load the newer settings.</p>}
      <Button type="button" disabled={busy} onClick={()=>{hold(undefined);setLayout(session.account.dashboard);reset(epoch+1);fail('');say('')}}>Cancel</Button>
      <Button disabled={busy} variant="primary">Save profile</Button>
    </form>}
    {!a.required&&<p className="profileNoticeLink"><Link className="noticeSettingsLink" to="/notifications/settings">Notification settings</Link></p>}
    {!a.required&&<InstallPanel/>}
    {error&&<p role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
    <form className="panel" onSubmit={e=>{if(snapshot){e.preventDefault();fail('Save or cancel profile changes before changing your password.');return}void save(e,'password')}}>
      <h2>{a.required?'Choose a personal password to continue':'Change password'}</h2>
      <div className="idFields"><label>Current password<input name="current" type="password" autoComplete="current-password" required maxLength={1024}/></label>
        <NewPassword/></div>
      <Button variant="primary" disabled={busy}>Change password</Button>
    </form>
    {a.required&&<Button onClick={async()=>{await accountRequest('logout',session.csrf,new FormData());location.replace('/')}}>Sign out</Button>}
  </section>
}
function AccountHistory({a}:{a:Account}){
  const events=useQuery({queryKey:['security',a.id,a.version],queryFn:()=>accountRequest<Entry[]>('admin/history/'+a.id)})
  return <details><summary>Recent account history</summary>
    {events.isError&&<p role="alert">History unavailable.</p>}
    {events.data?.length===0&&<p>No activity since account migration.</p>}
    {events.data?.map((x,i)=><p key={i}>{time(x.at)} · {x.actor} · {x.action.replaceAll('.',' ')}</p>)}
  </details>
}
export function Admin({session}:{session:Session}){
  const list=useQuery({queryKey:['accounts'],queryFn:()=>accountRequest<Account[]>('admin/accounts')})
  const [selected,select]=useState<Account>(),[operation,choose]=useState<Operation>()
  const [busy,setBusy]=useState(false),[error,fail]=useState(''),[notice,say]=useState('')
  const dialog=useRef<HTMLDialogElement>(null)
  useEffect(()=>{if(operation)dialog.current?.showModal();else dialog.current?.close()},[operation])
  function open(op:Operation,a?:Account){select(a);choose(op);fail('');say('')}
  async function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault()
    if(!operation||busy)return
    fail('');setBusy(true)
    try{
      const d=form(e)
      d.set('action',operation)
      if(selected){d.set('id',selected.id);d.set('version',String(selected.version))}
      const result=await accountRequest<Account>('admin/manage',session.csrf,d)
      if(result.administrator){location.replace('/');return}
      choose(undefined);say(operations[operation]+' · '+result.username+' · Saved')
      await list.refetch()
    }catch(ex){fail((ex as Error).message)}finally{setBusy(false)}
  }
  return <section className="identities">
    <div className="idLine adminRoutes">
      <p className="eyebrow">Admin</p>
      <nav aria-label="Administration">
        {!session.production&&<Link to="/admin/development"><Tile of="/work" size={27}/>Development Center</Link>}
        <Link to="/admin/recovery"><Tile of="/files" size={27}/>Backup &amp; recovery</Link>
        <Link to="/admin/maintenance"><Tile of="/equipment" size={27}/>Maintenance</Link>
        <Link to="/admin/audit"><Tile of="/forms" size={27}/>Global audit</Link>
        <Link to="/admin/integrations"><Tile of="/workflows" size={27}/>Integrations</Link>
        <Link to="/admin/network"><Tile of="/websites" size={27}/>Network access</Link>
        <Link to="/system"><Tile of="/admin" size={27}/>System details</Link>
      </nav>
    </div>
    <h1 className="moduleHead"><Tile of="/admin" size={43}/>User management</h1>
    <div className="idLine"><p>Power Users can manage business records and global workflows.</p>
      <Button variant="primary" onClick={()=>open('create')}><UserPlus/>Create Power User</Button></div>
    {notice&&<p role="status">{notice}</p>}
    {list.isError?<p role="alert">Accounts unavailable. <Button onClick={()=>list.refetch()}>Retry</Button></p>:!list.data?<p>Loading accounts…</p>:list.data.map(a=>
      <article className="panel" key={a.id}>
        <div className="idLine"><Portrait a={a}/><div className="idName"><h2>{a.display}</h2><p>@{a.username} · {a.administrator?'Protected Administrator':'Power User'}</p></div>
          <strong className={'idStatus '+a.status}>{a.status}</strong></div>
        <div className="idFields"><div><small>Last sign-in</small><p>{time(a.last)}</p></div><div><small>Created</small><p>{time(a.created)}</p></div>
          {a.email&&<div><small>Email</small><p>{a.email}</p></div>}</div>
        {a.required&&a.status!=='Retired'&&<p>Password change required at next sign-in.</p>}
        {a.status!=='Retired'&&<div className="idLine">
          {a.administrator&&<Link to="/profile">Manage your profile</Link>}
          {!a.administrator&&(a.vault_access||a.status==='Active')&&
            <Button onClick={()=>open(a.vault_access?'remove_vault':'grant_vault',a)}>
              {a.vault_access?operations.remove_vault:operations.grant_vault}
            </Button>}
          {(a.administrator?['revoke']:a.status==='Disabled'?['edit','reactivate','retire']:['edit','reset','require','revoke','disable','retire']).map(key=>
            <Button key={key} onClick={()=>open(key as Operation,a)}>{operations[key as Operation]}</Button>)}
        </div>}
        <AccountHistory a={a}/>
      </article>)}
    <dialog ref={dialog} aria-labelledby="accountTitle" onCancel={e=>{e.preventDefault();if(!busy)choose(undefined)}}>
      {operation&&<form onSubmit={submit}>
        <h2 id="accountTitle">{operations[operation]}</h2>
        {selected&&<p>{selected.display} · @{selected.username}</p>}
        {['create','edit'].includes(operation)&&<Identity a={selected}/>}
        {['create','reset'].includes(operation)&&<NewPassword temporary/>}
        {!['create','edit'].includes(operation)&&<>
          {operation==='grant_vault'&&<p>Allows access to all customer credentials and expiry reminders after signing in. Unlocking requires the account password.</p>}
          {operation==='remove_vault'&&<p>Removes access to customer credentials and their expiry reminders.</p>}
          {operation.endsWith('_vault')&&<p>Push notifications will need to be set up again.</p>}
          <p>{operation==='retire' ?'Permanently remove access and reserve this username. History is preserved.':operation==='reactivate'?'Restore sign-in access to this account.':'All sessions for this account will end immediately.'}</p>
          <label className="tick"><input name="confirm" type="checkbox" required value="yes"/>I confirm this change</label></>}
        {error&&<p role="alert">{error}</p>}
        <div className="idLine"><Button type="button" disabled={busy} onClick={()=>choose(undefined)}>Cancel</Button>
          <Button variant="primary" disabled={busy}>{operations[operation]}</Button></div>
      </form>}
    </dialog>
  </section>
}
