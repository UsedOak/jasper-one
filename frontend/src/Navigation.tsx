import {createContext,useContext,useEffect,useLayoutEffect,useRef,useState,type ReactNode} from 'react'
import {Link,useLocation,useNavigationType} from 'react-router-dom'
import {LayoutDashboard,Search,Bell,Mail,Users,Target,FolderKanban,Wrench,Globe,Server,FolderOpen,
  Files,KeyRound,Workflow,BarChart3,SlidersHorizontal,ShieldCheck,BriefcaseBusiness,ArrowUpRight,type LucideIcon} from 'lucide-react'
import {Cover,Tile,Travel,type Origin} from './Identity'
import {motion,LayoutGroup} from 'motion/react'
import {ChevronRight} from 'lucide-react'
import {useQuery} from '@tanstack/react-query'
import type {Account} from './Accounts'

type Group='Daily'|'Customers and work'|'Managed assets'|'Business'|'Administration'
type Destination={
  path:string; label:string; icon:LucideIcon; group:Group; visible?:(a:Account)=>boolean
  match?:(path:string)=>boolean
}
const admin=(a:Account)=>a.administrator
const destinations:Destination[]=[
  {path:'/',label:'Overview',icon:LayoutDashboard,group:'Daily'},
  {path:'/search',label:'Search',icon:Search,group:'Daily'},
  {path:'/notifications',label:'Notifications',icon:Bell,group:'Daily'},
  {path:'/customers',label:'Customers',icon:Users,group:'Customers and work'},
  {path:'/opportunities',label:'Opportunities',icon:Target,group:'Customers and work'},
  {path:'/projects',label:'Projects',icon:FolderKanban,group:'Customers and work'},
  {path:'/service',label:'Service',icon:Wrench,group:'Customers and work'},
  {path:'/correspondence',label:'Correspondence',icon:Mail,group:'Customers and work'},
  {path:'/websites',label:'Websites',icon:Globe,group:'Managed assets'},
  {path:'/equipment',label:'Equipment',icon:Server,group:'Managed assets'},
  {path:'/files',label:'Files',icon:FolderOpen,group:'Managed assets'},
  {path:'/forms',label:'Forms',icon:Files,group:'Managed assets'},
  {path:'/vault',label:'Vault',icon:KeyRound,group:'Managed assets',visible:a=>a.vault_access},
  {path:'/business',label:'Workflows',icon:Workflow,group:'Business',match:p=>p==='/business'},
  {path:'/reports',label:'Reports',icon:BarChart3,group:'Business',visible:admin},
  {path:'/business/settings',label:'Business settings',icon:SlidersHorizontal,group:'Business',visible:admin},
  {path:'/admin',label:'Admin',icon:ShieldCheck,group:'Administration',visible:admin,
    match:p=>p==='/system'||p==='/admin'||p.startsWith('/admin/')},
]
const work:Destination={path:'/work',label:'Work',icon:BriefcaseBusiness,group:'Daily'}
const roots=['/','/work','/notifications','/search'].map(path=>path===work.path?work:destinations.find(d=>d.path===path)!)
const allowed=(account:Account)=>destinations.filter(d=>!d.visible||d.visible(account))
function current(d:Destination,p:string){
  return d.match?d.match(p):d.path===p||p.startsWith(d.path+'/')
}

type Counts={alerts:number;unread:number}
function Count({path,counts}:{path:string;counts:Counts}){
  const required=path==='/'
  const n=required?counts.alerts:path==='/notifications'?counts.unread:0
  return n>0?<span className={required?'navCount':'unreadCount'}
    aria-label={n+' '+(required?'required alert':'unread notification')+(n===1?'':'s')}>{n>99?'99+':n}</span>:null
}

