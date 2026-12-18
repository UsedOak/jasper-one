import {Business} from './Workflows'
import {Workflow} from 'lucide-react'
import {useState, useEffect, type FormEvent} from 'react'
import {createRoot} from 'react-dom/client'
import {BrowserRouter, Routes, Route, NavLink, useLocation} from 'react-router-dom'
import {QueryClient, QueryClientProvider, useQuery} from '@tanstack/react-query'
import {ArrowRight, Eye, EyeOff, Moon, Sun, LayoutDashboard, Cpu, LogOut,
  KeyRound, UserRound, ShieldCheck, Layers3} from 'lucide-react'
import '@fontsource-variable/inter/index.css'
import './style.css'
import './layout.css'
import './refinement.css'
import {Button} from './Button'
import {Projects} from './Projects'
import {FolderKanban} from 'lucide-react'
import {Customers} from './Customers'
import {Equipment} from './Equipment'
import {Target,Server} from 'lucide-react'
import {Files} from './files/Files'
import {Users,Menu,X,FolderOpen,Files as Forms} from 'lucide-react'

type Session = {csrf:string, user:string|null}
import {Command, Dashboard, type Data} from './Overview'
const cache = new QueryClient({defaultOptions:{queries:{retry:false, staleTime:0}}})
async function request<T>(path:string, csrf?:string, body?:URLSearchParams):Promise<T> {
  const res = await fetch('/api/'+path, {method: csrf?'POST':'GET', body,
    headers: csrf?{'X-CSRFToken':csrf}:{}, cache:'no-store', signal:AbortSignal.timeout(12000)})
  if (!res.ok) {
    if (path==='overview' && res.status===403) cache.removeQueries({queryKey:['overview']})
    if (res.status===403 && path==='overview') void cache.invalidateQueries({queryKey:['session']})
    const error = await res.json().catch(()=>null)
    throw Error(error?.detail || 'Connection interrupted. Refresh and try again.')
  }
  return res.json()
}

function Brand() {
  return <div className="brand"><span><Layers3 size={25}/></span>Jasper One</div>
}

function Waves(){
  return <svg className="waves" aria-hidden="true" viewBox="0 0 800 650" preserveAspectRatio="none">
    <defs><linearGradient id="line" x1="0" y1="0" x2="1" y2=".3">
      <stop stopColor="#246aff"/><stop offset=".48" stopColor="#69dfff"/>
      <stop offset=".8" stopColor="#5284ff"/><stop offset="1" stopColor="#a99cff"/>
    </linearGradient></defs>
    {Array.from({length:90},(_,i)=><path key={i} d={`M-50 ${220+i*4} C230 ${-80+i*8},305 ${720-i*4},510 ${320+i*2} S770 ${30+i*6},900 ${100+i*6}`}
      fill="none" stroke="url(#line)" strokeWidth="1.3" opacity={.86-i*.007}/>)}
  </svg>
}

function Login({session}:{session:Session}){
  const [show,toggle]=useState(false)
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  async function submit(e:FormEvent<HTMLFormElement>){
    e.preventDefault()
    const form = e.currentTarget
    const values = new URLSearchParams(new FormData(form) as unknown as Record<string,string>)
    setBusy(true)
    setError('')
    try {
      cache.setQueryData(['session'],await request<Session>('login',session.csrf,values))
    } catch(err){
      form.password.value=''
      setError(err instanceof Error ? err.message : 'Sign-in unavailable.')
      void cache.invalidateQueries({queryKey:['session']})
    } finally {setBusy(false)}
  }
  return <main className="login">
    <section className="art"><Brand/><Waves/>
      <div className="intro"><p className="eyebrow">Jasper IT Solutions</p>
        <h1>One place for<br/>your work<span>.</span></h1></div>
      <small>Business &amp; IT management</small>
    </section>
    <section className="entry">
      <form onSubmit={submit}>
        <div className="mobile"><Brand/></div>
        <h2>Welcome back</h2><p>Sign in to your Jasper One workspace.</p>
        <label htmlFor="username">Username</label>
        <div className="field"><UserRound/><input autoComplete="username" id="username" name="username" required maxLength={150}/></div>
        <label htmlFor="password">Password</label>
        <div className="field"><KeyRound/><input autoComplete="current-password" id="password" name="password" required maxLength={1024} type={show?'text':'password'}/>
          <Button type="button" aria-label={show?'Hide password':'Show password'} onClick={()=>toggle(!show)}>{show?<EyeOff/>:<Eye/>}</Button></div>
        {error && <p role="alert">{error}</p>}
        <Button variant="primary" disabled={busy}>{busy?'Signing in…':'Sign in'} <ArrowRight/></Button>
        <small><ShieldCheck/> Internal access · Development</small>
      </form>
    </section>
  </main>
}

