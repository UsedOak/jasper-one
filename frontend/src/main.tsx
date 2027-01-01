import {Tile,Cover} from './Identity'
import {Journey,Roots,Sidebar,Work} from './Navigation'
import {NetworkAccess} from './Network'
import {System,Audit,AdminAttention,Maintenance,Recovery,Development} from './Platform'
import {Integrations} from './Integrations'
import {Inbox} from './Inbox'
import {Service} from "./Service"
import {Wrench} from "lucide-react"
import {Business} from './Workflows'
import {BusinessSettings} from './BusinessSettings'
import {Reports} from './Reports'
import {Credentials} from './Credentials'
import {Search} from './Search'
import {Workflow, SlidersHorizontal} from 'lucide-react'
import {useState, useEffect, type FormEvent, type CSSProperties} from 'react'
import {Administrator, BusinessProvider, useBusiness} from './business'
import {createRoot} from 'react-dom/client'
import {BrowserRouter, Navigate, Routes, Route, NavLink, Link, useLocation} from 'react-router-dom'
import {QueryClient, QueryClientProvider, useQuery} from '@tanstack/react-query'
import {ArrowRight, Eye, EyeOff, Moon, Sun, LayoutDashboard, LogOut,
  KeyRound, UserRound, ShieldCheck, Layers3} from 'lucide-react'
import '@fontsource-variable/inter/index.css'
import './style.css'
import './layout.css'
import './refinement.css'
import {Button} from './Button'
import {Projects,WebsiteWorkspace,SiteGallery} from './Projects'
import {FolderKanban,Globe} from 'lucide-react'
import {Customers} from './Customers'
import {Equipment} from './Equipment'
import {Target,Server} from 'lucide-react'
import {Files} from './files/Files'
import {Users,Menu,X,FolderOpen,Files as Forms,Bell,BarChart3,Search as SearchIcon} from 'lucide-react'

import {Admin,Profile,Portrait,accountRequest,type Session,type Account} from './Accounts'
import {Command, Dashboard, type Data} from './Overview'
import {AlertBanner, type AlertSummary} from './Alerts'
import {Notifications} from './Notifications'
import {NotificationSettings} from './NotificationSettings'
import {PwaUpdateNotice, usePwaUpdate, setAppBadge, clearAppBadge} from './Pwa'
import {OfflineShell} from './field/FieldWork'
import {clearAccountDrafts, clearFieldCaches, getActiveAccount, pendingDraftCount, setActiveAccount} from './field/db'
import {syncAccountDrafts} from './field/sync'
import './accessibility.css'
import './field.css'
import './adaptive.css'
import {Experience,displayAccent} from './Experience'
import './experience.css'
const authChannel=new BroadcastChannel('jasper-auth')
const cache = new QueryClient({defaultOptions:{queries:{retry:false, staleTime:0}}})
const access = new EventTarget()
async function request<T>(path:string, csrf?:string, body?:URLSearchParams):Promise<T> {
  const res = await fetch('/api/'+path, {method: csrf?'POST':'GET', body,
    headers: csrf?{'X-CSRFToken':csrf}:{}, cache:'no-store', signal:AbortSignal.timeout(12000)})
  if (!res.ok) {
    if (!csrf && [401,403].includes(res.status)) {
      access.dispatchEvent(new Event('lost'))
      throw Error('Sign in again.')
    }
    const error = await res.json().catch(()=>null)
    throw Error(error?.detail || 'Connection interrupted. Refresh and try again.')
  }
  return res.json()
}

function Brand() {
  const {brand} = useBusiness()
  const [broken, setBroken] = useState('')
  return <div className="brand">{brand.logo && broken !== brand.logo
    ? <img src={brand.logo} alt="" onError={()=>setBroken(brand.logo!)}/>
    : <span><Layers3 size={25}/></span>}Jasper One</div>
}

function Login({session}:{session:Session}){
  const {brand}=useBusiness()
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
      const result=await request<Session>('login',session.csrf,values)
      authChannel.postMessage('changed')
      if(location.pathname==='/' && result.account.landing!=='/'&&!result.account.required) location.replace(result.account.landing)
      else location.reload()
    } catch(err){
      form.password.value=''
      setError(err instanceof Error ? err.message : 'Sign-in unavailable.')
      void cache.invalidateQueries({queryKey:['session']})
    } finally {setBusy(false)}
  }
  return <main className="login">
    <section className="art"><Brand/><Cover scene="city"/>
      <div className="intro"><p className="eyebrow signInBusiness">{brand.display_name}</p>
        <h1>One place for<br/>your work<span>.</span></h1></div>
      <small>Business &amp; IT management</small>
    </section>
    <section className="entry">
      <form onSubmit={submit}>
        <div className="mobile"><Brand/><Cover scene="city"/></div>
        <h2>Welcome back</h2><p>Sign in to your Jasper One workspace.</p>
        <label htmlFor="username">Username</label>
        <div className="field"><UserRound/><input autoComplete="username" id="username" name="username" required maxLength={150}/></div>
        <label htmlFor="password">Password</label>
        <div className="field"><KeyRound/><input autoComplete="current-password" id="password" name="password" required maxLength={1024} type={show?'text':'password'}/>
          <Button type="button" aria-label={show?'Hide password':'Show password'} onClick={()=>toggle(!show)}>{show?<EyeOff/>:<Eye/>}</Button></div>
        {error && <p role="alert">{error}</p>}
        <Button full variant="primary" pending={busy}>Sign in <ArrowRight/></Button>
        <small><ShieldCheck/> Internal access{brand.version && ' · '+(brand.version.includes('-dev')?'Development Build ':brand.version.includes('-rc.')?'Release Candidate ':'Version ')+brand.version}</small>
      </form>
    </section>
  </main>
}