export function Sidebar({account,counts}:{account:Account;counts:Counts}){
  const {pathname}=useLocation()
  const links=[destinations[0],work,...allowed(account).slice(1)]
  return <nav id="navigation" aria-label="Modules">
    {links.map((d,i)=><div key={d.path}>
      {links[i-1]?.group!==d.group&&<p className="navGroup">{d.group==='Administration'?'Platform':d.group==='Customers and work'?'Client work':d.group}</p>}
      <Link to={d.path} className={[current(d,pathname)?'active':'',d.path==='/admin'?'adminLink':''].join(' ')}
        aria-current={current(d,pathname)?'page':undefined}>
        {current(d,pathname)&&<motion.span aria-hidden className="track" layoutId="sidebarSelection"/>}
        <Tile of={d.path} size={29}/>{d.label}<Count path={d.path} counts={counts}/>
      </Link>
    </div>)}
  </nav>
}

export function Work({account}:{account:Account}){
  const links=allowed(account)
  const favorites=account.dashboard.favorites.filter(f=>account.destinations.some(d=>d.url===f.url))
  const pins=favorites.length?favorites:links.filter(x=>['/projects','/customers','/service','/files'].includes(x.path)).map(d=>({key:d.path,url:d.path,label:d.label}))
  const resume=useQuery<{project:null|{id:string,name:string,total:number,done:number,status:string}}>({
    queryKey:['resume',account.id],gcTime:0,
    queryFn:async({signal})=>{
      const r=await fetch('/api/search/library?resume=project',{cache:'no-store',signal})
      if(!r.ok)throw Error('Recent project unavailable')
      return r.json()
    }
  })
  const p=resume.isError?null:resume.data?.project
  return <section className="workHome">
    <div className="workTitle"><h1>Work</h1><Link to="/profile">Customize</Link></div>
    {!favorites.length&&<h2 className="suggested">Suggested shortcuts</h2>}
    <div className="pinDeck" aria-label={favorites.length?'Favorites':'Suggestions'}>{pins.map(f=>
      <Link key={f.key} to={f.url}><Tile of={f.url} size={56}/>{f.label}</Link>)}</div>
    <div className="launcher">
      <section>
        <h2>{p?'Pick up where you left off':'Projects'}</h2>
        {resume.isLoading?<div className="returnCard" role="status"><Cover travel pending/><p className="returnTitle">Loading recent work…</p></div>:resume.isError?
          <p role="alert">Recent work unavailable. <button onClick={()=>resume.refetch()}>Retry</button></p>:
          <Link className="returnCard" to={p?'/projects/'+p.id:'/projects'} state={{fromWork:true}}>
            <Cover seed={p?.id} travel={!!p}/>
            <div className="returnTitle">
              {p&&p.total>0?<span className="miniRing" style={{background:'conic-gradient('+(p.done===p.total?'var(--positive)':'#8350ee')+' '+(100*p.done/p.total)+'%,var(--edge) 0)'}}><b>{p.done===p.total?'✓':p.done+'/'+p.total}</b></span>:<Tile of="projects"/>}
              <span><strong>{p?.name||'Browse projects'}</strong><small>{p?p.status+(p.total?' · '+(p.done===p.total?'Checklist complete':p.done+' of '+p.total+' complete'):''):'Explore your work or start a project'}</small></span>
              <ChevronRight aria-hidden/>
            </div>
          </Link>}
      </section>
      <div>{[...new Set(links.map(d=>d.group))].filter(g=>g!=='Daily').map(group=>
        <section key={group}><h2>{group}</h2>
          <div className="workLinks">{links.filter(d=>d.group===group).map(d=>
            <Link key={d.path} to={d.path}><Tile of={d.path}/>{d.label}<ChevronRight className="go" aria-hidden/></Link>)}</div>
        </section>)}</div>
    </div>
  </section>
}

