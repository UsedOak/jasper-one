import {Tile} from './Identity'
import {AuditReason} from './AuditReason'
import {useEffect,useMemo,useState,type MouseEvent} from 'react'
import {useQuery,useQueryClient} from '@tanstack/react-query'
import {Link,useSearchParams} from 'react-router-dom'
import { Button } from './Button'
import {useTask} from './equipmentApi'
import {useBusiness} from './business'
import {Builder} from './WorkflowBuilder'
import './workflows.css'

type Escalation={unit:string,amount:number,anchor:string,due?:string|null,active?:boolean}
type EscalationConfig={unit:string,amount:number,anchor:string}
type NextAction={label?:string,url?:string,blocked?:boolean,reason?:string}
type TaskSource={origin?:string,actor?:string,workflow?:string,revision?:number|null}
type Row={key:string,title:string,type:string,condition:string,unit:string,amount:number,priority:string,party:string,criteria:string,anchor:string,deps:string[],base:string,fixed:string,notify:boolean,escalation?:EscalationConfig|null}
type Spec={kickoff?:{percent:number,platform:string},name:string,description:string,trigger:string,module:string,category:string,classification:string,completedName:string,condition:string,enabled:boolean,holidays:string[],rows:Row[],calendar?:unknown}
type Definition={id:string,series:string,version:number,spec:Spec,actor:string,at:string}
type Catalog={serviceTriggers:string[],recipes:Definition[],manual:string[],events:string[],triggers:string[],criteria:string[],conditions:string[],units:string[],priorities:string[],parties:string[],states:string[],timezone:string,timezoneLabel?:string,escalationUnits?:string[],escalationAnchors?:string[],depositPercent?:number|null}
export type Work={serviceSetup?:string,id:string,title:string,project:string,projectName:string,priority:string,party:string,state:string,timing:string,deadline:string,original:string,completed:string,activated:string,occurred:string,event:string,origin:string,series:string,revision:number,version:number,criteria:string,type:string,signal:string,waitingFor?:string[],dependents?:string[],hold?:{kind:string,reason:string}|null,mode?:string,manual?:boolean,source?:TaskSource|null,nextAction?:NextAction|null,escalated?:string|null,escalation?:Escalation|null}
type History={id:string,subject:string,actor:string,action:string,reason:string,event:string,origin:string,at:string,before?:Work,after?:Work}
type Execution={status:string,version:number,enabled:boolean,paused:boolean,held:boolean,issues:string[],change:boolean,approval:boolean}
type Board={execution?:Execution|null,test?:boolean,projectStatus?:string,editable:boolean,tasks:Work[],history:History[],failures:{id:string,name:string,failures:number,retry:string}[]}
type Review={changes:{title:string,change:string,before:string,after:string,state:string,priority:string}[],token:string}
type ActiveHold={kind:string,reason:string}
type ActiveItem={id:string,title:string,type:string,state:string,party:string,priority:string,deadline:string|null,original:string|null,timing:string,project:string,projectName:string,customerId:string,customerName:string,projectStatus:string,opportunityId?:string|null,opportunityName?:string,series?:string|null,revision?:number|null,workflow?:string,event:string,origin:string,criteria?:string,test:boolean,overdue:boolean,hold?:ActiveHold|null,waitingFor?:string[],dependents?:string[],evidence?:string[],waitingReason?:string,lane?:string,mode?:string,manual?:boolean,source?:TaskSource|null,nextAction?:NextAction|null,escalated?:string|null,escalation?:Escalation|null}
type ActiveFailure={id:string,name:string,project:string,projectName:string,customerId:string,customerName:string,failures:number,retry:string|null,origin:string,series?:string,test:boolean,evidence?:string[]}
type ActiveSummary={at:string,lanes:Record<'overdue'|'ready'|'waiting'|'hold'|'upcoming',ActiveItem[]>,failed:ActiveFailure[],workflows:Record<string,{active:number,projects:number,completed:number}>,summary:Record<string,number>}
type Update=(patch:Record<string,string|undefined>)=>void
let zone='America/New_York'
let zoneName='Eastern time'
const shortZone=()=>zoneName.replace(/\s*time$/i,'')||'Eastern'
const setZone=(timezone?:string,label?:string)=>{
 if(timezone)zone=timezone
 zoneName=label||(timezone&&timezone!=='America/New_York'?timezone.replaceAll('_',' '):'Eastern time')
}
export const clock=(s?:string|null)=>s?new Date(s).toLocaleString('en-US',{timeZone:zone,dateStyle:'medium',timeStyle:'short'}):'No deadline'
const escalationConfigText=(value?:Escalation|EscalationConfig|null)=>value?`${value.amount} ${value.unit.toLowerCase()} from ${value.anchor==='Deadline'?'the deadline':'activation'}`:''
const taskMode=(item:{mode?:string,manual?:boolean,type?:string,criteria?:string})=>{
 if(item.mode==='Manual'||item.mode==='Automatic')return item.mode
 const manual=item.manual??(item.type==='Action'&&item.criteria==='Manual')
 return manual?'Manual':'Automatic'
}
const taskSource=(item:{source?:TaskSource|null,origin?:string,event?:string,workflow?:string,revision?:number|null,series?:string|null})=>{
 const source=item.source
 if(source)return [source.origin||item.origin,source.actor,source.workflow?`${source.workflow}${source.revision?' v'+source.revision:''}`:''].filter(Boolean).join(' · ')
 return [item.event,item.origin,item.workflow&&item.revision?`${item.workflow} v${item.revision}`:item.series?'Workflow':''].filter(Boolean).join(' · ')
}
const escalationFact=(escalation?:Escalation|null,escalated?:string|null)=>{
 if(!escalation&&!escalated)return ''
 const config=escalation?escalationConfigText(escalation):''
 const parts=[config&&`After ${config}`,escalation?.due&&`Threshold ${clock(escalation.due)}`,escalated&&`Escalated ${clock(escalated)}`].filter(Boolean)
 return parts.join(' · ')
}
function row(title='',unit='Immediately',priority='Standard'):Row{
 return {key:crypto.randomUUID(),title,type:'Action',condition:'Always',unit,amount:1,priority,party:'Operator',criteria:'Manual',anchor:'Activation',deps:[],base:'',fixed:'',notify:false}
}
function example():Spec{
 return {kickoff:undefined,name:'Website kickoff',description:'Plan purchases and the initial design after verified acceptance, signing and deposit.',trigger:'Website release verified',module:'Projects',category:'Website',classification:'',completedName:'',condition:'Always',enabled:false,holidays:[],
 rows:[{...row('Purchase domain','Immediately','High'),condition:'Needs domain'},{...row('Purchase hosting','Immediately','High'),condition:'Needs hosting'},
 {...row('Produce first customer design preview','Hours'),amount:72,anchor:'Event'}]}
}
async function call<T>(csrf:string,body:object):Promise<T>{
 const r=await fetch('/api/workflows',{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':csrf},body:JSON.stringify(body)})
 const data=await r.json()
 if(!r.ok)throw Error(data.detail||data[0]||'Check access and reload.')
 return data
}
function useCatalog(csrf:string){return useQuery({queryKey:['recipes'],queryFn:()=>call<Catalog>(csrf,{action:'catalog'}),retry:false})}
function useActive(csrf:string){return useQuery({queryKey:['workflow-active'],queryFn:()=>call<ActiveSummary>(csrf,{action:'active'}),retry:false,refetchInterval:30000})}
type ActiveResult=ReturnType<typeof useActive>
export function useProjectBoard(csrf:string,project:string){
 return useQuery({queryKey:['work',project],queryFn:()=>call<Board>(csrf,{project,action:'list'}),retry:false,refetchInterval:q=>q.state.data?.execution?30000:false})
}
function select(title:string,values:string[],value:string,change:(v:string)=>void){
 return <label>{title}<select value={value} onChange={e=>change(e.target.value)}>{values.map(k=><option key={k}>{k}</option>)}</select></label>
}
function Timing({r,update,c}:{r:Row,update:(v:Partial<Row>)=>void,c:Catalog}){
 return <>
 {select('Due',c.units,r.unit,unit=>update({unit,anchor:unit==='Immediately'?'Activation':r.anchor}))}
 {!['Immediately','None','Fixed'].includes(r.unit)&&<label>Interval<input type="number" min="0" max="3660" required value={r.amount} onChange={e=>update({amount:Number(e.target.value)})}/></label>}
 {r.unit==='Fixed'?<label>Deadline · {shortZone()}<input type="datetime-local" value={r.fixed} required onChange={e=>update({fixed:e.target.value})}/></label>:r.unit!=='None'&&select('Count from',['Activation','Event',...(r.deps.length?['Prerequisite']:[])],r.anchor,anchor=>update({anchor}))}
 {select('Priority',c.priorities,r.priority,priority=>update({priority}))}
 {select('Responsible',c.parties,r.party,party=>update({party}))}
 </>
}
function Preview({s}:{s:Spec}){
 return <div className="flowPreview"><h3>When · {s.trigger} {s.completedName}</h3>
 {s.kickoff&&<p>{s.kickoff.platform} · {s.kickoff.percent}% deposit · Synthetic only</p>}
 <p>{s.category} · {s.classification||'All services'} · {s.condition} · {s.enabled?'Enabled on save':'Disabled'}</p>
 {s.rows.map((r,i)=><p key={r.key}><b>{i+1}. {r.type} · {r.title}</b> · {r.condition} · {r.unit==='Fixed'?r.fixed:r.unit==='None'?'No deadline':(r.unit==='Immediately'?'Immediately':r.amount+' '+r.unit)+' from '+r.anchor} · {r.priority} · {r.party} · {r.criteria}
 {r.escalation?` · Escalates after ${escalationConfigText(r.escalation)}`:''}
 {r.deps.length?' · After '+r.deps.map(k=>s.rows.find(a=>a.key===k)?.title).join(', '):' · Independent'}</p>)}
 </div>
}

const numberWords=['zero','one','two','three','four','five','six','seven','eight','nine','ten']
const numberName=(n:number)=>numberWords[n]||String(n)
function listTitles(titles:string[],limit=6){
 const clean=titles.map(title=>title.trim()).filter(Boolean)
 if(clean.length<=limit)return clean.length<2?clean[0]||'':clean.length===2?`${clean[0]} and ${clean[1]}`:`${clean.slice(0,-1).join(', ')} and ${clean[clean.length-1]}`
 return `${clean.slice(0,limit).join(', ')} and ${clean.length-limit} more`
}
function scopeText(s:Spec){
 return `${s.module} · ${s.category==='Any'?'All categories':s.category}${s.classification?` · ${s.classification}`:' · All services'}`
}
function triggerSentence(s:Spec){
 const phrases:Record<string,string>={
  'Website release verified':'the website release is verified',
  'Deposit verified':'the required deposit is verified',
  'Agreement executed':'the agreement is signed',
  'Synthetic project kickoff':'a test opportunity qualifies',
  'Work requested':'work is requested',
  'Customer approval':'the customer gives approval',
  'Customer feedback':'the customer gives feedback',
  'Deposit attested':'a deposit is attested',
  'project.created':'a project is created',
  'project.updated':'a project is updated',
  'project.equipment_linked':'equipment is linked to a project',
  'project.material_linked':'a file is linked to a project',
 }
 const trigger=s.completedName&&s.trigger==='Action completed'?`${s.completedName} is completed`:(phrases[s.trigger]||`the ${s.trigger.charAt(0).toLowerCase()+s.trigger.slice(1)} event occurs`)
 const actions=s.rows.filter(r=>r.type==='Action')
 const events=s.rows.filter(r=>r.type==='Event')
 const parts:string[]=[]
 if(actions.length){
  const titles=listTitles(actions.map(r=>r.title))
  parts.push(`${numberName(actions.length)} action${actions.length===1?'':'s'}${titles?` for ${titles}`:''}`)
 }
 if(events.length){
  const names=listTitles(events.map(r=>r.title))
  parts.push(`${numberName(events.length)} internal event${events.length===1?'':'s'}${names?` (${names})`:''}`)
 }
 const outcome=parts.length?`create ${parts.join(' and ')}`:'create no outcomes'
 const condition=s.condition==='Always'?'':` · ${s.condition}`
 return `When ${trigger}, ${outcome}.${condition}`
}
function outcomeText(s:Spec){
 const actions=s.rows.filter(r=>r.type==='Action').length
 const events=s.rows.filter(r=>r.type==='Event').length
 return `${s.rows.length} outcome${s.rows.length===1?'':'s'} · ${actions} action${actions===1?'':'s'} · ${events} internal event${events===1?'':'s'}`
}
function menuAction(event:MouseEvent<HTMLButtonElement>,action:()=>void){
 event.currentTarget.closest('details')?.removeAttribute('open')
 action()
}

function Directory({c,active,params,update,edit}:{c:Catalog;active:ActiveResult;params:URLSearchParams;update:Update;edit:(r:Definition)=>void}){
 const q=(params.get('q')||'').trim().toLowerCase()
 const status=params.get('status')||'all'
 const kind=params.get('type')||'all'
 const current=useMemo(()=>c.recipes.filter((r,i)=>c.recipes.findIndex(x=>x.series===r.series)===i),[c.recipes])
 const filtered=current.filter(r=>{
  const haystack=[r.spec.name,r.spec.description,r.spec.trigger,scopeText(r.spec),...r.spec.rows.map(x=>x.title)].join(' ').toLowerCase()
  if(q&&!haystack.includes(q))return false
  if(status==='enabled'&&!r.spec.enabled)return false
  if(status==='disabled'&&r.spec.enabled)return false
  if(kind==='template'&&!r.spec.kickoff)return false
  if(kind==='workflow'&&r.spec.kickoff)return false
  return true
 })
 const filteredActive=!!(q||status!=='all'||kind!=='all')
 const history=params.get('history')||''
 function clear(){update({q:undefined,status:undefined,type:undefined})}
 return <>
  <div className="projectFields wfFilters">
   <label>Search workflows<input type="search" aria-label="Search workflows" placeholder="Name, trigger or scope" value={params.get('q')||''} onChange={e=>update({q:e.target.value||undefined})}/></label>
   <label>State<select aria-label="Workflow state filter" value={status} onChange={e=>update({status:e.target.value==='all'?undefined:e.target.value})}><option value="all">All states</option><option value="enabled">Enabled</option><option value="disabled">Disabled</option></select></label>
   <label>Type<select aria-label="Workflow type filter" value={kind} onChange={e=>update({type:e.target.value==='all'?undefined:e.target.value})}><option value="all">All types</option><option value="workflow">Workflows</option><option value="template">Kickoff templates</option></select></label>
  </div>
  {!current.length&&<p>No workflows yet. Start with the editable website kickoff example.</p>}
  {!!current.length&&!filtered.length&&<div className="panel projectCard"><h3>No matching workflows</h3><p>No configured rules match these filters.</p><Button onClick={clear}>Clear filters</Button></div>}
  <div className="workflowList">
   {filtered.map(r=>{
    const usage=active.data?.workflows?.[r.series]
    const openHistory=history===r.series
    const template=!!r.spec.kickoff
    const revisions=c.recipes.filter(x=>x.series===r.series).sort((a,b)=>b.version-a.version)
    return <article className="panel projectCard workflowCard" key={r.id}>
     <div className="wfCardHead">
      <div><h2>{r.spec.name} · v{r.version}</h2><p className="wfMeta">{scopeText(r.spec)}</p></div>
      <div className="wfBadges"><span className={`stateTag ${r.spec.enabled?'on':'off'}`}>{r.spec.enabled?'Enabled':'Disabled'}</span>
       <span className={template?'typeTag eventTag':'typeTag'}>{template?'Kickoff template':'Workflow'}</span></div>
     </div>
     <p className="wfSentence">{triggerSentence(r.spec)}</p>
     <p className="wfMeta">{outcomeText(r.spec)} · Version {r.version}{r.spec.kickoff?` · ${r.spec.kickoff.percent}% deposit · ${r.spec.kickoff.platform} · Synthetic only`:''}</p>
     <p className="wfMeta">Active instances · {active.isError?'Unavailable':!active.data?'Loading…':usage?`${usage.projects} project${usage.projects===1?'':'s'} · ${usage.active} open item${usage.active===1?'':'s'}`:'None'}</p>
     <div className="projectLine wfActions">
      {!template&&<Button onClick={()=>edit(r)}>Edit workflow</Button>}
      <Button aria-expanded={openHistory} onClick={()=>update({history:openHistory?undefined:r.series})}>History</Button>
      <details className="wfMenu"><summary>More</summary><div>
       <button type="button" onClick={event=>menuAction(event,()=>{update({view:'active',series:r.series,group:undefined,aq:undefined});window.scrollTo(0,0)})}>View active work</button>
       <button type="button" onClick={event=>menuAction(event,()=>update({history:r.series}))}>Show revision history</button>
      </div></details>
     </div>
     {openHistory&&<section className="wfHistory" aria-label={`Revision history for ${r.spec.name}`}>
      <h3>Revision history ({revisions.length})</h3>
      {revisions.map(v=><article className="wfRevision" key={v.id}>
       <p><strong>v{v.version}</strong> {v.id===r.id&&<span className="typeTag">Current</span>} · {clock(v.at)} · {v.actor} · {v.spec.enabled?'Enabled':'Disabled'}</p>
       <Preview s={v.spec}/>
      </article>)}
      <p className="wfMeta">Execution history stays with each linked project under Project actions · Workflow activity.</p>
     </section>}
    </article>
   })}
  </div>
  {filteredActive&&<p className="wfMeta">Showing {filtered.length} of {current.length} workflow{current.length===1?'':'s'}.</p>}
 </>
}

function workflowLabel(item:ActiveItem){
 if(item.series)return `${item.workflow||'Workflow'} v${item.revision||1}`
 return `${item.event} · Manual or additional action`
}
function activeLead(item:ActiveItem){
 if(item.overdue){
  if(item.hold)return `Overdue and on hold — ${item.hold.kind==='automatic'?'Automatic hold':'Manual hold'}: ${item.hold.reason}`
  if(item.waitingFor?.length)return `Overdue and waiting for ${item.waitingFor.join(', ')}`
  if(item.waitingReason&&item.waitingReason!=='Waiting')return `Overdue and blocked — ${item.waitingReason}`
  return 'Overdue — available to manage now'
 }
 if(item.hold)return `${item.hold.kind==='automatic'?'Automatic hold':'Manual hold'} · ${item.hold.reason}`
 if(item.waitingFor?.length)return `Waiting for ${item.waitingFor.join(', ')}`
 if(item.waitingReason&&item.waitingReason!=='Waiting')return `${item.waitingReason} · responsible party: ${item.party}`
 if(item.lane==='upcoming')return `Available now · upcoming deadline · ${item.timing}`
 return `Next available action · ready now · ${item.priority}`
}
function resumeText(item:ActiveItem){
 if(item.hold?.kind==='automatic'){
  if(/evidence|test|workflow/i.test(item.hold.reason)||item.evidence?.some(line=>/workflow evidence|evidence/i.test(line)))return 'Review the original evidence in the project. Resuming held work requires an explicit reason and current evidence.'
  return 'Resolve the automatic hold in the project. Existing review and reason requirements apply.'
 }
 if(item.hold?.kind==='manual')return 'Open project actions and resume with a reason.'
 if(item.state==='Pending prerequisites')return 'Complete the required actions. Prerequisites release this work when finished.'
 if(item.state==='Waiting')return 'Open project actions to update the status or responsible party with a reason.'
 if(item.party!=='Operator')return `Waiting for ${item.party}. Reassign or update this work in project actions with a reason.`
 return 'Open project actions to manage, reschedule or complete this work.'
}
function ActiveCard({item}:{item:ActiveItem}){
 const kind=item.hold?`${item.hold.kind==='automatic'?'Automatic':'Manual'} hold`:''
 const mode=taskMode(item)
 const next=item.nextAction
 const escalation=escalationFact(item.escalation,item.escalated)
 return <article className={`activeItem ${item.overdue?'isOverdue':''}`}>
  <div className="activeHead">
   <div>
    <h4><Link to={'/projects/'+item.project}>{item.title}</Link></h4>
    <p className="activeLead">{activeLead(item)}</p>
    <p className="activeMeta">{item.projectName} · {item.customerName} · {item.priority} · Responsible: {item.party}{next?.label?` · Next: ${next.label}`:''}</p>
    {next?.url?<p className="activeNext"><Link to={next.url}>{next.label||'Open next action'}</Link></p>:next?.blocked&&next.reason?<p className="activeNext">{next.reason}</p>:null}
   </div>
   <div className="activeTags">
    {item.overdue&&<span className="lateTag">Overdue</span>}
    <span className="typeTag">{item.state}</span>
    <span className="typeTag modeTag">{mode}</span>
    {item.escalated&&<span className="typeTag escalationTag">Escalated</span>}
    {item.hold&&<span className="typeTag">{kind}</span>}
    {item.test&&<span className="testTag">Test only · Synthetic</span>}
   </div>
  </div>
  <details className="activeDetails"><summary>Details &amp; evidence</summary>
   <dl className="activeFacts">
    <div><dt>Workflow</dt><dd>{workflowLabel(item)} · {item.origin} · {item.type==='Event'?'Internal event':item.criteria} · {mode}</dd></div>
    <div><dt>Source</dt><dd>{taskSource(item)||'Workflow'}</dd></div>
    <div><dt>Deadline</dt><dd>{item.timing} · {item.deadline?clock(item.deadline):'No deadline'} · Original due {clock(item.original)}</dd></div>
    {item.hold&&<div><dt>Waiting party and reason</dt><dd>Responsible: {item.party} · {item.hold.reason}</dd></div>}
    {escalation&&<div><dt>Escalation</dt><dd>{escalation}</dd></div>}
    <div><dt>Linked project</dt><dd><Link to={'/projects/'+item.project}>{item.projectName} · {item.projectStatus}</Link></dd></div>
    {item.opportunityId&&<div><dt>Linked opportunity</dt><dd><Link to={`/customers/${item.customerId}?tab=opportunities#${item.opportunityId}`}>{item.opportunityName||'Opportunity'}</Link></dd></div>}
    {!!item.waitingFor?.length&&<div><dt>Waiting for</dt><dd>{item.waitingFor.join(', ')}</dd></div>}
    {item.hold&&!item.waitingFor?.length&&<div><dt>Hold</dt><dd><strong>{kind}</strong> · {item.hold.reason}</dd></div>}
    {!!item.dependents?.length&&<div><dt>Dependent outcomes</dt><dd>{item.dependents.join(', ')}</dd></div>}
    {!!item.evidence?.length&&<div><dt>Outstanding evidence</dt><dd><ul className="evidenceList">{item.evidence.map((line,index)=><li key={index}>{line}</li>)}</ul></dd></div>}
    <div><dt>Next action</dt><dd>{next?.url?<Link to={next.url}>{next.label||'Open next action'}</Link>:next?.reason||next?.label||resumeText(item)}</dd></div>
   </dl>
  </details>
 </article>
}

function ActiveView({c,active,params,update}:{c:Catalog;active:ActiveResult;params:URLSearchParams;update:Update}){
 const laneKeys=['overdue','ready','waiting','hold','upcoming','failed'] as const
 const rawLane=params.get('group')||'all'
 const lane=laneKeys.includes(rawLane as typeof laneKeys[number])?rawLane:'all'
 const series=params.get('series')||''
 const q=(params.get('aq')||'').trim().toLowerCase()
 if(active.isError)return <section className="panel projectCard"><h2>Active work</h2><p role="alert">Active work unavailable. <Button onClick={()=>active.refetch()}>Retry</Button></p></section>
 if(!active.data)return <section className="panel projectCard"><h2>Active work</h2><p role="status">Loading active work…</p></section>
 const data=active.data
 const matches=(item:ActiveItem)=>(!series||item.series===series)&&(!q||[item.title,item.projectName,item.customerName,item.workflow,item.state,item.priority,item.party].join(' ').toLowerCase().includes(q))
 const lanes:Record<'overdue'|'ready'|'waiting'|'hold'|'upcoming',ActiveItem[]>={overdue:[],ready:[],waiting:[],hold:[],upcoming:[]}
 for(const key of Object.keys(lanes) as (keyof typeof lanes)[])lanes[key]=data.lanes[key].filter(matches)
 const visibleFailures=data.failed.filter(f=>(!series||f.series===series)&&(!q||[f.name,f.projectName,f.customerName].join(' ').toLowerCase().includes(q)))
 const counts={overdue:lanes.overdue.length,ready:lanes.ready.length,waiting:lanes.waiting.length,hold:lanes.hold.length,upcoming:lanes.upcoming.length,failed:visibleFailures.length}
 const total=Object.values(counts).reduce((sum,n)=>sum+n,0)
 const selectedWorkflowName=series?(c.recipes.find(r=>r.series===series)?.spec.name||'Selected workflow'):''
 const testFailures=visibleFailures.filter(f=>f.test)
 const groups=[['overdue','Overdue'],['ready','Ready now'],['waiting','Waiting or blocked'],['hold','On hold'],['upcoming','Upcoming'],['failed','Failed event attempts']] as const
 function clearAll(){update({group:undefined,series:undefined,aq:undefined})}
 return <>
  <div className="activeSummary panel">
   <p className="workHeadline"><strong>{!!visibleFailures.length&&testFailures.length?`${testFailures.length} failed test event${testFailures.length===1?' needs':'s need'} review`:counts.overdue?`${counts.overdue} overdue item${counts.overdue===1?' needs':'s need'} attention`:counts.ready?`${counts.ready} ready item${counts.ready===1?'':'s'}`:counts.hold?`${counts.hold} item${counts.hold===1?'':'s'} on hold`:counts.waiting?`${counts.waiting} waiting item${counts.waiting===1?'':'s'}`:counts.upcoming?`${counts.upcoming} upcoming deadline${counts.upcoming===1?'':'s'}`:'No active work'}</strong></p>
   <p className="wfMeta">{data.summary.overdue} overdue · {data.summary.ready} ready · {data.summary.waiting} waiting · {data.summary.hold} on hold · {data.summary.upcoming} upcoming · {data.summary.failed} failed · {zoneName}</p>
   {!!testFailures.length&&<p className="testFailureNotice" role="status"><span className="testTag">Test only · Synthetic</span> {testFailures.map((f,index)=><span key={f.id}>{index>0&&' · '}<Link to={'/projects/'+f.project}>{f.name} · {f.projectName} · {f.failures} failed attempt{f.failures===1?'':'s'}</Link></span>)}</p>}
   {series&&<p className="filterNote">Workflow filter · <strong>{selectedWorkflowName}</strong> <Button onClick={()=>update({series:undefined})}>Clear workflow filter</Button></p>}
  </div>
  <div className="projectFields activeFilters">
   <label>Search active work<input type="search" aria-label="Search active work" placeholder="Action, project, workflow or party" value={params.get('aq')||''} onChange={e=>update({aq:e.target.value||undefined})}/></label>
   <div className="filterButtons" role="group" aria-label="Active work filters">
    <Button aria-pressed={lane==='all'} onClick={()=>update({group:undefined})}>All · {total}</Button>
    {groups.map(([key,label])=><Button key={key} aria-pressed={lane===key} onClick={()=>update({group:key})}>{label} · {counts[key]}</Button>)}
   </div>
  </div>
  {(lane!=='all'||series||q)&&<div className="projectLine"><Button onClick={clearAll}>Clear active work filters</Button></div>}
  {!total&&!series&&!q&&lane==='all'&&<section className="panel projectCard"><h3>No active work</h3><p>No open actions, holds or failed events in active projects.</p></section>}
  {!total&&(lane!=='all'||series||q)&&<section className="panel projectCard"><h3>No matching active work</h3><p>Change or clear the filters to see more work.</p></section>}
  {groups.map(([key,title])=>{
   if(lane!=='all'&&lane!==key)return null
   if(key==='failed'){
    if(!visibleFailures.length)return lane==='failed'?<section className="panel projectCard activeGroup" key={key} aria-label={title}><h2>{title}</h2><p>No failed event attempts{series?' for this workflow':''}.</p></section>:null
    return <section className="panel projectCard activeGroup" key={key} aria-label={title}>
     <h2>{title} <span className="countTag">{visibleFailures.length}</span></h2>
     {visibleFailures.map(f=><article className="activeItem" key={f.id}>
      <div className="activeHead"><div><h4><Link to={'/projects/'+f.project}>{f.name}</Link></h4>
       <p className="activeLead">{f.failures} failed attempt{f.failures===1?'':'s'} · {f.retry?`Next retry ${clock(f.retry)}`:'Needs review'}</p>
       <p className="activeMeta">{f.projectName} · {f.customerName} · {f.origin}</p></div>
       <div className="activeTags">{f.test&&<span className="testTag">Test only · Synthetic</span>}</div></div>
      <details className="activeDetails"><summary>Details &amp; diagnostics</summary>
       <dl className="activeFacts">
        <div><dt>Linked project</dt><dd><Link to={'/projects/'+f.project}>{f.projectName}</Link></dd></div>
        {!!f.evidence?.length&&<div><dt>Outstanding evidence</dt><dd><ul className="evidenceList">{f.evidence.map((line,index)=><li key={index}>{line}</li>)}</ul></dd></div>}
        <div><dt>Next step</dt><dd>Open project actions to review diagnostics and retry the event with a reason.</dd></div>
       </dl>
      </details>
           </article>)}
    </section>
   }
   const items=lanes[key]
   if(!items.length)return lane===key?<section className="panel projectCard activeGroup" key={key} aria-label={title}><h2>{title}</h2><p>No items in this group.</p></section>:null
   return <section className="panel projectCard activeGroup" key={key} aria-label={title}>
    <h2>{title} <span className="countTag">{items.length}</span></h2>
    {items.map(item=><ActiveCard item={item} key={item.id}/>)}
   </section>
  })}
 </>
}

export function Business({csrf}:{csrf:string}){
 const business=useBusiness()
 const [params,setParams]=useSearchParams()
 const [builder,openBuilder]=useState<{template:boolean,initial?:Definition}|null>(null)
 const catalog=useCatalog(csrf)
 const active=useActive(csrf)
 const raw=params.get('view')
 const view=raw==='active'?'active':'workflows'
 useEffect(()=>{window.scrollTo(0,0)},[view])
 function update(patch:Record<string,string|undefined>){
  const next=new URLSearchParams(window.location.search)
  for(const [key,value] of Object.entries(patch)){
   if(value===undefined||value==='')next.delete(key)
   else next.set(key,value)
  }
  setParams(next)
 }
 if(!catalog.data)return <p>{catalog.isError?'Configuration unavailable':'Loading workflows…'}</p>
 const c=catalog.data
 setZone(c.timezone||business.calendar?.timezone,c.timezoneLabel||business.calendar?.label)
 const heading=view==='workflows'?'Workflows':'Active work'
 function navSearch(target:'workflows'|'active'){
  const next=new URLSearchParams(params)
  if(target==='workflows')next.delete('view')
  else next.set('view',target)
  next.delete('page')
  const query=next.toString()
  return query?'?'+query:''
 }
 return <section className="projectArea flow">
  <div className="projectLine flowHeading">
   <h1 className="moduleHead"><Tile of="/workflows" size={43}/><span>{heading}</span></h1>
   {!builder&&view==='workflows'&&<Button variant="primary" onClick={()=>openBuilder({template:false})}>New workflow</Button>}
  </div>
  {builder?<Builder template={builder.template} c={c} csrf={csrf} initial={builder.initial} close={()=>openBuilder(null)}/>:<>
   <nav className="flowNav" aria-label="Workflow workspace">
    {([['workflows','Workflows','Configured rules'],['active','Active work','Needs attention']] as const).map(([key,label,note])=>
     <Link key={key} to={navSearch(key)} aria-label={label} aria-current={view===key?'page':undefined}>{label}<small>{note}</small></Link>)}
   </nav>
   {view==='workflows'&&<Directory c={c} active={active} params={params} update={update} edit={definition=>openBuilder({template:false,initial:definition})}/>}
   {view==='active'&&<ActiveView c={c} active={active} params={params} update={update}/>}
  </>}
 </section>
}

export function WorkPanel({csrf,project,version,website}:{csrf:string,project:string,version?:number,website?:string}){
 const {data:c,isError}=useCatalog(csrf),cache=useQueryClient(),task=useTask()
 const queryKey=['work',project]
 const {data:b,isError:failed}=useProjectBoard(csrf,project)
 const [mode,set]=useState(''),[w,pick]=useState<Work>(),[draft,change]=useState(()=>row('','None'))
 const [review,show]=useState<Review>(),[key,id]=useState(()=>crypto.randomUUID()),[state,status]=useState(''),[adjust,toggle]=useState(false)
 const [returnTo,setReturnTo]=useState('')
 const [outcome,notify]=useState('')
 const business=useBusiness()
 setZone(c?.timezone||business.calendar?.timezone,c?.timezoneLabel||business.calendar?.label)
 useEffect(()=>{
  if(version&&b?.execution&&b.execution.version>version)void cache.invalidateQueries({queryKey:['project',project]})
 },[cache,project,version,b?.execution?.version])
 useEffect(()=>{
  if(mode||!returnTo)return
  const node=document.getElementById('work-manage-'+returnTo)
  setReturnTo('')
  if(node)node.focus({preventScroll:true})
  else document.querySelector<HTMLElement>('#project-work h2')?.focus()
 },[mode,returnTo])
 if(!c||!b)return <p>{failed||isError?'Actions unavailable. Reload to retry.':'Loading actions…'}</p>
 function open(m:string,item?:Work){
  if(m)notify('')
  set(m);pick(item);change(row('','None'));toggle(false);status(item?.state||'');show(undefined);id(crypto.randomUUID())
  if(m==='apply')task.run(async()=>show(await call<Review>(csrf,{action:'review',project,signal:item?.signal,series:item?.series})))
 }
 function closeForm(){
  if(mode==='edit'&&w?.id)setReturnTo(w.id)
  open('')
 }
 const editable=b.editable&&!b.execution?.held&&!b.execution?.paused
 const active=b.tasks.filter(x=>!closed(x)),done=b.tasks.filter(closed)
 const projectHold=b.execution?.held?{kind:'automatic',reason:'Workflow evidence needs review. Review original evidence in the project and resume with a reason.'}
  :b.execution?.change||b.execution?.approval?{kind:'automatic',reason:[b.execution.change?'Change request is open.':'',b.execution.approval?'Approval is pending.':''].filter(Boolean).join(' ')}
  :b.execution?.paused?{kind:'automatic',reason:'Execution is paused by a hold.'}
  :b.projectStatus==='On hold'?{kind:'manual',reason:'Project status is On hold.'}
  :null
 const holdFor=(x:Work)=>x.state==='On hold'?(x.hold||{kind:'manual',reason:'Set by an operator. Resume with a reason in the project.'}):projectHold
 const overdue=active.filter(x=>x.timing==='Overdue')
 const later=active.filter(x=>x.timing!=='Overdue')
 const held=later.filter(x=>!!holdFor(x))
 const remaining=later.filter(x=>!holdFor(x))
 const blocked=remaining.filter(x=>x.state==='Pending prerequisites'||x.state==='Waiting'||x.party!=='Operator'||!['Ready','In progress'].includes(x.state))
 const readyNow=remaining.filter(x=>!blocked.includes(x)&&x.type==='Action'&&x.timing!=='Upcoming')
 const upcoming=remaining.filter(x=>!blocked.includes(x)&&(x.timing==='Upcoming'||x.type==='Event'))
 const blockedOrHeld=active.filter(x=>!!holdFor(x)||blocked.includes(x))
 const urgentBlocked=blockedOrHeld.filter(x=>x.priority==='Critical'||x.timing==='Overdue')
 const actionTotal=b.tasks.filter(x=>x.type==='Action').length
 const completedActions=done.filter(x=>x.state==='Completed'&&x.type==='Action').length
 const late=overdue.length
 const headline=projectHold?`Project paused · ${projectHold.kind==='automatic'?'Automatic hold':'Manual hold'}`
  :late?`${late} overdue action${late===1?' needs':'s need'} attention`
  :readyNow.length?`${readyNow.length} ready now`
  :blockedOrHeld.length?`${blockedOrHeld.length} blocked or waiting`
  :upcoming.length?`${upcoming.length} upcoming deadline${upcoming.length===1?'':'s'}`
  :'No open actions'
 function waitingText(x:Work){
  if(x.state==='Pending prerequisites')return x.waitingFor?.length?`Waiting for ${x.waitingFor.join(', ')}`:'Waiting for prerequisites'
  if(x.state==='Waiting')return 'Marked Waiting'
  if(x.type==='Event')return 'Scheduled internal event'
  if(x.party!=='Operator')return `Waiting on ${x.party}`
  return 'Waiting'
 }
 function reasonText(x:Work){
  const hold=holdFor(x)
  if(hold)return `${hold.kind==='automatic'?'Automatic hold':'Manual hold'} · ${hold.reason}`
  return waitingText(x)
 }
 function group(title:string,items:Work[],reason=false){
 return items.length?<section className="workGroup" aria-label={title}><h3>{title}</h3>{items.map(x=><div className={`workLine ${x.timing==='Overdue'?'isOverdue':''}`} key={x.id}>
 <div><strong>{x.title}</strong> <span className="typeTag modeTag">{taskMode(x)}</span> · {x.state} · {x.party}<p>{x.priority} · <b className={x.timing==='Overdue'?'late':''}>{x.timing}</b> {x.deadline&&clock(x.deadline)} {x.completed&&'Completed '+clock(x.completed)}{x.escalated&&' · Escalated '+clock(x.escalated)}</p>
 {(reason||x.timing==='Overdue'&&(holdFor(x)||blocked.includes(x)))&&<p className="reasonLine">{reasonText(x)} · Responsible: {x.party}</p>}
 {x.nextAction&&<p className="nextActionLine">{x.nextAction.url?<Link to={x.nextAction.url}>{x.nextAction.label||'Open next action'}</Link>:x.nextAction.reason||x.nextAction.label}</p>}
 <small>{x.event} · {x.origin} {x.revision&&' · v'+x.revision} · {x.type==='Event'?'Internal event':x.criteria} · {taskSource(x)} · Original due {clock(x.original)}{x.waitingFor?.length?` · Waiting for ${x.waitingFor.join(', ')}`:''}{x.escalation&&!x.escalated?` · ${escalationFact(x.escalation,x.escalated)}`:''}</small></div>
 {website&&x.serviceSetup&&editable&&<Link to={'/websites/'+website+'?setup='+x.serviceSetup}>Review {x.serviceSetup.toLowerCase()} coverage</Link>}
 {editable&&!closed(x)&&<Button id={'work-manage-'+x.id} onClick={()=>open('edit',x)}>Manage</Button>}
 </div>)}</section>:null
 }
 const showHoldReason=projectHold?`${projectHold.kind==='automatic'?'Automatic hold':'Manual hold'} · ${projectHold.reason}`:''
 return <section className="panel projectCard flow" id="project-work"><h2 tabIndex={-1}>Project actions</h2>
 {outcome&&<p role="status">{outcome}
   {outcome.includes('unavailable')&&<Button onClick={()=>void cache.refetchQueries({type:'active'},{throwOnError:true}).then(()=>notify('Refreshed')).catch(()=>notify(outcome))}>Refresh</Button>}</p>}
 <div className="workSummary" aria-label="Work summary">
  <p className="workHeadline"><strong>{headline}</strong></p>
  {showHoldReason&&<p className="reasonLine">{showHoldReason}</p>}
  <p>{done.filter(x=>x.state==='Completed'&&x.type==='Action').length} of {actionTotal} actions completed · Overdue {late} · Ready {readyNow.length} · Upcoming {upcoming.length} · Blocked {blockedOrHeld.length} · Failed {b.failures.length} · {zoneName}</p>
  {!!urgentBlocked.length&&<div className="urgentBlocked"><strong>Urgent blocked work</strong><ul>{urgentBlocked.slice(0,5).map(x=><li key={x.id}>{x.title} · {reasonText(x)} · Responsible: {x.party}</li>)}</ul>{urgentBlocked.length>5&&<small>and {urgentBlocked.length-5} more</small>}</div>}
 </div>
 {editable&&!mode&&<div className="projectLine workActionsBar"><Button variant="primary" onClick={()=>open('add')}>Add action</Button><Link to="/business?view=workflows">Configure workflows</Link>
 {b.tasks.filter((x,i,a)=>x.series&&a.findIndex(t=>t.series===x.series&&t.signal===x.signal)===i&&!a.some(t=>t.series===x.series&&t.signal===x.signal&&t.revision===c.recipes.find(r=>r.series===x.series)?.version)).map(x=>{
 const latest=c.recipes.find(r=>r.series===x.series)
 return latest?.spec.enabled&&latest.version>x.revision?<Button key={x.id} onClick={()=>open('apply',x)}>Review {latest.spec.name} v{latest.version} · {clock(x.occurred)}</Button>:null
 })}</div>}
 {b.failures.map(f=><p key={f.id} role="alert" className="failureLine">{b.test&&<span className="testTag">Test only · Synthetic</span>} {f.name} · {f.failures} failed attempts · {f.retry?'Retry '+clock(f.retry):'Needs review'} {b.editable&&<Button onClick={()=>open('retry',{id:f.id} as Work)}>Retry event</Button>}</p>)}
 {mode&&<form key={key} ref={el=>{if(el&&el.dataset.open!==key){el.dataset.open=key;el.scrollIntoView({block:"nearest"})}}} className="projectForm" onSubmit={e=>{
 e.preventDefault()
 const f=new FormData(e.currentTarget)
 task.run(async()=>{
 const result=await call<Board>(csrf,{project,key,action:mode,id:w?.id,version:w?.version,signal:w?.signal,series:w?.series,token:review?.token,confirmed:f.has('confirmed'),reason:f.get('reason'),
 ...(mode==='add'?{spec:{...example(),rows:[draft]}}:mode==='edit'?{state,priority:f.get('priority'),...(f.has('party')?{party:f.get('party')}:{}),...(adjust?{deadline:f.get('deadline')}:{})}:{})})
 await cache.cancelQueries({queryKey,exact:true})
 cache.setQueryData(queryKey,result)
 notify(mode==='edit'&&state==='Completed'?'Action completed':'Changes saved')
 closeForm()
 if(!w)setReturnTo('heading')
 const targets=['work','overview','project','projects','kickoffs','workflow-active','alerts','notificationSummary']
 await Promise.all(targets.map(key=>cache.invalidateQueries({queryKey:[key]},{throwOnError:true})))
   .catch(()=>notify('Saved · refresh unavailable'))
 })
 }}>
 <h3>{{add:'New project action',edit:w?.title,apply:'Review changes',retry:'Retry failed event'}[mode]}</h3>
 {mode==='apply'&&review?.changes.map((d,i)=><p key={i}>{d.change} · {d.title} · {d.state} {d.priority} · {clock(d.before)} → {clock(d.after)}</p>)}
 {mode==='edit'&&w&&<><p>Only this action changes. {state==='Completed'?'Completing this action releases eligible dependents.':['Skipped','Cancelled'].includes(state)?'Skipping or cancelling leaves dependent work blocked.':state!==w.state?'Changing the status changes how this action appears in project work.':'Update the status, responsible party or deadline with a reason.'} {b.execution?.enabled?'All execution tasks are required.':''}</p>
 {!!w.dependents?.length&&<p className="reasonLine">Dependent outcomes: {w.dependents.join(', ')}. {state==='Completed'?'They become eligible after completion.':['Skipped','Cancelled'].includes(state)?'They stay blocked.':'They still wait for completion.'}</p>}</>}
 <div className="projectFields">
 {mode==='add'&&<><label>Action name<input required value={draft.title} onChange={e=>change({...draft,title:e.target.value})}/></label><Timing c={c} r={draft} update={v=>change({...draft,...v})}/></>}
 {mode==='edit'&&w&&<>{select('Action status',c.states.filter(s=>!b.execution?.enabled||!['Skipped','Cancelled'].includes(s)).filter(s=>w.state==='Pending prerequisites'?[w.state,'Skipped','Cancelled'].includes(s):s!==c.states[0]&&(s!=='Completed'||w.criteria==='Manual'&&w.type==='Action')),state,status)}
 {state!=='Completed'&&<><label>Priority<select name="priority" defaultValue={w.priority}>{c.priorities.map(x=><option key={x}>{x}</option>)}</select></label>
 {w.activated&&<label>Responsible<select name="party" defaultValue={w.party}>{c.parties.map(x=><option key={x}>{x}</option>)}</select></label>}
 {w.activated&&<label className="toggle"><input type="checkbox" checked={adjust} onChange={()=>toggle(!adjust)}/>Change deadline</label>}
 {adjust&&<><p>Only this deadline changes. Dependent actions still wait for actual completion.</p><label>New deadline · {shortZone()} · blank removes<input type="datetime-local" name="deadline"/></label></>}</>}</>}
 <label>Reason or evidence<AuditReason maxLength={500}/></label>
 {['apply','record'].includes(mode)&&<label className="toggle"><input name="confirmed" type="checkbox" required/>I confirm this {mode==='apply'?'revision plan':'manual event'}</label>}
 </div><div className="projectLine"><Button type="button" onClick={closeForm} disabled={task.busy}>Cancel</Button><Button type="submit" variant="primary" pending={task.busy} disabled={mode==='apply'&&!review}>Save changes</Button></div></form>}
 {task.error&&<p role="alert">{task.error}</p>}
 {group('Overdue',overdue,false)}
 {group('Ready work',readyNow)}
 {group('Upcoming deadlines',upcoming)}
 {group('Blocked or waiting',[...held,...blocked],true)}
 {!!done.length&&<details className="projectDetails"><summary>Closed outcomes ({done.length})</summary>{group('History',done)}</details>}
 <details className="projectDetails"><summary>Workflow activity ({b.history.length})</summary>{b.history.map(h=><p key={h.id}>{clock(h.at)} · {h.actor} · {h.action} {h.after?.title} {h.event} {h.origin} {h.before&&h.before.state+" "+h.before.priority+' '+clock(h.before.deadline)+' → '}{h.after&&h.after.state+" "+h.after.priority+' '+clock(h.after.deadline)} {h.reason}</p>)}</details>
 </section>
}

const closed=(w:Work)=>['Completed','Skipped','Cancelled'].includes(w.state)
export function WorkLinks({items,label}:{items:Work[],label:string}){
 return items?.length?<><h3>{label}</h3>{items.map(w=><Link className="opRow" key={w.id} to={'/projects/'+w.project}><span>{w.title}<small>{w.projectName} · {w.priority} · {w.state} · {w.party}</small></span><span>{w.timing}<small>{w.deadline&&clock(w.deadline)}</small></span></Link>)}</>:null
}