function Releases(){return <section className="panel sectionTitle">
      <h2>1.5.3 · Correspondence</h2><p>Inkvoice discovery and linked document checks now retry automatically after temporary outages. </p><p>Open Correspondence under Client work, create an opportunity from a message and receive new mail notices. Unique active contacts can start a linked conversation. Power Users can use all business modules, including Reports, Business settings and Vault.</p>
      <h2>1.5.2 · Automated Website Previews</h2><p>Live websites get a local preview every 30 days. Enlarge the image, request a refresh or give a linked screenshot priority in website details.</p>
      <h2>1.5.1 · Customer Intelligence</h2><p>Filter customer activity by source, business date or related record. Pin guidance with current responsibilities or specific people. Open service requests, quick notes and location uploads from Search.</p>
      <h2>1.5.0 · Customer Intelligence</h2><p>Find the right person, check maintenance and see who owes the next step. Tag customer files by location. Administrators can inspect verified invoice applications, open balances and posted costs.</p>

      <h2>1.4.0 · Visual Identity &amp; Interaction</h2><p>Pick up a project in Work, save checklist updates in place, browse photos, compare pipeline counts and personalize appearance in Your profile. Beautiful &amp; Functional guides the new launcher, illustrated covers, transfer queue and compact navigation.</p>
      <h2>1.3.0 · Interface &amp; Experience</h2><p>Use Work for shortcuts and modules on phones. Return to Search with your filters intact. Reorder Overview by its handles or Move controls. Project saves show the confirmed checklist and next item.</p>
      <h2>1.2.4 · Installed logo and notification checks</h2><p>Preview your Home Screen icon in Business settings. Check registration, choose regular alerts and confirm a test for one device in Notification settings. Waiting renewals retain follow-ups. Review similar drafts separately and assign renewal costs to projects on covered sites.</p>
      <h2>1.2.3 · Renewal follow-ups and costs</h2><p>Set a follow-up without moving a renewal deadline. Check the latest HTTPS response, match a recurring expense to a renewal and open posted costs from Profitability. Verified invoice applications remain separate from dated collections.</p>
      <h2>1.2.2 · Customer service orders and website details</h2><p>Review orders on each customer’s Service tab. See live website reachability when opening Websites. Expense forms now show customer and website selectors alongside clearer allocation controls.</p>
      <h2>1.2.1 · Website navigation</h2><p>Open Websites beside Equipment in the sidebar or on a customer record. Register a site directly from the customer’s Websites tab.</p>
      <h2>1.2.0 · Expenses and profitability</h2><p>Track project time and mileage. Administrators can review expenses, private receipts, shared costs and upcoming renewals in Reports → Profitability. Verified undated invoice applications stay separate from cash totals. Unsupported operating results and hourly earnings show as unavailable.</p>
      <h2>1.1.0 · Websites and renewals</h2><p>Register a managed site in Websites or reuse it for a redesign. Review provider deadlines and customer coverage separately. Confirm imported terms before reminders begin.</p>
      <h2>1.0.3 · Provider addresses</h2><p>Approve Inkvoice and DocuSeal hosts in Network access before setting up either integration. Each service can stay disabled independently.</p>
      <h2>1.0.2 · Network access</h2><p>Administrators can add or remove custom domains before or after activation. Initial installation also accepts an optional hostname.</p>
      <h2>1.0.1 · Consistent workspace width</h2><p>Search, profile and theme controls stay aligned across modules and when a scrollbar appears.</p>
      <h2>1.0.0 · Owner-controlled activation</h2><p>Administrators can accept the risk of activating without a current independent backup.</p>
      <h2>1.0.0-rc.3 · Owner activation</h2><p>Production setup now offers one-time activation from Admin. Connections remain off until configured.</p>
      <h2>1.0.0-rc.2 · Installation profiles</h2><p>One package supports development and isolated production setup. Browser tabs follow the active business logo.</p>
      <h2>1.0.0-rc.1 · Qualification candidate</h2><p>Development environment only. Candidate review covers fictional workflows, recovery controls and operating guidance. Production activation remains disabled.</p>
      <h2>0.10.0-dev.4 · Installation qualification</h2><p>Health checks and application traffic require matching activation version and source identity. Extended clean database, upgrade and reinstall coverage.</p>
      <h2>0.10.0-dev.3 · Reliability and volume</h2><p>Overview now uses one set of open tasks and one evaluation time for alerts and the action center. Added repeatable synthetic volume checks.</p>
      <h2>0.10.0-dev.2 · Fictional business day</h2><p>Exercise duplicate inquiry handling, evidence checks, project delivery, service follow-up and archival against isolated records.</p>
      <h2>0.10.0-dev.1 · Qualification baseline</h2><p>Release comparisons check activation identity, worker freshness and prerelease order. Qualification uses fictional records and isolated services.</p>
      <h2>0.9.0-dev.8 · Adaptive workspaces</h2><p>Centered pages, compact alerts and responsive layouts for search, directories, workflows and settings.</p><h2>0.9.0-dev.7 · Backup destinations</h2><p>Set up encrypted backups to a dedicated mount or SFTP server. Verify the destination before enabling scheduled capture. The installer prints the HTTPS address once ready.</p><h2>0.9.0-dev.6 · Administration</h2><p>Consistent Admin links and connection indicators reflect recent sync results, failures and overdue checks.</p>
      <h2>0.9.0-dev.5 · Storage verification</h2><p>Verify business logo revisions alongside uploaded files during upgrades.</p>
      <h2>0.9.0-dev.4 · Administration and recovery</h2><p>Inspect local health and audit evidence, review fixed maintenance checks, track independent backups and compare builds.</p>
      <h2>0.8.0-dev.17 · Credential access</h2>
      <p>Only the Administrator and individually authorized Power Users can open the credential vault and receive expiry reminders. Manage access in Admin.</p>
      <details><summary>Previous releases</summary><h2>0.8.0-dev.16 · Daily work and access</h2>
      <p>Overview retries locally. Review alerts in one place, search on demand and choose reminder units. Only the Administrator can manage business settings or access reports. Vault verification lasts 30 minutes.</p>
      <h2>0.8.0-dev.15 · Stage 8 reliability and daily work</h2>
      <p>Improved reminders, credential transfers, verified billing totals and business time displays. Handover downloads require a current preview. Open a workflow schedule to edit its deadline directly.</p>
      <h2>0.8.0-dev.14 · Stage 8.4 credential expiry reminders and closeout</h2><p>Completed Stage 8.4 with credential expiry reminders: one 30-day notice and one expired notice per credential expiry for active operating accounts, safe customer-and-date subjects only, /vault links, automatic resolution on archive, expiry change and customer restriction, and personal reminder preferences unchanged. Extended runtime access and immutable-history checks and added safe-exclusion tests for notifications and logs. Stage 8.4 is implemented on source; installation remains the owner's separate step.</p><h2>0.8.0-dev.13 · Stage 8.4 credential vault screen</h2><p>Added the Vault screen and navigation entry: recent-password unlock with a visible countdown and auto-lock, masked credential cards, create and edit forms with flexible fields and customer-scoped site, project and equipment choices, per-field reveal and copy with masked billing references, archive and restore, loading, empty, error and retry states, print hiding, and keyboard, width and theme checks. Added browser checks for masking, storage exclusion and accessibility. Expiry reminders are next. This source build is not installed on the VM.</p><h2>0.8.0-dev.12 · Stage 8.4 credential vault backend</h2><p>Added the encrypted customer credential vault backend: customer-linked entries with optional site, project and equipment links, flexible fields, masked billing references, recent-password unlock with auto-lock, masked lists, per-field reveal and copy with audit, archive and restore, owner checks and key-recovery tests. Credential data stays out of search, suggestions, reports and exports. The vault screen and expiry reminders are next. This source build is not installed on the VM.</p><h2>0.8.0-dev.11 · Stage 8.3 hardening and closeout</h2><p>Completed Stage 8.3 discovery, reporting and portability hardening and closeout. Verified that reporting, export and search responses are never cached, that business data, notes, raw mail, provider secrets and vault data stay out of exports, search and the static-shell cache, and that Stage 8.3 screens keep accessible controls across widths and themes. Early request-size rejections now keep the no-store and security headers. No runtime feature changed and this source build is not installed on the VM.</p><h2>0.8.0-dev.10 · Reporting exports and customer handover archives</h2><p>Reports now has scoped export previews and downloads: branded searchable internal PDFs, CSV spreadsheet files in a ZIP with formula-injection protection, machine-readable JSON, full ZIP packages with SHA-256 manifests, and a separate customer handover archive for active linked Files. Missing handover files fail closed. Recovery backups stay in the separate backup and recovery process. Downloads record metadata-only audit events and make no live provider calls. This source build is not installed on the VM.</p><h2>0.8.0-dev.9 · Reporting history and internal printing</h2><p>Reports now has a date-range historical view for customers, pipeline, projects, Service, warranties, obligations, financial records and integration health, plus print layouts with measurement notes. Historical views use recorded events, task and record timestamps and saved provider observations; they do not reconstruct point-in-time snapshots where no history is saved. This source build is not installed on the VM.</p><h2>0.8.0-dev.8 · Discovery and search</h2><p>Search adds record type, state and customer filters, saved searches, recent items, bookmarks and a full Search screen. Bookmarks recheck current visibility and show stale or unavailable records without a link. This source build is not installed on the VM.</p><h2>0.8.0-dev.7 · Reporting center and BI metric catalog</h2><p>Reports now shows the confirmed initial metric catalog: pipeline, projects and actions, Service, warranties, linked DocuSeal agreements and linked Inkvoice USD totals, and integration health. Each metric shows its source, unit, date basis, business timezone, exclusions and freshness. Missing provider data is unavailable, not zero. This source build is not installed on the VM.</p><h2>0.8.0-dev.6 · O08 confirmation and Service deadline calendar</h2><p>Confirmed the remaining O08 rules for workflow deadlines, escalation, the initial BI metric catalog and storage/backup/log retention. New Service request follow-ups use the current business calendar and holidays; the installer adds 30-day, capped journal retention. This source build is not installed on the VM.</p><h2>0.8.0-dev.5 · Stage 8.2 hardening and closeout</h2><p>Completed Stage 8.2 source hardening and closeout. Full backend, access, upgrade, Chromium and WebKit checks passed. Added field-work, recovery and workflow documentation, and recorded physical device, real OS push and trusted HTTPS as Stage 10 carryovers. No runtime feature changed in this closeout.</p><h2>0.8.0-dev.4 · PWA shell and field work</h2><p>Installable manifest, local icons, versioned static-shell service worker with update notice and push handlers, offline IndexedDB field drafts, quick Service notes and photos, conflict review, QR field shortcut, internal Share and print styles, and sign-out cleanup. Real OS push, trusted HTTPS, physical devices and installation remain owner/Stage 10 items.</p><h2>0.8.0-dev.1 · Business settings foundation</h2><p>Versioned business settings with preview, reason, confirmed save, restore, portable export and import, immutable history, metadata-only audit entries and a Business settings screen. Existing records and workflows stay unchanged.</p><h2>0.7.0-dev.23 · Manage Cancel focus return</h2><p>Closing a project action edit form with Cancel returns focus to its Manage button, including on tablets.</p><h2>0.7.0-dev.22 · Stage 7.5 closeout</h2><p>Regression review, publication checks and the owner walkthrough for the interface refinement. No new runtime behavior.</p><h2>0.7.0-dev.21 · Shared accessibility and responsive checks</h2><p>Skip to main content, visible focus, larger touch targets, keyboard menu close and return links from System details and Integrations. Readable status wording and long-content wrapping across widths and themes.</p><h2>0.7.0-dev.20 · Workflow workspace and project next steps</h2><p>Separate configured workflows, active work and synthetic testing. Project workspaces lead with ready and blocked work, distinct holds and separate final payment and signed acceptance closeout.</p><h2>0.7.0-dev.19 · Workflow builder and deadline editor</h2><p>Edit workflows in Basics, Trigger, Actions and Review. Change one outcome in a side panel or full-screen view, use sentence-based deadline choices and review dependencies, warnings and simulation before saving.</p><h2>0.7.0-dev.18 · Project readiness on opportunities</h2><p>See missing links, review warnings and deposit balances directly under the selected opportunity. Open Billing, Agreements or one requirement for verified details.</p><h2>0.7.0-dev.17 · Synthetic project execution</h2><p>Enable automatic stages on a planning project from a test kickoff template. Review holds, deadlines and final payment and acceptance in Workflows.</p><h2>0.7.0-dev.16 · Test project workflows</h2><p>Build a kickoff template in Workflows and enroll a synthetic opportunity under Billing &amp; agreements. Review blocked projects and resume held tasks after the original evidence returns.</p><h2>0.7.0-dev.9 · Customer agreements</h2><p>Browse DocuSeal titles by type and project. Set a document type in Billing &amp; agreements. Discovery rechecks failed Inkvoice IDs and verifies UTC on supported servers.</p><h2>0.7.0-dev.8 · Provider-specific review</h2><p>Inkvoice shows quotes, invoices and payments. Review DocuSeal agreements and service coverage separately.</p><h2>0.7.0-dev.7 · Integration review</h2><p>Review reasons now appear with the full document title. Inkvoice administrators can confirm verified UTC storage without pausing discovery.</p><h2>0.7.0-dev.6 · Automatic document discovery</h2><p>Start discovery in Integrations for each synthetic account. Review uncertain matches by document name in Billing &amp; agreements. No provider IDs are needed.</p><h2>0.7.0-dev.5 · Billing and agreements</h2><p>Enable read-only development checks in Admin. Link fictional Inkvoice and DocuSeal records from opportunities, projects, tickets and work orders. Source status alone cannot release work.</p><h2>0.7.0-dev.4 · Mail sync</h2><p>Enable scheduled Gmail checks in Admin. Review conversations and linked mail in customer records. Website release checks use isolated fixtures only. Provider account checks do not verify payments or signatures.</p><h2>0.7.0-dev.3 · Gmail and customer activity</h2><p>Open linked mail from customer activity. Renew Gmail consent or switch Google clients without resetting your import position.</p><h2>0.7.0-dev.2 · Development connections</h2><p>Administrator-controlled account checks and manual Gmail intake. Review correspondence in Service. Automatic authorization and financial actions stay off.</p><h2>0.6.0-dev.2 · Service</h2>
      <p>Customer-scoped links, itemized coverage review and synthetic Prospect and opportunity routing. Email intake is provisional and limited to isolated tests. External approvals, execution and billing remain unavailable.</p>
      <h2>0.5.5-dev.2</h2>
      <p>Only current frontend assets are served. Rejected hostnames are omitted from logs. The unused Gunicorn control socket is disabled.</p>
      <h2>Owner review · 0.5.5-dev.1</h2><p>Protected Administrator, Power Users, account history and personal settings.</p><h2>0.5.0-dev.2</h2><p>Business workflows, independent deadlines, action history, network documentation and project refinements.</p><h2>0.5.0-dev.1</h2>
      <p>Website and infrastructure projects, milestone review, controlled handovers and raw storage totals. Preview provisioning remains disconnected. Development only.</p>
      <p>Pending owner review · Stage 3 physical devices, mobile camera and refinement workflows.</p>
    </details></section>
}