function System({data}:{data:Data}){
  return <div className="systemPage"><p className="eyebrow">Development Center</p><h1>System details</h1>
    <div className="systemGrid"><section className="panel"><h2>Running installation</h2>
      <dl>{Object.entries({Environment:data.mode,Version:data.version,Build:data.build,
        'Active files':data.fileCount,'Object storage':(data.bytes/1048576).toFixed(1)+' MiB','Available space':data.free==null?'Unavailable':(data.free/1073741824).toFixed(1)+' GiB',PostgreSQL:data.database,'Authentication events':data.events,
        Integrations:'Disabled','Backup monitoring':'Not configured'}).map(([key,value])=>
        <div key={key}><dt>{key}</dt><dd>{value}</dd></div>)}</dl>
    </section>
    <section className="panel sectionTitle"><h2>Owner review · 0.5.0-dev.2</h2><p>Business workflows, independent deadlines, action history, network documentation and project refinements.</p><h2>0.5.0-dev.1</h2>
      <p>Website and infrastructure projects, milestone review, controlled handovers and raw storage totals. Preview provisioning remains disconnected. Development only.</p>
      <p>Pending owner review · Stage 3 physical devices, mobile camera and refinement workflows.</p>
    </section></div></div>
}

function Workspace({session}:{session:Session}){
  const info=useQuery({queryKey:['overview'],queryFn:()=>request<Data>('overview'),refetchInterval:60000})
  const [failed,setFailed]=useState(false)
  const [open,setOpen]=useState(false)
  const locationKey=useLocation().key
  useEffect(()=>{setOpen(false); if(location.pathname==='/')void cache.invalidateQueries({queryKey:['overview']})},[locationKey])
  async function leave(){
    try {
      const signedOut=await request<Session>('logout',session.csrf)
      cache.removeQueries({queryKey:['overview']})
      cache.setQueryData(['session'],signedOut)
      location.replace('/')
    } catch {setFailed(true)}
  }
  return <div className="shell">
    <aside className={open?'expanded':''}><Brand/>
      <div className="menuToggle"><Button aria-expanded={open} aria-controls="navigation" onClick={()=>setOpen(!open)}>
        {open?<X/>:<Menu/>} Menu</Button></div>
      <nav id="navigation">
      <NavLink end to="/"><LayoutDashboard/>Overview</NavLink>
      <NavLink to="/customers"><Users/>Customers</NavLink>
      <NavLink to="/opportunities"><Target/>Opportunities</NavLink>
      <NavLink to="/projects"><FolderKanban/>Projects</NavLink>
      <NavLink to="/equipment"><Server/>Equipment</NavLink>
      <NavLink to="/files"><FolderOpen/>Files</NavLink>
      <NavLink to="/forms"><Forms/>Forms</NavLink>
      <NavLink to="/business"><Workflow/>Workflows</NavLink>
      <NavLink to="/system"><Cpu/>System</NavLink>
    </nav><Button onClick={leave} aria-label="Sign out"><LogOut/><span>Sign out</span></Button></aside>
    <main className="content">
      <div className="account"><Command csrf={session.csrf}/><UserRound/> {session.user}</div>
      {failed && <p role="alert">Sign-out failed. Reconnect and try again.</p>}
      {info.isError?<Retry/>:info.data?<Routes>
        <Route path="/" element={<Dashboard data={info.data}/>}/>
        <Route path="/opportunities" element={<Customers key="pipeline" csrf={session.csrf}/>}/>
        <Route path="/customers" element={<Customers csrf={session.csrf}/>}/>
        <Route path="/customers/:id" element={<Customers csrf={session.csrf}/>}/>
        <Route path="/projects/:id?" element={<Projects csrf={session.csrf}/>}/>
        <Route path="/equipment" element={<Equipment csrf={session.csrf}/>}/>
        <Route path="/equipment/:id" element={<Equipment csrf={session.csrf}/>}/>
        <Route path="/files" element={<Files key="files" csrf={session.csrf}/>}/>
        <Route path="/forms" element={<Files key="forms" forms csrf={session.csrf}/>}/>
        <Route path="/business" element={<Business csrf={session.csrf}/>}/>
        <Route path="/system" element={<System data={info.data}/>}/>
      </Routes>:<p role="status">Loading workspace…</p>}
    </main>
  </div>
}

function Retry(){
  return <div className="p-10" role="alert">Workspace unavailable. <Button onClick={()=>location.reload()}>Retry</Button></div>
}
function App(){
  const [dark,setDark]=useState(()=>localStorage.theme?localStorage.theme==='dark':matchMedia('(prefers-color-scheme: dark)').matches)
  const session=useQuery({queryKey:['session'],queryFn:()=>request<Session>('session')})
  const [offline,setOffline]=useState(!navigator.onLine)
  useEffect(()=>{
    const update=()=>setOffline(!navigator.onLine)
    window.addEventListener('offline',update)
    window.addEventListener('online',update)
    return ()=>{window.removeEventListener('offline',update);window.removeEventListener('online',update)}
  },[])
  return <div className={dark?'dark app':'app'}>
    <div className="theme"><Button aria-label={dark?'Use light theme':'Use dark theme'} onClick={()=>{
      localStorage.theme=dark?'light':'dark';setDark(!dark)
    }}>{dark?<Sun/>:<Moon/>}</Button></div>
    {offline && <div className="offline" role="status">Offline · Reconnect to continue</div>}
    {session.isError?<Retry/>:!session.data?<p role="status" className="p-10">Connecting…</p>:
      session.data.user?<Workspace session={session.data}/>:<Login session={session.data}/>}
  </div>
}
createRoot(document.getElementById('root')!).render(<QueryClientProvider client={cache}><BrowserRouter><App/></BrowserRouter></QueryClientProvider>)
