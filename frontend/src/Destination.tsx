import {useState} from 'react'
import {useQuery} from '@tanstack/react-query'
import {Button} from './Button'

type Profile={kind?:'sftp'|'mount',enabled?:boolean,legacy?:boolean,error?:boolean,revision?:string,host?:string,user?:string,port?:number,path?:string,public?:string,fingerprint?:string,repository?:string}

export function Destination({csrf,refresh}:{csrf:string,refresh:()=>void}){
  const [remote,setRemote]=useState(true),[busy,setBusy]=useState(false),[message,setMessage]=useState('')
  const [create,setCreate]=useState(false),[copied,setCopied]=useState(false)
  async function request(data?:object):Promise<Profile>{
    const response=await fetch('/api/admin/destination',{cache:'no-store',method:data?'POST':'GET',
      signal:AbortSignal.timeout(70000),headers:data?{'X-CSRFToken':csrf,'Content-Type':'application/json'}:{},
      body:data?JSON.stringify(data):undefined})
    if(!response.ok)throw Error('Check Administrator access and password before retrying.')
    return response.json()
  }
  const q=useQuery({queryKey:['destination'],queryFn:()=>request(),retry:false,refetchOnWindowFocus:false})
  const p=q.data
  if(q.isError||p?.error)return <p role="alert">Destination service unavailable. <Button onClick={()=>q.refetch()}>Retry</Button></p>
  if(!p)return <p>Reading destination…</p>
  if(p.legacy)return <p>Mounted repository managed on this host.</p>
  const action=!p.kind?'prepare':p.repository?'enable':create?'initialize':'test'
  const name={prepare:'Prepare destination',enable:'Enable daily backup',initialize:'Create encrypted repository',test:'Test existing repository'}[action]
  return <section className="panel destination"><h2>{p.enabled?'Backup destination':'Set up a destination'}</h2>
    {p.kind&&<p>{p.kind==='mount'?'Mounted storage · /mnt/jasper-recovery/repository':p.user+'@'+p.host+' · Port '+p.port+' · '+p.path}</p>}
    {p.repository&&<p>Repository checked · {p.repository.slice(0,12)}</p>}
    {p.public&&<details open={!p.repository}><summary>SSH identity</summary>
      <label>Public key for the destination account<textarea readOnly value={p.public} onFocus={e=>e.currentTarget.select()}/></label>
      <Button type="button" onClick={async()=>{try{await navigator.clipboard.writeText(p.public!);setCopied(true)}catch{setMessage('Select and copy the public key manually.')}}}>{copied?'Copied':'Copy public key'}</Button>
      <p>Server fingerprint · {p.fingerprint}</p>
    </details>}
    {message&&<p role="alert">{message}</p>}
    {!p.enabled&&<form key={p.revision||'new'} onSubmit={async e=>{
      e.preventDefault()
      const form=e.currentTarget
      const discard=(e.nativeEvent as SubmitEvent).submitter?.getAttribute('name')==='discard'
      const fields=new FormData(form)
      if(discard&&!window.confirm('Discard this setup and its local key? Any repository already created will remain.'))return
      if(!discard&&create&&fields.get('secret')!==fields.get('confirm')){setMessage('Passphrases must match.');return}
      const payload={action:discard?'discard':action,password:fields.get('password'),revision:p.revision,
        ...discard?{}:!p.kind?remote?{kind:'sftp',host:fields.get('host'),port:Number(fields.get('port')),user:fields.get('user'),path:fields.get('path'),key:fields.get('key')}:{kind:'mount'}:
        p.repository?{independent:fields.has('independent')}:{secret:fields.get('secret'),fingerprint:fields.has('trusted')?p.fingerprint:undefined}}
      form.querySelectorAll<HTMLInputElement|HTMLTextAreaElement>('input[type=password],textarea').forEach(el=>el.value='')
      setBusy(true);setMessage('')
      try{
        const result=await request(payload)
        if(result.error)setMessage('Setup unconfirmed. Check the address, key, host fingerprint, free space, repository and passphrase. If creation was interrupted, test the existing repository before trying again.')
        setCreate(false);setCopied(false)
      }catch(error){setMessage(String(error))}
      finally{await q.refetch();refresh();setBusy(false)}
    }}><fieldset disabled={busy}>
      {!p.kind?<><label>Destination type<select value={remote?'sftp':'mount'} onChange={e=>setRemote(e.target.value==='sftp')}>
        <option value="sftp">SFTP over SSH</option><option value="mount">Mounted storage</option>
      </select></label>
      {remote?<><div className="platformFields">
        <label>Hostname or IPv4 address<input name="host" required maxLength={253}/></label>
        <label>SSH port<input name="port" type="number" defaultValue={22} min={1} max={65535} required/></label>
        <label>SSH username<input name="user" required maxLength={64}/></label>
        <label>Existing repository directory<input name="path" required placeholder="/backups/jasper" pattern="(/[a-zA-Z0-9_\-][a-zA-Z0-9_.\-]*)+" maxLength={256}/></label>
      </div>
      <details><summary>Import a key instead of generating one</summary>
        <label>Dedicated unencrypted Ed25519 private key<textarea name="key" autoComplete="off" spellCheck={false} maxLength={2048}/></label>
      </details></>:<p>Mount independent storage at /mnt/jasper-recovery and grant jasperbackup access to its repository directory.</p>}</>:
      p.repository?<><p>Daily at 02:00 business time. Capture briefly pauses access. Keep the repository passphrase separately. Destination snapshots and deletion protection are recommended.</p>
        <label><input type="checkbox" name="independent" required/> I verified storage is outside the VM and its SSD and saved the passphrase separately.</label></>:
      <>{p.public&&<label><input name="trusted" type="checkbox" required/> I installed the public key and verified the fingerprint directly with the server operator.</label>}
        <p>Testing writes and reads one small encrypted test snapshot. It contains no business data and stays in the repository.</p>
        <label><input type="checkbox" checked={create} onChange={e=>setCreate(e.target.checked)}/> Create a new encrypted repository in an empty directory</label>
        <label>Repository passphrase · 12 or more characters<input required name="secret" type="password" minLength={12} maxLength={512} autoComplete="new-password"/></label>
        {create&&<label>Repeat repository passphrase<input required name="confirm" type="password" autoComplete="new-password"/></label>}
      </>}
      <label>Administrator password<input name="password" required type="password" autoComplete="current-password"/></label>
      <Button variant="primary" type="submit">{busy?'Checking…':name}</Button>
      {p.kind&&<Button type="submit" name="discard" formNoValidate>Discard setup</Button>}
    </fieldset></form>}
  </section>
}