function ProductionActivation({session}:{session:Session}){
  const [busy,setBusy] = useState(false)
  const [problem,setProblem] = useState('')
  const [review,setReview] = useState<'ready'|'risk'|null>(null)
  async function activate(){
    if (busy) return
    setBusy(true)
    setProblem('')
    try {
      const body = new URLSearchParams({confirm:review?'activate':'review'})
      if (review==='risk') body.set('backupRisk','accept')
      const response = await fetch('/api/admin/activate',{
        method:'POST',headers:{'X-CSRFToken':session.csrf},body,signal:AbortSignal.timeout(12000)
      })
      const result = await response.json()
      if ((response.ok || response.status===409) && result.backupRisk===true) {
        setReview('risk')
        return
      }
      if (!response.ok) throw Error(result.detail || 'Refresh to verify activation.')
      if (!review && result.backupRisk===false) {
        setReview('ready')
        return
      }
      if (!result.activated) throw Error('Refresh to verify activation.')
      authChannel.postMessage("changed")
      location.replace('/admin')
    } catch (error) {
      setProblem(error instanceof Error ? error.message : 'Refresh to verify activation.')
      void cache.invalidateQueries({queryKey:['session']})
    } finally {
      setBusy(false)
    }
  }
  return <section className="panel productionActivation">
    <h1 className="moduleHead"><Tile of="/admin"/>Production setup</h1>
    <progress aria-label="Activation stage" value={review?2:1} max="3"/>
    <small>{review?'Step 2 of 3 · Review activation':'Step 1 of 3 · Check readiness'}</small>
    {review==='risk' && <p className="backupRisk" role="alert" id="backup-risk">
      No current independent backup is confirmed. If this server fails, you could permanently lose your data.
    </p>}
    {review==='ready' && <p role="status">Activate Jasper One permanently?</p>}
    {session.account.administrator && <Button variant="primary" disabled={busy} onClick={activate}
      aria-describedby={review==='risk'?'backup-risk':undefined}>
      {busy?'Please wait…':review==='risk'?'Accept risk and activate':review?'Confirm activation':'Activate Jasper One'}
    </Button>}
    {review && <Button disabled={busy} onClick={()=>{setReview(null);setProblem('')}}>Cancel</Button>}
    {problem && <p role="alert">{problem}</p>}
    <p>Activation opens the workspace and sets a permanent start time. External integrations stay off until configured.</p>
  </section>
}

