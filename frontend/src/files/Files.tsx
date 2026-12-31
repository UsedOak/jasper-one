import {Locations,type Place} from '../Responsibilities'
import {Tile} from '../Identity'
import {Gallery} from '../Gallery'
import {useMemo,useState,useRef,useEffect,type FormEvent} from 'react'
import {createPortal} from 'react-dom'
import {useQuery,useQueryClient} from '@tanstack/react-query'
import {Link,useLocation} from 'react-router-dom'
import {Archive,ChevronRight,CloudUpload,Download,FileText,Folder,FolderOpen,FolderPlus,
  HardDrive,LayoutGrid,List,Printer,Search,Star,Trash2,X,Check,FileSpreadsheet,RefreshCw,Image as Photo} from 'lucide-react'
import {Button} from '../Button'
import {collectFromDataTransfer,collectFromFileList,type CollectedUpload} from './collectUploadEntries'
import {message,useUploads} from './queue'
import {Select,RelationshipPicker,customerLabel,customerSearch,type CustomerOption} from '../Selection'
import {Transfers} from './Transfers'
import type {Job} from './queue'
import './files.css'

type Item={locations?:Place[],id:string,name:string,folder:boolean,category:string,parent:string|null,state:string,
  favorite:boolean,form:boolean,kind:string,size:number,current:number,generation:number,
  updated:string,created:string,pages:number,expires:string|null}
type Revision=Pick<Item,'size'|'kind'|'created'|'pages'|'expires'> & {number:number,actor:string,
  digest:string,notes:string,original:string,restored:number|null}
type Detail=Item & {links:{id:string,name:string,number:string,portrait:boolean,locations:Place[]}[],shared:boolean,history:Revision[]}
type Stats={capacity:number,free:number,disk:number,available:number,thumbnails:number,objects:number,orphan:number,
  logical:Record<string,number>,categories:Record<string,number>}
type Props={csrf:string,administrator?:boolean,forms?:boolean,customer?:{id:string,kind:string,number:string,locations?:Place[]}}
const fmt=(n=0)=>n<1024?n+' B':n<1048576?(n/1024).toFixed(1)+' KiB':n<1073741824?(n/1048576).toFixed(1)+' MiB':(n/1073741824).toFixed(2)+' GiB'
const date=(s:string)=>new Date(s).toLocaleDateString('en-US')
type Blocker={id:string,name:string,number:string,role:string}
const labels:Record<string,string>={review:'Review file locations',locations:'Edit location tags',duplicate:'Confirm new revision',edit:'Rename & categorize',copy:'Independent copy',folder:'New folder',
  existing:'Link existing',link:'Link to customer',unlink:'Remove link',archive:'Archive',trash:'Recycle',restore:'Restore',
  restoreVersion:'Restore revision',move:'Move',details:'Details',upload:'New revision',storage:'Storage',
  portrait:'Profile image',favorite:'Toggle favorite',form:'Forms library',package:'Download ZIP'}
async function request(path:string,csrf?:string,body?:unknown){
  const r=await fetch('/api/files'+path,csrf?{method:'POST',headers:{'X-CSRFToken':csrf,
    'Content-Type':'application/json'},body:JSON.stringify(body)}:{})
  if(!r.ok){
    const body=await r.json().catch(()=>null)
    throw Object.assign(Error(message(body)),{links:body?.links})
  }
  return r
}

