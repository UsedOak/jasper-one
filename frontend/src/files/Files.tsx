import {useState,useRef,useEffect,type FormEvent} from 'react'
import {createPortal} from 'react-dom'
import {useQuery,useQueryClient} from '@tanstack/react-query'
import {Link} from 'react-router-dom'
import {Archive,ChevronRight,CloudUpload,Download,FileText,Folder,FolderOpen,FolderPlus,
  HardDrive,LayoutGrid,List,Printer,Search,Star,Trash2,X,Check,FileSpreadsheet,RefreshCw,Image as Photo} from 'lucide-react'
import {Button} from '../Button'
import {collectFromDataTransfer,collectFromFileList,type CollectedUpload} from './collectUploadEntries'
import {message,useUploads} from './queue'
import './files.css'

type Item={id:string,name:string,folder:boolean,category:string,parent:string|null,state:string,
  favorite:boolean,form:boolean,kind:string,size:number,current:number,generation:number,
  updated:string,created:string,pages:number,expires:string|null}
type Revision=Pick<Item,'size'|'kind'|'created'|'pages'|'expires'> & {number:number,actor:string,
  digest:string,notes:string,original:string,restored:number|null}
type Detail=Item & {links:{id:string,name:string,number:string,portrait:boolean}[],shared:boolean,history:Revision[]}
type Stats={disk:number,available:number,thumbnails:number,objects:number,orphan:number,
  logical:Record<string,number>,categories:Record<string,number>}
type Props={csrf:string,forms?:boolean,customer?:{id:string,kind:string,number:string}}
const fmt=(n=0)=>n<1024?n+' B':n<1048576?(n/1024).toFixed(1)+' KiB':n<1073741824?(n/1048576).toFixed(1)+' MiB':(n/1073741824).toFixed(2)+' GiB'
const date=(s:string)=>new Date(s).toLocaleDateString('en-US')
const labels:Record<string,string>={edit:'Rename & categorize',copy:'Independent copy',folder:'New folder',
  existing:'Link existing',link:'Link to customer',unlink:'Remove link',archive:'Archive',trash:'Recycle',restore:'Restore',
  restoreVersion:'Restore revision',move:'Move',details:'Details',upload:'New revision',storage:'Storage',
  portrait:'Profile image',favorite:'Toggle favorite',form:'Forms library',package:'Download ZIP'}