function Setup({session}:{session:Session}){
  const [error, setError] = useState(false)
  async function leave(){
    try {
      const response = await fetch('/api/logout', {method:'POST',headers:{'X-CSRFToken':session.csrf}})
      if (!response.ok) throw Error()
      location.replace('/')
    } catch { setError(true) }
  }
  return <Administrator.Provider value={session.account.administrator}>
    <main id="main-content" className="content setupWorkspace">
      <header><Brand/><Button onClick={leave}>Sign out</Button></header>
      {error&&<p role="alert">Sign-out failed. Reconnect and try again.</p>}
      <nav aria-label="Setup">
        <NavLink end to="/admin"><Tile of="/admin"/>Admin</NavLink><NavLink end to="/business/settings">Business settings</NavLink>
        <NavLink end to="/admin/network">Network access</NavLink>
        <NavLink end to="/admin/recovery">Backup and recovery</NavLink><NavLink end to="/system">System details</NavLink>
      </nav>
      <Routes>
        <Route path="/business/settings" element={<BusinessSettings csrf={session.csrf}/>}/>
        <Route path="/admin/network" element={<NetworkAccess csrf={session.csrf}/>}/>
        <Route path="/admin/recovery" element={<Recovery csrf={session.csrf}/>}/>
        <Route path="/system" element={<System setup csrf={session.csrf}>{null}</System>}/>
        <Route path="/admin/audit" element={<Audit/>}/>
        <Route path="*" element={<ProductionActivation session={session}/>}/>
      </Routes>
    </main>
  </Administrator.Provider>
}

