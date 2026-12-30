import {createContext,useContext,useEffect,useLayoutEffect,useRef,useState,type ReactNode} from 'react'
import {Link,useLocation,useNavigationType} from 'react-router-dom'
import {LayoutDashboard,Search,Bell,Users,Target,FolderKanban,Wrench,Globe,Server,FolderOpen,
  Files,KeyRound,Workflow,BarChart3,SlidersHorizontal,ShieldCheck,BriefcaseBusiness,ArrowUpRight,type LucideIcon} from 'lucide-react'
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
  const links=allowed(account)
  return <nav id="navigation" aria-label="Modules">
    {links.map((d,i)=><div key={d.path}>
      {links[i-1]?.group!==d.group&&<p className="navGroup">{d.group==='Administration'?'Platform':d.group==='Customers and work'?'Client work':d.group}</p>}
      <Link to={d.path} className={[current(d,pathname)?'active':'',d.path==='/admin'?'adminLink':''].join(' ')}
        aria-current={current(d,pathname)?'page':undefined}>
        <d.icon aria-hidden/>{d.label}<Count path={d.path} counts={counts}/>
      </Link>
    </div>)}
  </nav>
}

export function Work({account}:{account:Account}){
  const links=allowed(account)
  const favorites=account.dashboard.favorites.filter(f=>account.destinations.some(d=>d.url===f.url))
  return <section className="workHome">
    <h1>Work</h1>
    <h2>Favorites</h2>
    {favorites.length?<div className="workLinks">{favorites.map(f=>
      <Link key={f.key} to={f.url}>{f.label}<ArrowUpRight aria-hidden/></Link>)}</div>:
      <p>Pin your usual destinations in <Link to="/profile">Your profile</Link>.</p>}
    {[...new Set(links.map(d=>d.group))].filter(g=>g!=='Daily').map(group=>
      <section key={group}><h2>{group}</h2>
        <div className="workLinks">{links.filter(d=>d.group===group).map(d=>
          <Link key={d.path} to={d.path}><d.icon aria-hidden/>{d.label}</Link>)}</div>
      </section>)}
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
      <d.icon aria-hidden/>
      {d.path==='/notifications'?<>Inbox<span className="sr-only"> Notifications</span></>:d.label}
      <Count path={d.path} counts={counts}/>
    </Link>)}
  </nav>
}

// One memory per permission-bound Workspace. Never serialize query text or cache record bodies here.
const Memory=createContext<Map<string,unknown>|null>(null)
export function Journey({children}:{children:ReactNode}){
  const memory=useRef(new Map<string,unknown>())
  const {pathname,hash}=useLocation()
  const navigation=useNavigationType()
  useLayoutEffect(()=>{
    if(hash)return
    const store=memory.current
    const key='position'+pathname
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
        item=link.pathname
        result=!!link.closest('.searchResult')
        remember()
      }
    }
    function stop(){observer.disconnect();updates.disconnect()}
    function place(){
      if(saved?.item){
        const el=Array.from(main.querySelectorAll<HTMLAnchorElement>(saved.result?'.searchResult a':'a')).find(a=>a.pathname===saved.item)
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
  },[pathname,hash])
  return <Memory.Provider value={memory.current}>{children}</Memory.Provider>
}

export function useRemembered<T>(key:string,initial:T){
  const store=useContext(Memory)
  const pair=useState<T>(()=>store?.has(key)?store.get(key) as T:initial)
  useEffect(()=>{store?.set(key,pair[0])},[store,key,pair[0]])
  return pair
}