export function Roots({counts}:{counts:Counts}){
  const {pathname}=useLocation()
  const selected=roots.find(d=>current(d,pathname))||work
  const nav=useRef<HTMLElement>(null)
  useLayoutEffect(()=>{
    const bar=nav.current!
    const observer=new ResizeObserver(()=>{
      document.documentElement.style.setProperty('--root-height',bar.offsetHeight+'px')
    })
    observer.observe(bar)
    const viewport=window.visualViewport
    function keyboard(){
      bar.toggleAttribute('data-keyboard',!!viewport&&viewport.height<innerHeight*.78&&
        !!document.activeElement?.matches('input,textarea,[contenteditable]'))
    }
    viewport?.addEventListener('resize',keyboard)
    document.addEventListener('focusin',keyboard)
    return ()=>{
      observer.disconnect()
      viewport?.removeEventListener('resize',keyboard)
      document.removeEventListener('focusin',keyboard)
      document.documentElement.style.removeProperty('--root-height')
    }
  },[])
  return <nav className="rootBar" aria-label="Main" ref={nav}>
    {roots.map(d=><Link key={d.path} to={d.path} replace={pathname===d.path}
      aria-current={selected===d?'page':undefined}>
      {selected===d&&<motion.span aria-hidden layoutId="dockSelection" className="track"/>}
      <d.icon aria-hidden/>
      {d.path==='/notifications'?<>Inbox<span className="sr-only"> Notifications</span></>:d.label}
      <Count path={d.path} counts={counts}/>
    </Link>)}
  </nav>
}

// One memory per permission-bound Workspace. Never serialize query text or cache record bodies here.
const Memory=createContext<Map<string,unknown>|null>(null)
export function Journey({children}:{children:ReactNode}){
  const travel=useRef<Origin|null>(null)
  const memory=useRef(new Map<string,unknown>())
  const {pathname,hash,search}=useLocation()
  const customerTab=pathname.startsWith('/customers/')?new URLSearchParams(search).get('tab')||'summary':''
  const navigation=useNavigationType()
  useLayoutEffect(()=>{
    if(hash)return
    const store=memory.current
    const key='position'+pathname+customerTab
    const root=roots.some(d=>d.path===pathname)
    const restore=root||navigation==='POP'
    const saved=restore?store.get(key) as {y:number;item?:string;result:boolean}|undefined:undefined
    const main=document.getElementById('main-content')!
    let item:string|undefined
    let result=false
    let y=0
    function remember(){y=scrollY}
    function anchor(e:MouseEvent){
      const link=e.target instanceof Element?e.target.closest('a'):null
      if(link&&main.contains(link)&&link.origin===location.origin){
        item=customerTab?link.pathname+link.search+link.hash:link.pathname
        result=!!link.closest('.searchResult')
        remember()
      }
    }
    function stop(){observer.disconnect();updates.disconnect()}
    function place(){
      if(saved?.item){
        const el=Array.from(main.querySelectorAll<HTMLAnchorElement>(saved.result?'.searchResult a':'a')).find(a=>(customerTab?a.pathname+a.search+a.hash:a.pathname)===saved.item)
        if(!el)return
        el.focus({preventScroll:true})
      }
      window.scrollTo(0,saved?.y||0)
      remember()
      if(!saved||Math.abs(scrollY-saved.y)<2)stop()
    }
    const observer=new ResizeObserver(place)
    const updates=new MutationObserver(place)
    if(saved?.item)updates.observe(main,{childList:true,subtree:true})
    observer.observe(main)
    place()
    const timeout=setTimeout(stop,3000)
    window.addEventListener('scroll',remember)
    document.addEventListener('click',anchor,true)
    for(const event of ['wheel','touchstart','keydown','pointerdown'])window.addEventListener(event,stop)
    return ()=>{
      clearTimeout(timeout)
      stop()
      if(store.size>128)store.delete(store.keys().next().value!)
      store.set(key,{y,item,result})
      window.removeEventListener('scroll',remember)
      document.removeEventListener('click',anchor,true)
      for(const event of ['wheel','touchstart','keydown','pointerdown'])window.removeEventListener(event,stop)
    }
  },[pathname,hash,customerTab])
  return <Memory.Provider value={memory.current}><Travel.Provider value={travel}><LayoutGroup>{children}</LayoutGroup></Travel.Provider></Memory.Provider>
}

export function useRemembered<T>(key:string,initial:T){
  const store=useContext(Memory)
  const pair=useState<T>(()=>store?.has(key)?store.get(key) as T:initial)
  useEffect(()=>{store?.set(key,pair[0])},[store,key,pair[0]])
  return pair
}