function Workspace({session}:{session:Session}){
  const accountId=session.account.id
  const info=useQuery({queryKey:['overview'],queryFn:()=>request<Data>('overview'),refetchInterval:60000})
  const [alertPage,setAlertPage]=useState(1)
  const alerts=useQuery({queryKey:['alerts',alertPage],queryFn:()=>request<AlertSummary>(alertPage===1?'alerts':'alerts?page='+alertPage),refetchInterval:()=>document.visibilityState==='visible'?60000:false})
  const noticeSummary=useQuery({queryKey:['notificationSummary'],queryFn:()=>request<{unread:number;open:number;urgent:number}>('notifications/summary'),refetchInterval:()=>document.visibilityState==='visible'?60000:false})
  const alertCount=alerts.data?.count??info.data?.alertCount??0
  const unreadCount=noticeSummary.data?.unread??0
  const [failed,setFailed]=useState(false)
  const [open,setOpen]=useState(false)
  const route=useLocation()
  const locationKey=route.key
  useEffect(()=>{setAppBadge(unreadCount)},[unreadCount])
  useEffect(()=>{
    const previous=getActiveAccount()
    if(previous && previous!==accountId){
      void (async()=>{await clearAccountDrafts(previous); await clearFieldCaches(); setActiveAccount(accountId)})()
    } else setActiveAccount(accountId)
  },[accountId])
  useEffect(()=>{
    const run=()=>{
      if(!navigator.onLine)return
      void syncAccountDrafts(accountId,session.csrf).then(()=>{
        void cache.invalidateQueries({predicate:query=>query.queryKey[0]!=='session'&&query.queryKey[0]!=='reachability'})
      })
    }
    run()
    const visible=()=>{if(document.visibilityState==='visible')run()}
    window.addEventListener('online',run)
    document.addEventListener('visibilitychange',visible)
    return()=>{window.removeEventListener('online',run);document.removeEventListener('visibilitychange',visible)}
  },[accountId])
  useEffect(()=>{setOpen(false); if(location.pathname==='/')void cache.invalidateQueries({queryKey:['overview']}); void cache.invalidateQueries({queryKey:['alerts']}); void cache.invalidateQueries({queryKey:['notificationSummary']})},[locationKey])
  function alertsChanged(){void cache.invalidateQueries({queryKey:['alerts']}); void cache.invalidateQueries({queryKey:['overview']})}
  function notificationsChanged(){void cache.invalidateQueries({queryKey:['notificationSummary']})}
  useEffect(()=>{
    if(!open)return
    const close=(event:KeyboardEvent)=>{
      if(event.key==='Escape'){
        setOpen(false)
        document.querySelector<HTMLButtonElement>('.menuToggle button')?.focus()
      }
    }
    window.addEventListener('keydown',close)
    return()=>window.removeEventListener('keydown',close)
  },[open])
  async function leave(){
    try {
      const pending=await pendingDraftCount(accountId).catch(()=>0)
      if(pending>0 && !window.confirm(`You have ${pending} unsynced field draft${pending===1?'':'s'} on this device. Signing out removes these drafts and cached app storage. Continue?`))return
      // Prefer the current browser binding over a stale cached identifier.
      let fallback=''
      try{fallback=localStorage.getItem('jasper.pushSubscriptionId')||''}catch{}
      let endpoint=''
      if(fallback || ('Notification' in window && Notification.permission==='granted')){
        try{
          const current=async()=>{
            const registration=await navigator.serviceWorker?.getRegistration?.('/')
            return registration?.pushManager?.getSubscription()
          }
          const existing=await Promise.race([current(),new Promise<null>(resolve=>setTimeout(()=>resolve(null),1500))])
          if(existing){
            endpoint=existing.endpoint
            void existing.unsubscribe().catch(()=>{})
          }
        }catch{/* Server revocation can still use the saved identifier. */}
      }
      const body=endpoint?JSON.stringify({endpoint}):fallback?JSON.stringify({subscription:fallback}):undefined
      const response=await fetch('/api/logout',{method:'POST',
        headers:{'X-CSRFToken':session.csrf,...(body?{'Content-Type':'application/json'}:{})},
        body,cache:'no-store',signal:AbortSignal.timeout(12000)})
      if(!response.ok)throw Error('Sign-out failed')
      await response.json()
      await clearAccountDrafts(accountId).catch(()=>{})
      await clearFieldCaches()
      setActiveAccount('')
      clearAppBadge()
      try{localStorage.removeItem('jasper.pushSubscriptionId')}catch{}
      cache.clear()
      authChannel.postMessage('changed')
      location.replace('/')
    } catch {setFailed(true)}
  }
  const admin = session.account.administrator
  const overview = () => <>
    {admin&&<AdminAttention/>}
    {info.isError && <Retry stale={!!info.data} retry={()=>void info.refetch()}/>}
    {info.data ? <Dashboard data={info.data} session={session}/> :
      !info.isError && <p role="status">Loading overview…</p>}
  </>
  return <Administrator.Provider value={admin}><Journey><div className="shell">
    <aside className={open?'expanded':''}><Brand/>
      <div className="menuToggle"><Button aria-expanded={open} aria-controls="navigation" onClick={()=>setOpen(!open)}>
        {open?<X/>:<Menu/>} Menu</Button></div>
      <Sidebar account={session.account} counts={{alerts:alertCount,unread:unreadCount}}/>
    <Button onClick={leave} aria-label="Sign out"><LogOut/><span>Sign out</span></Button></aside>
    <main className="content" id="main-content" tabIndex={-1}>
      <div className="account"><Command csrf={session.csrf}/><NavLink className="profileLink" to="/profile" aria-label="Your profile"><Portrait a={session.account}/>{session.account.display}</NavLink></div>
      {failed && <p role="alert">Sign-out failed. Reconnect and try again.</p>}
      <AlertBanner page={alertPage} turn={setAlertPage} total={alertCount} alerts={alerts.data?.alerts||[]} csrf={session.csrf} onChanged={alertsChanged}/>
      <Routes>
        <Route path="/" element={overview()}/>
        <Route path="/work" element={<Work account={session.account}/>}/>
        <Route path="/opportunities" element={<Customers key="pipeline" csrf={session.csrf}/>}/>
        <Route path="/customers" element={<Customers csrf={session.csrf}/>}/>
        <Route path="/customers/:id" element={<Customers csrf={session.csrf}/>}/>
        <Route path="/projects/websites/*" element={<Navigate replace state={route.state}
          to={route.pathname.slice('/projects'.length)+route.search+route.hash}/>}/>
        <Route path="/websites" element={<SiteGallery csrf={session.csrf}/>}/>
        <Route path="/websites/new" element={<WebsiteWorkspace key="new" csrf={session.csrf}/>}/>
        <Route path="/websites/:id" element={<WebsiteWorkspace vault={session.account.vault_access} csrf={session.csrf}/>}/>
        <Route path="/projects/:id?" element={<Projects csrf={session.csrf}/>}/>
        <Route path="/correspondence" element={<Inbox csrf={session.csrf}/>}/>
        <Route path="/service/:id?" element={<Service csrf={session.csrf} user={session.user!} accountId={accountId}/>}/>
        <Route path="/equipment" element={<Equipment csrf={session.csrf}/>}/>
        <Route path="/equipment/:id" element={<Equipment csrf={session.csrf}/>}/>
        <Route path="/vault" element={session.account.vault_access?<Credentials key={window.location.search} csrf={session.csrf}/>:<Navigate to="/" replace/>}/>
        <Route path="/files" element={<Files key="files" csrf={session.csrf}/>}/>
        <Route path="/forms" element={<Files key="forms" forms csrf={session.csrf}/>}/>
        <Route path="/business" element={<Business csrf={session.csrf}/>}/>
        <Route path="/business/settings" element={<BusinessSettings csrf={session.csrf}/>}/>
        <Route path="/search" element={<Search csrf={session.csrf}/>}/>
        <Route path="/reports" element={<Reports csrf={session.csrf}/>}/>
        <Route path="/notifications" element={<Notifications csrf={session.csrf} onChanged={notificationsChanged}/>}/>
        <Route path="/notifications/settings" element={<NotificationSettings csrf={session.csrf}/>}/>
        <Route path="/profile" element={<Profile session={session}/>}/>
        {session.account.administrator&&<Route path="/admin" element={<Admin session={session}/>}/>}
        {session.account.administrator&&<Route path="/admin/integrations" element={<Integrations csrf={session.csrf}/>}/>}
        {admin&&<Route path="/admin/audit" element={<Audit/>}/>}
        {admin&&<Route path="/admin/maintenance" element={<Maintenance csrf={session.csrf}/>}/>}
        {admin&&<Route path="/admin/network" element={<NetworkAccess csrf={session.csrf}/>}/>}
        {admin&&<Route path="/admin/recovery" element={<Recovery csrf={session.csrf}/>}/>}
        {admin&&!session.production&&<Route path="/admin/development" element={<Development><Releases/></Development>}/>}
        {session.account.administrator&&<Route path="/system" element={<System setup={session.production} csrf={session.csrf}>{!session.production&&<Link to="/admin/development">Development Center</Link>}</System>}/>}
      </Routes>
    </main>
    {!open&&<Roots counts={{alerts:alertCount,unread:unreadCount}}/>}
  </div></Journey></Administrator.Provider>
}