function Storage(){
  const stats=useQuery<Stats>({queryKey:['files','storage'],queryFn:async()=> (await request('/storage')).json()})
  const s=stats.data
  if(!s)return <p role="status">{stats.error?.message||'Checking disk…'}</p>
  const list=(obj:Record<string,number>)=><dl>{Object.entries(obj).map(([k,v])=>
    <div key={k}><dt>{k}</dt><dd>{fmt(v)}</dd></div>)}</dl>
  const used=s.capacity-s.free
  const logical=s.logical.total||0
  const history=s.logical.history||0
  return <div className="fmStorage">
    <section><p className="eyebrow">Filesystem</p><h3>{fmt(s.available)} available</h3>
      <progress aria-label="Filesystem used" max={s.capacity||1} value={used}/>
      <p>{fmt(used)} used of {fmt(s.capacity)} · {fmt(s.free-s.available)} reserved</p></section>
    <section><h3>Jasper One files · {fmt(s.disk-s.orphan)}</h3>
      <p>Allocated on disk · {s.objects} unique originals</p>
      {list({'Originals':s.disk-s.thumbnails-s.orphan,'Cached thumbnails':s.thumbnails,
        'Untracked blocks':s.orphan,'Total allocated in file store':s.disk})}
      {s.orphan>0&&<p role="alert">Untracked storage needs review.</p>}</section>
    <section><h3>Logical size · {fmt(logical)}</h3>
      <p>Each revision counts once per document, regardless of customer links. Copies may share disk space.</p>
      {list({'Current versions':logical-history,'Historical revisions':history})}
      <h3>By document state</h3>
      {list({'Active':s.logical.active,'Archived':s.logical.archive,'Recycle bin':s.logical.trash})}
      <h3>By category</h3><p>State and category each group the same total, including history.</p>
      {Object.entries(s.categories).sort((a,b)=>b[1]-a[1]).map(([k,v])=><div key={k}>
        <div className="fmRow">{k}<b>{fmt(v)}</b></div>
        <progress max={logical||1} value={v} aria-label={k}/></div>)}
    </section>
  </div>
}

function Folders({folders,parent,navigate}:{folders:Item[],parent:string,navigate:(id:string)=>void}){
  const [expanded,set]=useState<Set<string>>(new Set())
  const children=new Map<string,Item[]>()
  for(const f of folders){
    const key=f.parent||''
    if(!children.has(key))children.set(key,[])
    children.get(key)!.push(f)
  }
  useEffect(()=>{
    const ancestors=new Set<string>()
    let f=folders.find(n=>n.id===parent)
    while(f?.parent){ancestors.add(f.parent);f=folders.find(n=>n.id===f?.parent)}
    set(old=>new Set([...old,...ancestors]))
  },[parent])
  function branch(key:string,level=0):React.ReactNode{
    return children.get(key)?.map(f=>{
      const open=expanded.has(f.id)
      return <div key={f.id} className={level<5?'fmBranch':''}>
        <div className="fmBranchRow">
          {children.has(f.id)?<Button aria-label={(open?'Collapse ':'Expand ')+f.name} aria-expanded={open}
            onClick={()=>{const next=new Set(expanded);if(open)next.delete(f.id);else next.add(f.id);set(next)}}>
            <ChevronRight/></Button>:<span/>}
          <Button aria-label={'Go to '+f.name} aria-pressed={parent===f.id} onClick={()=>navigate(f.id)}>{open?<FolderOpen/>:<Folder/>}{f.name}</Button>
        </div>
        {open&&branch(f.id,level+1)}
      </div>
    })
  }
  return <div className="fmTree"><p className="eyebrow">Folders</p>{branch('')}</div>
}

function Visual({item,scope}:{item:Item,scope:string}){
  const [failed,set]=useState(false)
  const Icon=item.folder?Folder:item.kind==='CSV'?FileSpreadsheet:item.pages&&item.kind!=='PDF'?Photo:FileText
  return <span className={'fmArt '+item.kind}>
    {item.pages&&!failed?<img src={'/api/files/'+item.id+'/'+item.current+'/thumb'+scope} loading="lazy" alt="" onError={()=>set(true)}/>:<Icon/>}
  </span>
}