async function request(path:string,csrf?:string,body?:unknown){
  const r=await fetch('/api/files'+path,csrf?{method:'POST',headers:{'X-CSRFToken':csrf,
    'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
  if(!r.ok)throw Error(message(await r.json().catch(()=>null)))
  return r
}

function Storage(){
  const stats=useQuery<Stats>({queryKey:['files','storage'],queryFn:async()=> (await request('/storage')).json()})
  const s=stats.data
  if(!s)return <p role="status">{stats.error?.message||'Checking disk…'}</p>
  const list=(obj:Record<string,number>)=><dl>{Object.entries(obj).map(([k,v])=>
    <div key={k}><dt>{k}</dt><dd>{fmt(v)}</dd></div>)}</dl>
  return <><h3>{s.objects} unique originals</h3>
    {list({'Allocated file blocks':s.disk,'Included thumbnails':s.thumbnails,'Untracked blocks':s.orphan,'Available on disk':s.available})}
    <h3>Logical bytes · includes all revisions</h3>
    {list({'All documents':s.logical.total,'Active':s.logical.active,'Archived':s.logical.archive,
      'Recycle bin':s.logical.trash,'Of which historical':s.logical.history})}
    <h3>By category</h3>{list(s.categories)}</>
}

function Visual({item,scope}:{item:Item,scope:string}){
  const [failed,set]=useState(false)
  const Icon=item.folder?Folder:item.kind==='CSV'?FileSpreadsheet:item.pages&&item.kind!=='PDF'?Photo:FileText
  return <span className={'fmArt '+item.kind}>
    {item.pages&&!failed?<img src={'/api/files/'+item.id+'/'+item.current+'/thumb'+scope} loading="lazy" alt="" onError={()=>set(true)}/>:<Icon/>}
  </span>
}

export function Files({customer,csrf,forms}:Props){
  const client=useQueryClient()
  const scope=customer?'?customer='+customer.id:''
  const global=!forms&&!customer
  const [parent,go]=useState('')
  const [section,switchTo]=useState('active')
  const [list,layout]=useState(false)
  const [query,search]=useState('')
  const [category,filter]=useState('')
  const [sort,order]=useState('Name')
  const [selected,select]=useState<Item[]>([])
  const [action,show]=useState('')
  const [failure,error]=useState('')
  const [busy,working]=useState(false)
  const [page,turn]=useState(1)
  const [version,choose]=useState(0)
  const [limit,more]=useState(72)
  const [printing,print]=useState<string[]>([])
  const dialog=useRef<HTMLDialogElement>(null)
  const input=useRef<HTMLInputElement>(null)
  const directory=useRef<HTMLInputElement>(null)
  const notice=useRef<HTMLParagraphElement>(null)
  const title=forms?'Forms & Templates':customer?'Customer files':'Files'
  const listing=useQuery<Item[]>({queryKey:['files',scope],queryFn:async()=> (await request(scope)).json()})
  const candidates=useQuery<Item[]>({queryKey:['files',''],enabled:action==='existing',
    queryFn:async()=> (await request('')).json()})
  const [notes,note]=useState('')
  const [expires,expire]=useState('')
  const rows=listing.data||[]
  const first=selected[0]
  const details=useQuery<Detail>({queryKey:['files',scope,first?.id],enabled:action==='details',
    queryFn:async()=> (await request('/'+first.id+scope)).json()})
  const detail=details.data
  const revision=detail?.history.find(r=>r.number===version)||detail?.history[0]
  const url=(mode:string,n=1)=>'/api/files/'+first.id+'/'+revision?.number+'/'+mode+scope+
    (mode==='preview'?(scope?'&':'?')+'page='+n:'')
  function refresh(){
    for(const key of ['files','customer','directory'])void client.invalidateQueries({queryKey:[key]})
  }
  const queue=useUploads(csrf,scope,refresh)
  function reset(){
    error('');show('');select([]);choose(0);turn(1)
  }
  function open(items:Item[],mode='details'){
    select(items);choose(0);turn(1);error('');show(mode)
  }
  function navigate(id='',state='active'){
    reset();go(id);switchTo(state);search('');filter('');more(72)
  }
  useEffect(()=>{
    if(action){
      dialog.current?.showModal()
      dialog.current?.querySelector('.editorBody')?.scrollTo(0,0)
    }
  },[action])
  useEffect(()=>{if(failure){notice.current?.focus();notice.current?.scrollIntoView({block:'nearest'})}},[failure])
  const active=section==='active'||section==='favorite'
  const folders=rows.filter(r=>r.folder&&r.state==='active')
  const byId=new Map(rows.map(r=>[r.id,r]))
  function trail(id:string){
    const path:Item[]=[]
    let node=byId.get(id)
    while(node){path.unshift(node);node=byId.get(node.parent||'')}
    return path
  }
  const flat=!global||section!=='active'||!!query||!!category
  const pool=rows.filter(r=>(!forms||r.form)&&r.state===(active?'active':section)&&
    (section!=='favorite'||r.favorite))
  const shown=pool.filter(r=>(flat||(r.parent||'')===parent)&&(!category||r.category===category)&&
    (r.name+' '+r.category+' '+r.kind).toLowerCase().includes(query.toLowerCase().trim()))
    .sort((a,b)=>Number(b.folder)-Number(a.folder)||(sort==='Modified'?b.updated.localeCompare(a.updated):
      sort==='Size'?b.size-a.size:sort==='Type'?a.kind.localeCompare(b.kind):0)||a.name.localeCompare(b.name,'en',{numeric:true}))
  const items=Object.fromEntries(selected.map(r=>[r.id,r.generation]))
  async function collect(data:CollectedUpload){
    error('')
    try{
      if(global){
        for(const path of data.folders.filter(p=>!data.files.some(f=>f.relativePath.startsWith(p+'/'))))
          await request('/change',csrf,{action:'mkdir',parent,path})
        if(data.folders.length)refresh()
      }
      if(!data.files.length&&(!data.folders.length||!global))throw Error('Choose files to upload.')
      queue.add(data,{parent,form:forms?'yes':'no',category,notes,expires})
      note('');expire('')
    }catch(e){error(String(e))}
  }
  async function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault()
    const data=new FormData(e.currentTarget)
    error('');working(true)
    try{
      if(action==='existing'&&customer){
        const target=candidates.data?.find(n=>n.id===data.get('target'))
        if(!target)throw Error('Choose a file.')
        await request('/change',csrf,{action:'link',items:{[target.id]:target.generation},
          number:customer.number,confirm:true})
        refresh()
      }else if(action==='upload'){
        const file=data.get('file') as File
        queue.add(collectFromFileList([file]),{id:first.id,generation:String(first.generation),
          notes:String(data.get('notes')),expires:String(data.get('expires')),confirm:'yes'})
      }else{
        const response=await request((action==='package'?'/package':'/change')+scope,csrf,
          {...Object.fromEntries(data),action,items,confirm:true,version:revision?.number||version})
        if(action==='package'){
          const a=document.createElement('a')
          a.href=URL.createObjectURL(await response.blob())
          a.download='Jasper-files.zip';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),60000)
        }
        refresh()
      }
      reset()
    }catch(e){error(String(e))}finally{working(false)}
  }
  async function printAll(){
    working(true);error('')
    try{
      const pages=[]
      for(let i=1;i<=revision!.pages;i++){
        const img=new Image()
        img.src=url('preview',i)
        await img.decode()
        pages.push(img)
      }
      print(pages.map(img=>img.src))
    }catch{error('Could not render all pages. Download the original to print.')}
    finally{working(false)}
  }
  useEffect(()=>{
    if(!printing.length)return
    const images=Array.from(document.querySelectorAll<HTMLImageElement>('.fmPrint img'))
    Promise.all(images.map(i=>i.decode())).then(()=>window.print()).catch(()=>error('Print preview unavailable.')).finally(()=>print([]))
  },[printing])
  const buttons=(names:string[])=>names.map(a=><Button type="button" key={a} onClick={()=>{error('');show(a)}}>{labels[a]}</Button>)
  const actions=()=>{
    const docs=selected.every(s=>!s.folder)
    return <>
      {selected.length===1&&buttons(['details'])}
      {buttons(['package'])}
      {active?<>{global&&buttons(['move'])}
        {global&&docs&&buttons(['link'])}
        {customer&&buttons(['unlink'])}
        {buttons(['archive'])}{global&&buttons(['trash'])}</>:buttons(['restore'])}
    </>
  }
  const alert=failure&&<p role="alert" tabIndex={-1} className="feedback" ref={notice}>{failure}</p>
  const home=global?'All files':customer?'Linked files':'Library'
  const scopes:[string,string,typeof Star][]=[['active',home,FolderOpen],['favorite','Favorites',Star],['archive','Archive',Archive]]
  if(global)scopes.push(['trash','Recycle bin',Trash2])
  return <div className="crm fm">
    <div className="fmRow fmHeading">
      <div>{!customer&&<p className="eyebrow">{forms?'Quick launch':'Workspace'}</p>}{customer?<h2>{title}</h2>:<h1>{title}</h1>}</div>
      {global&&<Button onClick={()=>open([],'storage')}><HardDrive/> Storage</Button>}
      {section==='active'&&<>
        {global&&<Button onClick={()=>open([],'folder')}><FolderPlus/> New folder</Button>}
        {customer&&<Button onClick={()=>open([],'existing')}>Link existing</Button>}
        {!forms&&<Button onClick={()=>directory.current?.click()}><Folder/> Upload folder</Button>}
        <Button variant="primary" onClick={()=>input.current?.click()}><CloudUpload/>{forms?'Add PDF':'Upload'}</Button>
      </>}
      <input hidden type="file" multiple ref={input} aria-label="Choose files" accept={forms?'.pdf':'.jpg,.jpeg,.png,.webp,.gif,.pdf,.txt,.csv'}
        onChange={e=>{void collect(collectFromFileList(e.target.files!));e.target.value=''}}/>
      <input hidden type="file" multiple ref={el=>{directory.current=el;el?.setAttribute('webkitdirectory','')}} aria-label="Choose folder"
        onChange={e=>{void collect(collectFromFileList(e.target.files!));e.target.value=''}}/>
    </div>
    {section==='active'&&<details className="fmOptions"><summary>Next upload · notes &amp; expiration</summary>
      <div className="fmRow"><label>Notes for this batch<input maxLength={800} value={notes} onChange={e=>note(e.target.value)}/></label>
      <label>Expiration<input type="date" value={expires} onChange={e=>expire(e.target.value)}/></label></div>
    </details>}
    {queue.jobs.length>0&&<section className="panel fmQueue" aria-label="Uploads">
      <header><strong>Uploads · {queue.jobs.filter(j=>j.status==='Saved').length} of {queue.jobs.length} saved</strong>
        <Button onClick={queue.clear}>Dismiss finished</Button></header>
      {queue.jobs.map(j=><div key={j.nonce} className="fmRow"><span>{j.name} · {j.status}</span>
        {j.error?<><span role="alert">{j.error}</span><input aria-label="Retry filename" defaultValue={j.name} disabled={!!j.fields.id}/>
          <Button onClick={e=>queue.retry(j,(e.currentTarget.previousElementSibling as HTMLInputElement).value)}>Retry</Button></>:
          j.status==='Saved'?<Check/>:<><progress value={j.progress} max="100"/><Button onClick={()=>queue.cancel(j)}>Cancel</Button></>}
      </div>)}
    </section>}
    {!action&&alert}
    <div className={'fmLayout '+(global?'fmWide':'')}>
      <section className="fmSide">{scopes.map(([key,name,Icon])=><Button key={key} aria-pressed={section===key&&!parent}
        onClick={()=>navigate('',key)}><Icon/>{name}</Button>)}
        {global&&folders.length>0&&<div className="fmTree"><p className="eyebrow">Folders</p>
          {folders.filter(f=>!f.parent||trail(parent).some(p=>p.id===f.parent)).map(f=>
            <Button key={f.id} aria-pressed={parent===f.id} onClick={()=>navigate(f.id)}><Folder/>{trail(f.id).map(p=>p.name).join(' / ')}</Button>)}
        </div>}
      </section>
      <section className="fmMain" onDragOver={e=>e.preventDefault()} onDrop={async e=>{
        e.preventDefault()
        if(section!=='active'){error('Open the active collection before dropping files.');return}
        try{await collect(await collectFromDataTransfer(e.dataTransfer))}catch{error('Cannot read this folder. Try the file picker.')}
      }}>
        <div className="fmRow fmTools">
          <label className="fmSearch"><Search/><input placeholder="Search by name or type" aria-label="Search files" value={query}
            onChange={e=>{search(e.target.value);select([])}}/></label>
          <select aria-label="Category filter" value={category} onChange={e=>{filter(e.target.value);select([])}}>
            <option value="">All categories</option>{[...new Set(pool.map(r=>r.category).filter(Boolean))].map(c=><option key={c}>{c}</option>)}
          </select>
          <select aria-label="Sort files" value={sort} onChange={e=>order(e.target.value)}>
            {['Name','Modified','Size','Type'].map(s=><option key={s}>{s}</option>)}
          </select>
          <Button aria-label="Grid view" aria-pressed={!list} onClick={()=>layout(false)}><LayoutGrid/></Button>
          <Button aria-label="List view" aria-pressed={list} onClick={()=>layout(true)}><List/></Button>
          <Button aria-label="Refresh files" onClick={()=>{select([]);refresh()}}><RefreshCw/></Button>
        </div>
        <div className="fmRow fmPath">
          {global&&!flat?<><Button onClick={()=>navigate()}>{home}</Button>{trail(parent).map(f=>
            <Button key={f.id} onClick={()=>navigate(f.id)}><ChevronRight/>{f.name}</Button>)}</>:
            <strong>{category||query?'Results':scopes.find(s=>s[0]===section)?.[1]}</strong>}
          {category&&<strong>{category}</strong>}
          <span>{shown.length} {shown.length===1?'item':'items'}</span>
          {shown.length>0&&<Button onClick={()=>select(selected.length?[]:shown.slice(0,Math.min(500,limit)))}>
            {selected.length?'Clear selection':'Select shown'}</Button>}
        </div>
        {!!selected.length&&!action&&<div className="fmRow fmActions"><strong>{selected.length} selected</strong>{actions()}</div>}
        {listing.isError?<p role="alert">{listing.error.message}</p>:listing.isLoading?<p role="status">Loading files…</p>:
          !shown.length?<div className="panel fmEmpty"><FolderOpen/><h3>{query||category?'No matching items':'Nothing here yet'}</h3>
            <p>{section==='active'&&!query&&!category?forms?'Add a PDF or mark one in Files for quick printing.':customer?
              'Upload here or link a document from Files using '+customer.number+'.':'Drop files here or use Upload.':'Try another collection or filter.'}</p></div>:
          <div className={list?'fmList':'fmGrid'}>{shown.slice(0,limit).map(r=>{
            const picked=selected.some(s=>s.id===r.id)
            return <article key={r.id} className={'fmCard '+(picked?'picked':'')}>
              <button className="fmOpen" onClick={()=>r.folder&&active?navigate(r.id):open([r])} aria-label={'Open '+r.name}>
                <Visual item={r} scope={scope}/>
                <span className="fmCaption"><strong>{r.favorite&&<Star aria-label="Favorite" className="fmStar"/>}{r.name}</strong>
                  <small>{r.folder?'Folder':r.kind+' · v'+r.current+' · '+fmt(r.size)}</small>
                  {r.category&&<small>{r.category}</small>}</span>
                {list&&<small>{date(r.updated)}</small>}
              </button>
              <button className="fmPick" aria-label={'Select '+r.name} aria-pressed={picked}
                onClick={()=>select(picked?selected.filter(s=>s.id!==r.id):[...selected,r])}><span>{picked&&<Check/>}</span></button>
              {forms&&<Button onClick={()=>open([r])}><Printer/>Preview &amp; print</Button>}
            </article>})}</div>}
        {shown.length>limit&&<Button onClick={()=>more(limit+72)}>Show more</Button>}
        {section==='active'&&<p className="fmHint">Drop {forms?'PDFs':'images, PDFs, TXT or CSV'} here · 64 MiB each · No credentials or configuration backups</p>}
      </section>
    </div>

    {action&&<dialog ref={dialog} aria-label={labels[action]} onCancel={e=>{e.preventDefault();if(!busy)reset()}}>
      <form onSubmit={submit} key={action}>
        <header><h2>{labels[action]}</h2><Button disabled={busy} type="button" aria-label="Close" onClick={reset}><X/></Button></header>
        <div className="editorBody">
          {alert}
          {action==='storage'?<Storage/>:action==='details'?
            details.isError?<p role="alert">{details.error.message}</p>:!detail?<p>Loading…</p>:<>
              <h3>{detail.name}</h3>
              <p>{detail.category||'Uncategorized'} · Created {date(detail.created)} · {detail.state}</p>
              {revision&&<>
                <label>Revision<select value={revision.number} onChange={e=>{choose(Number(e.target.value));turn(1);error('')}}>
                  {detail.history.map(r=><option key={r.number} value={r.number}>v{r.number}{r.number===detail.current?' · Current':''} · {date(r.created)} · {r.actor}</option>)}
                </select></label>
                {!!revision.pages&&<><img className="fmPreview" src={url('preview',page)} alt={'Preview page '+page}
                   onError={()=>error('Preview unavailable. Check access and file integrity.')}/>
                  {revision.pages>1&&<div className="fmRow"><Button type="button" disabled={page<=1} onClick={()=>turn(page-1)}>Previous</Button>
                    {page} / {revision.pages}<Button type="button" disabled={page===revision.pages} onClick={()=>turn(page+1)}>Next</Button></div>}</>}
                <div className="fmRow">
                  <Button asChild><a download href={url('download')}><Download/>Download v{revision.number}</a></Button>
                  {!!revision.pages&&<Button type="button" disabled={busy} onClick={printAll}><Printer/>{busy?'Preparing…':'Print'}</Button>}
                  {active&&buttons([revision.number===detail.current?'upload':'restoreVersion'])}
                </div>
                <p>{revision.original} · {revision.kind} · {fmt(revision.size)} · {new Date(revision.created).toLocaleString('en-US')}</p>
                {revision.restored&&<p>Restored from v{revision.restored}</p>}
                {revision.notes&&<p>{revision.notes}</p>}
                {revision.expires&&<p>Expires {date(revision.expires+'T12:00:00')}</p>}
                <details><summary>Integrity &amp; identity</summary><p>SHA-256 · {revision.digest}</p><p>Document · {detail.id}</p></details>
                {detail.links.map(l=><Link key={l.id} className="fmLink" to={'/customers/'+l.id+'?tab=files'} onClick={reset}>
                  {l.number} · {l.name}{l.portrait?' · Profile image':''}<ChevronRight/></Link>)}
                {detail.shared&&<p>Shared file. Changes affect all links. Manage in Files.</p>}
              </>}
              <div className="fmRow">
                {active&&buttons(['edit'])}
                {active&&!customer&&buttons(['favorite'])}
                {active&&global&&!detail.folder&&buttons(['copy',...(detail.kind==='PDF'?['form']:[])])}
                {active&&customer&&detail.pages>0&&detail.kind!=='PDF'&&buttons(['portrait'])}
                {active&&global&&buttons(['move',...(!detail.folder?['link']:[]),'trash'])}
                {customer&&buttons(['unlink'])}
                {buttons([active?'archive':'restore'])}
              </div></>:<>
            {first&&<p>{selected.length>1?selected.length+' selected':first.name}</p>}
            {(['edit','copy','folder'].includes(action)||action==='restore'&&selected.length===1)&&
              <label>Name<input name="name" required maxLength={160} defaultValue={(action==='copy'?'Copy of ':'')+(first?.name||'')}/></label>}
            {action==='edit'&&<label>Category<input name="category" maxLength={60} defaultValue={first.category}/></label>}
            {action==='copy'&&<p>Creates a separate document from the current revision without customer links or history.</p>}
            {['copy','move','folder'].includes(action)&&<label>Destination<select name="parent" defaultValue={parent}>
              <option value="">All files</option>{folders.filter(f=>!items[f.id]).map(f=>
                <option key={f.id} value={f.id}>{trail(f.id).map(n=>n.name).join(' / ')}</option>)}</select></label>}
            {action==='existing'&&<><p>Link the selected document and all its revisions to {customer?.number}. Other associations remain in place.</p>
              {candidates.error?<p role="alert">{candidates.error.message}</p>:<label>Document from Files
                <select name="target" required defaultValue=""><option value="">{candidates.isLoading?'Loading…':'Choose a document'}</option>
                  {candidates.data?.filter(n=>!n.folder&&n.state==='active'&&!byId.has(n.id)).map(n=>
                    <option key={n.id} value={n.id}>{n.name} · v{n.current} · {n.id.slice(0,8)}</option>)}
                </select></label>}</>}
            {action==='link'&&<><label>Customer number<input required name="number" placeholder="CUS-000042"/></label>
              <p>All revisions will be accessible from this record. Existing links stay in place.</p></>}
            {action==='unlink'&&<p>Remove from {customer?.number} only. The document and revisions remain in Files.</p>}
            {action==='portrait'&&<p>{detail?.links[0].portrait?'Remove this profile image?':'Use as the '+(customer?.kind==='Business'?'business logo':'profile photograph')+'?'}</p>}
            {action==='form'&&<p>{first.form?'Remove from':'Add to'} Forms &amp; Templates? The file remains in Files.</p>}
            {action==='upload'&&<>
              <label>New file<input required type="file" name="file"/></label>
              <label>Revision notes<textarea maxLength={800} name="notes"/></label>
              <label>Expiration<input type="date" name="expires"/></label></>}
            {action==='restoreVersion'&&<p>Append v{version} as a new revision. All intervening versions stay available.</p>}
            {action==='archive'&&<p>Hide from active views. Links and history stay available in Archive.</p>}
            {action==='trash'&&<p>Move to the recycle bin? Linked files are protected. No revision will be erased.</p>}
            {action==='package'&&<p>Export current originals and a checksum manifest. Selected folders include active descendants. Review contents and embedded metadata before sharing.</p>}
            {!customer&&first&&!['package','copy','link'].includes(action)&&<p>Changes apply everywhere these items are linked.</p>}
          </>}
        </div>
        {!['details','storage'].includes(action)&&<footer><Button type="button" disabled={busy} onClick={reset}>Cancel</Button>
          <Button variant="primary" disabled={busy}>{busy?'Working…':action==='upload'?'Queue revision':'Confirm'}</Button></footer>}
      </form>
    </dialog>}
    {!!printing.length&&createPortal(<div className="fmPrint">{printing.map(src=><img key={src} src={src} alt=""/>)}</div>,document.body)}
  </div>
}