function Retry({retry,stale=false,session=false}:{retry:()=>void;stale?:boolean;session?:boolean}){
  return <div role="alert">{session?'Session check unavailable.':stale?'Overview could not refresh. Showing earlier data.':'Overview unavailable.'} <Button onClick={retry}>Retry</Button></div>
}
async function readSession(){
  const fresh = await request<Session>('session')
  const prior = cache.getQueryData<Session>(['session'])
  if (prior?.account?.id !== fresh.account?.id || prior?.account?.administrator !== fresh.account?.administrator || prior?.account?.vault_access !== fresh.account?.vault_access || fresh.account?.required) {
    cache.removeQueries({predicate:q=>q.queryKey[0]!=='session'})
  }
  return fresh
}

function App(){
  const [revoked,revoke]=useState(false)
  useEffect(()=>{
    const stop=()=>{revoke(true); cache.clear()}
    access.addEventListener('lost',stop)
    return ()=>access.removeEventListener('lost',stop)
  },[])
  return revoked ? <Retry session retry={()=>revoke(false)}/> : <SessionGate/>
}

function SessionGate(){
  const {brand,refreshBusiness}=useBusiness()
  const pwa=usePwaUpdate()
  const [systemDark,detect]=useState(()=>matchMedia('(prefers-color-scheme: dark)').matches)
  const [guest,preview]=useState('system')
  const [saving,save]=useState(false),[themeError,report]=useState(false)
  useEffect(()=>{
    const scheme=matchMedia('(prefers-color-scheme: dark)')
    const sync=()=>detect(scheme.matches)
    scheme.addEventListener('change',sync)
    authChannel.onmessage=()=>location.replace('/')
    return ()=>{authChannel.onmessage=null;scheme.removeEventListener('change',sync)}
  },[])
  const session=useQuery({queryKey:['session'],queryFn:readSession})
  const signedIn=Boolean(session.data?.user)
  useEffect(()=>{if(signedIn) void refreshBusiness()},[signedIn,refreshBusiness])
  const theme=session.data?.account?.theme||guest
  const dark=theme==='dark'||theme==='system'&&systemDark
  useEffect(() => {
    const version = brand.logo?.split('?v=')[1] || 'default'
    for(const rel of ['icon','apple-touch-icon','manifest']){
      const link=document.querySelector<HTMLLinkElement>(`link[rel="${rel}"]`)
      if(link)link.href=new URL(link.href).pathname+'?v='+encodeURIComponent(version)
    }
  }, [brand.logo])
  useEffect(()=>{document.title='Jasper One · '+brand.display_name},[brand.display_name])
  const palette:Record<string,string[]>={blue:['#174ed0','#91beff'],violet:['#6533ce','#c9afff'],teal:['#006962','#6de5cc'],berry:['#a12576','#fface3'],orange:['#a44300','#ffb576']}
  const personal=palette[session.data?.account?.accent||'business']
  const accent=displayAccent(personal?.[dark?1:0]||(dark?brand.accent_colors.dark:brand.accent_colors.light),dark)
  const accentStyle={'--accent':accent,'--action':accent,'--on-action':dark?'#070915':'white'} as CSSProperties
  async function toggleTheme(){
    if(document.querySelector('[data-profile-draft]')){
      document.querySelector<HTMLElement>('.appearance input:checked')?.focus()
      document.querySelector<HTMLElement>('.profileWarning')?.removeAttribute('hidden')
      return
    }
    const value=dark?'light':'dark'
    if(!session.data?.user){preview(value);return}
    save(true);report(false)
    const body=new FormData();body.set('theme',value);body.set('version',String(session.data.account.version))
    try {
      const account=await accountRequest<Account>('profile',session.data.csrf,body)
      if(cache.getQueryData(['session'])!==session.data){void session.refetch();return}
      const target=document.querySelector('.theme button')?.getBoundingClientRect()
      document.querySelectorAll('.app>.reveal').forEach(node=>node.remove())
      if(target&&CSS.supports('clip-path','circle(10px at 0 0)')&&session.data.account.motion==='expressive'&&!matchMedia('(prefers-reduced-motion:reduce)').matches&&
        /^\/(work|projects|search|customers|profile)?$/.test(location.pathname)){
        const ripple=document.createElement('span')
        ripple.className='reveal'
        ripple.style.background=dark?'#fff':'#272044'
        ripple.style.setProperty('--origin',(target.x+22)+'px '+(target.y+22)+'px')
        document.querySelector('.app')?.append(ripple)
        ripple.addEventListener('animationend',()=>ripple.remove())
        ripple.addEventListener('animationcancel',()=>ripple.remove())
        setTimeout(()=>ripple.remove(),550)
      }
      cache.setQueryData(['session'],{...session.data,account})
    }catch{report(true)}finally{save(false)}
  }
  const [offline,setOffline]=useState(!navigator.onLine)
  useEffect(()=>{
    const update=()=>{
      const online=navigator.onLine
      setOffline(!online)
      if(online) void session.refetch()
    }
    window.addEventListener('offline',update)
    window.addEventListener('online',update)
    return ()=>{window.removeEventListener('offline',update);window.removeEventListener('online',update)}
  },[])
  return <Experience choice={session.data?.account?.motion}><div data-motion={session.data?.account?.motion||'expressive'} className={dark?'dark app':'app'} style={accentStyle}>
    {session.data?.user&&<a className="skipLink" href="#main-content">Skip to main content</a>}
    {!session.data?.account?.required&&<div className="theme"><Button disabled={saving} aria-label={dark?'Use light theme':'Use dark theme'} onClick={toggleTheme}>{dark?<Sun/>:<Moon/>}</Button></div>}
    {themeError&&<p role="alert">Theme could not be saved.</p>}
    {offline && <div className="offline" role="status">Offline · Reconnect to continue</div>}
    <PwaUpdateNotice waiting={pwa.waiting} apply={pwa.apply} reloading={pwa.reloading}/>
    {!offline && session.isError && session.data && <Retry session retry={()=>void session.refetch()}/>}
    {offline && session.isError?<OfflineShell accountId={getActiveAccount()}/>:session.isError&&!session.data?<Retry session retry={()=>void session.refetch()}/>:!session.data?<p role="status" className="p-10">Connecting…</p>:
      session.data.account?.required?<Profile session={session.data}/>:session.data.user && session.data.setup?<Setup session={session.data}/>:session.data.user?<Workspace key={session.data.account.id+':'+session.data.account.administrator+':'+session.data.account.vault_access} session={session.data}/>:<Login session={session.data}/>}
  </div></Experience>
}
createRoot(document.getElementById('root')!).render(<QueryClientProvider client={cache}><BrowserRouter><BusinessProvider><App/></BusinessProvider></BrowserRouter></QueryClientProvider>)