export function Files({customer,csrf,forms,administrator}:Props){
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
  const initialPlace=customer?new URLSearchParams(location.search).get('location'):null
  const [site,filterSite]=useState(initialPlace||'')
  const [include,includeGeneral]=useState(false)
  const [linkOpen,toggleLink]=useState(false)
  const [recipient,selectRecipient]=useState<CustomerOption|null>(null)
  const [tags,tag]=useState<string[]>(initialPlace&&customer?.locations?.some(l=>l.id===initialPlace&&!l.archived)?[initialPlace]:[])
  const [assign,setAssign]=useState<string[]>([])
  const [batch,review]=useState<CollectedUpload>()
  const [overrides,override]=useState<Record<string,string[]>>({})
  const [choice,pick]=useState<CustomerOption|null>(null)
  const lookup=useMemo(()=>customerSearch(csrf),[csrf])
  const [blocked,block]=useState<Blocker[]>([])
  const [pending,resolve]=useState<Job>()
  const [dragging,drag]=useState(false)
  const [compact,density]=useState(false)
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
  function usePlaces(id?:string){
    return useQuery({queryKey:['files','places',id],enabled:!!id,queryFn:async()=>{
      const response=await fetch('/api/customers/'+id+'/intelligence?panel=places',{cache:'no-store'})
      if(!response.ok)throw Error('Cannot load locations.')
      return (await response.json()).locations as Place[]
    }})
  }
  const uploadPlaces=usePlaces(recipient?.id)
  const linkPlaces=usePlaces(choice?.id)
  const places=customer?.locations||uploadPlaces.data||[]
  const [notes,note]=useState('')
  const [expires,expire]=useState('')
  const rows=listing.data||[]
  const route=useLocation(),handled=useRef('')
  const [prompt,promptUpload]=useState(!!customer&&new URLSearchParams(route.search).has('upload')),[missing,missingRecord]=useState(false)
  useEffect(()=>{
    if(customer||!listing.data||listing.isFetching||handled.current===route.key)return
    handled.current=route.key
    const p=new URLSearchParams(route.search)
    promptUpload(p.has('upload'))
    const id=p.get('record'),row=rows.find(r=>r.id===id)
    missingRecord(!!id&&!row)
    if(row){navigate(row.parent||'',row.state);open([row])}
    if(p.has('upload'))navigate()
  },[route.key,listing.data,listing.isFetching])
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
  useEffect(()=>{pick(null);block([])
    setAssign(action==='locations'?first.locations?.map(l=>l.id)||[]:action==='existing'?tags:[])
  },[action])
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
  const flat=!!site||!global||section!=='active'||!!query||!!category
  const pool=rows.filter(r=>(!forms||r.form)&&r.state===(active?'active':section)&&
    (section!=='favorite'||r.favorite))
  const shown=pool.filter(r=>(!site||(site==='company'?!r.locations?.length:
    r.locations?.some(p=>p.id===site)||(include&&!r.locations?.length)))&&(flat||(r.parent||'')===parent)&&(!category||r.category===category)&&
    (r.name+' '+r.category+' '+r.kind).toLowerCase().includes(query.toLowerCase().trim()))
    .sort((a,b)=>Number(b.folder)-Number(a.folder)||(sort==='Modified'?b.updated.localeCompare(a.updated):
      sort==='Revision'?b.current-a.current:sort==='Size'?b.size-a.size:sort==='Type'?a.kind.localeCompare(b.kind):0)||a.name.localeCompare(b.name,'en',{numeric:true}))
  const items=Object.fromEntries(selected.map(r=>[r.id,r.generation]))
  function enqueue(data:CollectedUpload,selected:string[]){
    const owner=recipient?{customerId:recipient.id}:{}
    queue.add(data,{parent,form:forms?'yes':'no',category,notes,expires,...owner,
      ...(selected.length?{locations:JSON.stringify(selected)}:{})} as Record<string,string>)
  }
  async function collect(data:CollectedUpload){
    error('')
    try{
      if(site&&site!=='company'&&customer&&!places.some(p=>p.id===site&&!p.archived))
        throw Error('Choose an active location or clear the location filter before uploading.')
      if(recipient&&!uploadPlaces.isSuccess)throw Error('Load customer locations before uploading.')
      if(global){
        for(const path of data.folders.filter(p=>!data.files.some(f=>f.relativePath.startsWith(p+'/'))))
          await request('/change',csrf,{action:'mkdir',parent,path})
        if(data.folders.length)refresh()
      }
      if(!data.files.length&&(!data.folders.length||!global))throw Error('Choose files to upload.')
      if(data.files.length>1&&(recipient||customer)&&places.length){
        override({});review(data);open([],'review');return
      }
      enqueue(data,tags)
      note('');expire('')
    }catch(e){error(String(e))}
  }
  async function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault()
    const data=new FormData(e.currentTarget)
    error('');working(true)
    try{
      if(action==='review'&&batch){
        for(const f of batch.files)enqueue({folders:[],files:[f]},overrides[f.relativePath]||tags)
        review(undefined);note('');expire('')
      }else if(action==='duplicate'&&pending){
        queue.revise(pending,String(data.get('notes')))
      }else if(action==='existing'&&customer){
        const target=candidates.data?.find(n=>n.id===data.get('target'))
        if(!target)throw Error('Choose a file.')
        await request('/change',csrf,{action:'link',items:{[target.id]:target.generation},
          customerId:customer.id,locations:assign,confirm:true})
        refresh()
      }else if(action==='upload'){
        const file=data.get('file') as File
        queue.add(collectFromFileList([file]),{id:first.id,generation:String(first.generation),
          notes:String(data.get('notes')),expires:String(data.get('expires')),confirm:'yes'})
      }else{
        const response=await request((action==='package'?'/package':'/change')+scope,csrf,
          {...Object.fromEntries(data),action,items,
            ...(['locations','link'].includes(action)?{locations:assign,companyWide:data.has('companyWide')}:{}),customerId:choice?.id,confirm:true,version:revision?.number||version})
        if(action==='package'){
          const a=document.createElement('a')
          a.href=URL.createObjectURL(await response.blob())
          a.download='Jasper-files.zip';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),60000)
        }
        refresh()
      }
      reset()
    }catch(e){block((e as {links?:Blocker[]}).links||[]);error(String(e))}finally{working(false)}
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
  const preview=(r:Item)=>'/api/files/'+r.id+'/'+r.current+'/preview'+scope+(scope?'&':'?')+'page=1'
  const photos=shown.slice(0,limit).filter(r=>r.pages&&r.kind!=='PDF').map(r=>({photo:preview(r),name:r.name}))
  const home=global?'All files':customer?'Linked files':'Library'
  const scopes:[string,string,typeof Star][]=[['active',home,FolderOpen],['favorite','Favorites',Star],['archive','Archive',Archive]]
  if(global)scopes.push(['trash','Recycle bin',Trash2])
  return <div className="crm fm">
    {missing&&<p role="alert">Record unavailable or access denied.</p>}
    {prompt&&<div className="panel"><h2>Upload file</h2><Button onClick={()=>{promptUpload(false);input.current?.click()}}>Choose files to upload</Button><Button onClick={()=>promptUpload(false)}>Cancel</Button></div>}
    <div className="fmRow fmHeading">
      <div>{!customer&&<p className="eyebrow">{forms?'Quick launch':'Workspace'}</p>}{customer?<h2>{title}</h2>:<h1 className="moduleHead"><Tile of={forms?'/forms':'/files'} size={43}/>{title}</h1>}</div>
      {global&&administrator&&<Button onClick={()=>open([],'storage')}><HardDrive/> Storage</Button>}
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
    {!forms&&section==='active'&&<>
      {global&&<details className="fmOptions" onToggle={e=>toggleLink(e.currentTarget.open)}><summary>Link next upload to customer{recipient?' · '+recipient.name:''}</summary>
        {linkOpen&&<RelationshipPicker<CustomerOption> label="Upload customer" hint="Name, contact or reference" search={lookup} render={customerLabel}
          selected={recipient} onSelect={c=>{selectRecipient(c);tag([])}}/>}
      </details>}
      {recipient&&uploadPlaces.isFetching&&<small role="status">Loading locations…</small>}
      {site&&site!=='company'&&customer&&!places.some(p=>p.id===site&&!p.archived)&&<p role="status">Archived or unavailable location. Choose an active upload destination.</p>}
      {uploadPlaces.isError&&<Button onClick={()=>uploadPlaces.refetch()}>Retry loading locations</Button>}
      {places.some(l=>!l.archived)&&<details className="fmOptions" open={!!initialPlace}>
        <summary>Upload locations · {tags.length?places.filter(p=>tags.includes(p.id)).map(p=>p.name).join(', '):'Company-wide'}</summary>
        <Locations places={places} selected={tags} change={tag}/>
      </details>}
    </>}
    {!forms&&<div className="ciFilters">
      <select value={site} aria-label="File location" onChange={e=>{filterSite(e.target.value);more(72);select([])}}>
        <option value="">All locations</option>{customer&&<option value="company">Company-wide only</option>}
        {Array.from(new Map((customer?.locations||rows.flatMap(r=>r.locations||[])).map(p=>[p.id,p])).values()).map(p=>
          <option key={p.id} value={p.id}>{p.name} · {p.address}{p.archived?' · Archived':''}</option>)}
      </select>
      {customer&&site&&site!=='company'&&<label><input type="checkbox" checked={include} onChange={e=>includeGeneral(e.target.checked)}/> Include company-wide</label>}
    </div>}
    {section==='active'&&<details className="fmOptions"><summary>Next upload · notes &amp; expiration</summary>
      <div className="fmRow"><label>Notes for this batch<input maxLength={800} value={notes} onChange={e=>note(e.target.value)}/></label>
      <label>Expiration<input type="date" value={expires} onChange={e=>expire(e.target.value)}/></label></div>
    </details>}
    <Transfers queue={queue} revise={job=>{resolve(job);open([],'duplicate')}}
      open={async id=>{
        try{open([await (await request('/'+id+scope)).json()])}
        catch(e){error(String(e))}
      }}/>
    {!action&&alert}
    <div className={'fmLayout '+(global?'fmWide':'')}>
      <section className="fmSide">{scopes.map(([key,name,Icon])=><Button key={key} aria-pressed={section===key&&!parent}
        onClick={()=>navigate('',key)}><Icon/>{name}</Button>)}
        {global&&folders.length>0&&<Folders folders={folders} parent={parent} navigate={navigate}/>}
      </section>
      <section className={'fmMain'+(dragging?' receiving':'')}
        onDragEnter={e=>{if(section==='active'&&e.dataTransfer.types.includes('Files'))drag(true)}}
        onDragLeave={e=>{if(!(e.relatedTarget instanceof Node)||!e.currentTarget.contains(e.relatedTarget))drag(false)}}
        onDragOver={e=>e.preventDefault()} onDrop={async e=>{
        drag(false)
        e.preventDefault()
        if(section!=='active'){error('Open the active collection before dropping files.');return}
        try{await collect(await collectFromDataTransfer(e.dataTransfer))}catch{error('Cannot read this folder. Try the file picker.')}
      }}>
        {section==='active'&&<Button className="dropTarget" onClick={()=>input.current?.click()}>
          <span className="dropFolder" aria-hidden/><span>{dragging?'Release to upload':'Drop files here or browse'}</span>
        </Button>}
        <div className="fmRow fmTools">
          <label className="fmSearch"><Search/><input placeholder="Search by name or type" aria-label="Search files" value={query}
            onChange={e=>{search(e.target.value);select([])}}/></label>
          <Select aria-label="Category filter" value={category} onChange={e=>{filter(e.target.value);select([])}}>
            <option value="">All categories</option>{[...new Set(pool.map(r=>r.category).filter(Boolean))].map(c=><option key={c}>{c}</option>)}
          </Select>
          <Select aria-label="Sort files" value={sort} onChange={e=>order(e.target.value)}>
            {['Name','Modified','Size','Type','Revision'].map(s=><option key={s}>{s}</option>)}
          </Select>
          <Button aria-label="Grid view" aria-pressed={!list} onClick={()=>layout(false)}><LayoutGrid/></Button>
          <Button aria-label="List view" aria-pressed={list} onClick={()=>layout(true)}><List/></Button>
          {!list&&<Button aria-pressed={compact} onClick={()=>density(!compact)}>Compact</Button>}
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
              'Upload here or choose Link existing.':'Drop files here or use Upload.':'Try another collection or filter.'}</p></div>:
          <div className={list?'fmList':compact?'fmGrid fmCompact':'fmGrid'}>
            {list&&<div className="fmColumns">{['Name','Type','Revision','Size','Modified'].map(s=>
              <Button key={s} aria-pressed={sort===s} onClick={()=>order(s)}>{s}</Button>)}</div>}
            {shown.slice(0,limit).map(r=>{
            const picked=selected.some(s=>s.id===r.id)
            return <article key={r.id} className={'fmCard '+(picked?'picked':'')}>
              <button className="fmOpen" title={r.name} onClick={()=>r.folder&&active?navigate(r.id):open([r])} aria-label={'Open '+r.name}>
                <Visual item={r} scope={scope}/>
                <span className="fmCaption"><strong>{r.favorite&&<Star aria-label="Favorite" className="fmStar"/>}{r.name}</strong>
                  <small className="fmSummary">{r.folder?'Folder':r.kind+' · v'+r.current+' · '+fmt(r.size)}</small>
                  {!!r.locations?.length&&<small>{r.locations.map(p=>p.name+(p.archived?' · Archived':'')).join(' · ')}</small>}
                  {r.category&&<small>{r.category}</small>}</span>
                {list&&<><span className="fmCol">{r.kind}</span><span className="fmCol">{r.folder?'—':'v'+r.current}</span>
                  <span className="fmCol">{r.folder?'—':fmt(r.size)}</span><time dateTime={r.updated}>{date(r.updated)}</time></>}
              </button>
              {!!r.pages&&r.kind!=='PDF'&&<Gallery photo={preview(r)} photos={photos}/>}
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
          {blocked.map(b=><Link className="fmLink" to={'/customers/'+b.id+'?tab=files'} key={b.id} onClick={reset}>
            {b.name} · {b.number} · {b.role} · Review link <ChevronRight/></Link>)}
          {action==='duplicate'&&pending?.existing&&<>
            <h3>{pending.existing.name} · v{pending.existing.current}</h3>
            <p>Append {pending.path&&pending.path+'/'}{pending.file.name} as a new revision? All links will see the update. Earlier revisions remain available.</p>
            <label>Revision notes<textarea name="notes" maxLength={800} defaultValue={pending.fields.notes}/></label>
          </>}
          {action==='storage'?<Storage/>:action==='details'?
            details.isError?<p role="alert">{details.error.message}</p>:!detail?<p>Loading…</p>:<>
              <h3>{detail.name}</h3>
              <p>{detail.category||'Uncategorized'} · Created {date(detail.created)} · {detail.state}</p>
              {revision&&<>
                <label>Revision<Select value={revision.number} onChange={e=>{choose(Number(e.target.value));turn(1);error('')}}>
                  {detail.history.map(r=><option key={r.number} value={r.number}>v{r.number}{r.number===detail.current?' · Current':''} · {date(r.created)} · {r.actor}</option>)}
                </Select></label>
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
                  {l.number} · {l.name} · {l.locations?.length?l.locations.map(p=>p.name+(p.archived?' · Archived':'')).join(', '):'Company-wide'}{l.portrait?' · Profile image':''}<ChevronRight/></Link>)}
                {detail.shared&&<p>Shared file. Changes affect all links. Manage in Files.</p>}
              </>}
              <div className="fmRow">
                {active&&buttons(['edit'])}
                {active&&!customer&&buttons(['favorite'])}
                {active&&global&&!detail.folder&&buttons(['copy',...(detail.kind==='PDF'?['form']:[])])}
                {active&&customer&&detail.pages>0&&detail.kind!=='PDF'&&buttons(['portrait'])}
                {active&&global&&buttons(['move',...(!detail.folder?['link']:[]),'trash'])}
                {active&&customer&&buttons(['locations'])}
                {customer&&buttons(['unlink'])}
                {buttons([active?'archive':'restore'])}
              </div></>:<>
            {first&&<p>{selected.length>1?selected.length+' selected':first.name}</p>}
            {(['edit','copy','folder'].includes(action)||action==='restore'&&selected.length===1)&&
              <label>Name<input name="name" required maxLength={160} defaultValue={(action==='copy'?'Copy of ':'')+(first?.name||'')}/></label>}
            {action==='edit'&&<label>Category<input name="category" maxLength={60} defaultValue={first.category}/></label>}
            {action==='copy'&&<p>Creates a separate document from the current revision without customer links or history.</p>}
            {['copy','move','folder'].includes(action)&&<label>Destination<Select name="parent" defaultValue={parent}>
              <option value="">All files</option>{folders.filter(f=>!items[f.id]).map(f=>
                <option key={f.id} value={f.id}>{trail(f.id).map(n=>n.name).join(' / ')}</option>)}</Select></label>}
            {action==='existing'&&<><p>Link the selected document and all its revisions to {customer?.number}. Other associations remain in place.</p>
              {candidates.error?<p role="alert">{candidates.error.message}</p>:<label>Document from Files
                <Select name="target" required defaultValue=""><option value="">{candidates.isLoading?'Loading…':'Choose a document'}</option>
                  {candidates.data?.filter(n=>!n.folder&&n.state==='active'&&!byId.has(n.id)).map(n=>
                    <option key={n.id} value={n.id}>{n.name} · v{n.current} · {n.id.slice(0,8)}</option>)}
                </Select></label>}</>}
            {action==='link'&&<><RelationshipPicker<CustomerOption> label="Find customer" hint="Name, contact or reference"
              search={lookup} render={customerLabel} selected={choice} onSelect={c=>{pick(c);setAssign([])}}/>
              <p>All revisions will be accessible from this record. Existing links stay in place.</p></>}
            {action==='review'&&batch?.files.map(f=><details key={f.relativePath}><summary>{f.relativePath} · {(overrides[f.relativePath]||tags).length||'Company-wide'}</summary>
              <Locations places={places} selected={overrides[f.relativePath]||tags}
                change={ids=>override({...overrides,[f.relativePath]:ids})}/></details>)}
            {['locations','existing','link'].includes(action)&&<Locations places={customer?.locations||linkPlaces.data||[]} selected={assign} change={setAssign}/>}
            {action==='link'&&linkPlaces.isError&&<Button type="button" onClick={()=>linkPlaces.refetch()}>Retry locations</Button>}
            {action==='locations'&&!!first.locations?.length&&!assign.length&&<label><input type="checkbox" required name="companyWide"/> Remove all location tags and make this file company-wide</label>}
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
          <Button variant="primary" disabled={busy||(action==='link'&&!choice)}>{busy?'Working…':action==='upload'?'Queue revision':'Confirm'}</Button></footer>}
      </form>
    </dialog>}
    {!!printing.length&&createPortal(<div className="fmPrint">{printing.map(src=><img key={src} src={src} alt=""/>)}</div>,document.body)}
  </div>
}
