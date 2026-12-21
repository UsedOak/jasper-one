import {useEffect,useState} from 'react'
import {useQuery,useQueryClient} from '@tanstack/react-query'
import {Link} from 'react-router-dom'
import {Button} from './Button'
import {RepeatRows} from './RepeatRows'
import {useTask} from './equipmentApi'
import './workflows.css'

type Row={key:string,title:string,type:string,condition:string,unit:string,amount:number,priority:string,party:string,criteria:string,anchor:string,deps:string[],base:string,fixed:string,notify:boolean}
type Spec={kickoff?:{percent:number,platform:string},name:string,description:string,trigger:string,module:string,category:string,classification:string,completedName:string,condition:string,enabled:boolean,holidays:string[],rows:Row[]}
type Definition={id:string,series:string,version:number,spec:Spec,actor:string,at:string}
type Catalog={serviceTriggers:string[],recipes:Definition[],manual:string[],events:string[],triggers:string[],criteria:string[],conditions:string[],units:string[],priorities:string[],parties:string[],states:string[],timezone:string}
export type Work={id:string,title:string,project:string,projectName:string,priority:string,party:string,state:string,timing:string,deadline:string,original:string,completed:string,activated:string,occurred:string,event:string,origin:string,series:string,revision:number,version:number,criteria:string,type:string,signal:string}
type History={id:string,subject:string,actor:string,action:string,reason:string,event:string,origin:string,at:string,before?:Work,after?:Work}
type Execution={status:string,version:number,enabled:boolean,paused:boolean,held:boolean,issues:string[],change:boolean,approval:boolean}
type Board={execution?:Execution|null,editable:boolean,tasks:Work[],history:History[],failures:{id:string,name:string,failures:number,retry:string}[]}
type Review={changes:{title:string,change:string,before:string,after:string,state:string,priority:string}[],token:string}
const zone='America/New_York'
export const clock=(s?:string)=>s?new Date(s).toLocaleString('en-US',{timeZone:zone,dateStyle:'medium',timeStyle:'short'}):'No deadline'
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
function select(title:string,values:string[],value:string,change:(v:string)=>void){
 return <label>{title}<select value={value} onChange={e=>change(e.target.value)}>{values.map(k=><option key={k}>{k}</option>)}</select></label>
}
function Timing({r,update,c}:{r:Row,update:(v:Partial<Row>)=>void,c:Catalog}){
 return <>
 {select('Due',c.units,r.unit,unit=>update({unit,anchor:unit==='Immediately'?'Activation':r.anchor}))}
 {!['Immediately','None','Fixed'].includes(r.unit)&&<label>Interval<input type="number" min="0" max="3660" required value={r.amount} onChange={e=>update({amount:Number(e.target.value)})}/></label>}
 {r.unit==='Fixed'?<label>Deadline · Eastern<input type="datetime-local" value={r.fixed} required onChange={e=>update({fixed:e.target.value})}/></label>:r.unit!=='None'&&select('Count from',['Activation','Event',...(r.deps.length?['Prerequisite']:[])],r.anchor,anchor=>update({anchor}))}
 {select('Priority',c.priorities,r.priority,priority=>update({priority}))}
 {select('Responsible',c.parties,r.party,party=>update({party}))}
 </>
}
function Preview({s}:{s:Spec}){
 return <div className="flowPreview"><h3>When · {s.trigger} {s.completedName}</h3>
 {s.kickoff&&<p>{s.kickoff.platform} · {s.kickoff.percent}% deposit · Synthetic only</p>}
 <p>{s.category} · {s.classification||'All services'} · {s.condition} · {s.enabled?'Enabled on save':'Disabled'}</p>
 {s.rows.map((r,i)=><p key={r.key}><b>{i+1}. {r.type} · {r.title}</b> · {r.condition} · {r.unit==='Fixed'?r.fixed:r.unit==='None'?'No deadline':(r.unit==='Immediately'?'Immediately':r.amount+' '+r.unit)+' from '+r.anchor} · {r.priority} · {r.party} · {r.criteria}
 {r.deps.length?' · After '+r.deps.map(k=>s.rows.find(a=>a.key===k)?.title).join(', '):' · Independent'}</p>)}</div>
}
function Builder({c,csrf,initial,close,template}:{template:boolean,c:Catalog,csrf:string,initial?:Definition,close:()=>void}){
 const [s,set]=useState<Spec>(()=>initial?.spec||(template?{...example(),name:'Project kickoff',trigger:'Synthetic project kickoff',description:'Create a test project after acceptance, payment and signing.',kickoff:{platform:'Static',percent:50},rows:[row('Review project scope'),{...row('Prepare project plan','Hours'),amount:72,anchor:'Event'}]}:example())),[reason,why]=useState(''),[confirmed,confirm]=useState(false)
 const [facts,fact]=useState({domain:false,hosting:false,platform:'Static'})
 const [sim,result]=useState<{state:string,deadline:string,config:Row}[]>()
 const task=useTask(),cache=useQueryClient()
 function patch(d:Partial<Spec>){set({...s,...d});result(undefined);confirm(false)}
 function update(r:Row,d:Partial<Row>){patch({rows:s.rows.map(x=>x.key===r.key?{...x,...d}:x)})}
 function move(i:number,step:number){
 const rows=[...s.rows];rows.splice(i+step,0,...rows.splice(i,1));patch({rows})
 }
 const service=s.module==="Service", k=s.kickoff, internal=service||!!k
 const data={spec:s,series:initial?.series,version:initial?.version||0,reason,confirmed,facts}
 return <form className="panel projectForm builder" onSubmit={e=>{e.preventDefault();task.run(async()=>{
 await call(csrf,{...data,action:'save'});await cache.invalidateQueries({queryKey:['recipes']});close()})}}>
 <h2>{initial?'Revise workflow':'New workflow · editable example'}</h2>
 <p>{s.module} · Eastern time. Each outcome is independent unless it has prerequisites. This creates internal work only.</p>
 <div className="projectFields">
 {!initial&&select('Module',['Projects','Service'],s.module,module=>patch(module==='Service'?{...example(),module,category:'Any',trigger:'Ticket created',name:'Ticket review',description:'Review the issue and agree on a next step.',rows:[row('Review ticket')]}:example()))}
 <label>Workflow name<input required value={s.name} onChange={e=>patch({name:e.target.value})}/></label>
 {!service&&select('Applies to',k?['Website','Infrastructure']:['Website','Infrastructure','Any'],s.category,category=>patch({category,kickoff:k?{...k,platform:category==='Website'?'Static':category}:undefined}))}
 {!internal&&<label>Service classification<input placeholder="Any classification" value={s.classification} onChange={e=>patch({classification:e.target.value})}/></label>}
 <label>Description<input value={s.description} onChange={e=>patch({description:e.target.value})}/></label>
 {select('When',service?c.serviceTriggers:c.triggers,s.trigger,trigger=>patch(trigger==='Synthetic project kickoff'?{
 trigger,category:s.category==='Infrastructure'?'Infrastructure':'Website',classification:'',condition:'Always',
 kickoff:{percent:50,platform:s.category==='Infrastructure'?'Infrastructure':'Static'},completedName:'',
 rows:s.rows.map(r=>({...r,condition:'Always',type:'Action',party:'Operator',criteria:'Manual'}))
 }:{trigger,completedName:'',kickoff:undefined}))}
 {k&&<label>Required deposit (%)<input type="number" min="1" max="100" required value={k.percent||''} onChange={e=>patch({kickoff:{...k,percent:Number(e.target.value)}})}/></label>}
 {k&&s.category==='Website'&&select('Website platform',['Static','WordPress'],k.platform,platform=>patch({kickoff:{...k,platform}}))}
 {s.trigger==='Action completed'&&<label>Completed action name<input placeholder="Any action" value={s.completedName} onChange={e=>patch({completedName:e.target.value})}/></label>}
 {!internal&&select('Only if',c.conditions,s.condition,condition=>patch({condition}))}
 <label>Business holidays · YYYY-MM-DD<input placeholder="Comma separated" defaultValue={s.holidays.join(', ')} onChange={e=>patch({holidays:e.target.value.split(',').map(x=>x.trim()).filter(Boolean)})}/></label>
 </div>
 {k?<small>Enroll each test opportunity after discovery. The deposit invoice must match the percentage of the quote rounded to cents. Event deadlines start when the final requirement is met. Enrolled opportunities keep this revision.</small>:service?<small>Internal operator actions only. Completing a task cannot authorize work. Changes apply to future events.</small>:<small>Verified deposit and agreement events require future authoritative integrations. For manual records choose Deposit attested. A manual record cannot verify payment.</small>}
 <RepeatRows rows={s.rows} title="Then" noun="outcome" disabled={s.rows.length>=24} add={()=>patch({rows:[...s.rows,row()]})}
 remove={key=>patch({rows:s.rows.filter(x=>x.key!==key)})}
 render={r=>{
 const i=s.rows.indexOf(r),change=(d:Partial<Row>)=>update(r,d)
 return <div className="outcome"><div className="projectLine"><b>Outcome {i+1}</b>
 <Button type="button" disabled={!i} onClick={()=>move(i,-1)}>Move up</Button><Button type="button" disabled={i===s.rows.length-1} onClick={()=>move(i,1)}>Move down</Button></div>
 <div className="projectFields">
 {!internal&&select('Result',['Action','Event'],r.type,type=>change({type,title:type==='Event'?c.events[0]:'',criteria:'Manual'}))}
 {r.type==='Action'?<label>Action name<input required value={r.title} onChange={e=>change({title:e.target.value})}/></label>:select('Internal event',c.events,r.title,title=>change({title}))}
 {!internal&&select('Branch condition',c.conditions,r.condition,condition=>change({condition}))}
 <Timing r={r} c={internal?{...c,parties:['Operator']}:c} update={change}/>
 {!internal&&r.type==='Action'&&select('Completion criteria',c.criteria,r.criteria,criteria=>change({criteria}))}
 <label className="toggle"><input type="checkbox" checked={r.notify} onChange={()=>change({notify:!r.notify})}/>Notify when available · preference only</label>
 </div>
 {i>0&&<div><b>Requires completion of</b>{s.rows.slice(0,i).map(x=><label className="toggle" key={x.key}><input type="checkbox" checked={r.deps.includes(x.key)} onChange={e=>{const deps=e.target.checked?[...r.deps,x.key]:r.deps.filter(k=>k!==x.key);change({deps,base:deps[0]||'',anchor:deps.length?r.anchor:'Activation'})}}/>{x.title}</label>)}</div>}
 {r.deps.some(k=>!s.rows.slice(0,i).some(x=>x.key===k))&&<Button type="button" onClick={()=>change({deps:[],anchor:'Activation',base:''})}>Clear invalid prerequisites</Button>}
 {r.anchor==='Prerequisite'&&<label>Anchor action<select value={r.base} onChange={e=>change({base:e.target.value})}>{r.deps.map(k=><option key={k} value={k}>{s.rows.find(x=>x.key===k)?.title}</option>)}</select></label>}
 </div>}}/>
 <label className="toggle"><input type="checkbox" checked={s.enabled} onChange={()=>patch({enabled:!s.enabled})}/>Enable for future events</label>
 <Preview s={s}/>
 <h3>Simulate · synthetic input only</h3>
 {!internal&&<div className="projectFields">{(['domain','hosting'] as const).map(k=><label key={k} className="toggle"><input type="checkbox" checked={facts[k]} onChange={()=>{fact({...facts,[k]:!facts[k]});result(undefined)}}/>Existing {k}</label>)}
 {select('Platform',['Static','WordPress','Other'],facts.platform,platform=>{fact({...facts,platform});result(undefined)})}</div>}
 <Button type="button" disabled={task.busy} onClick={()=>task.run(async()=>result((await call<{simulation:typeof sim}>(csrf,{...data,action:'simulate'})).simulation))}>Run simulation</Button>
 {sim&&<div role="status">Simulation · No actions saved{!sim.length&&' · Trigger condition unmet'}{sim.map(r=><p key={r.config.key}>{r.config.title} · {r.state} · {r.deadline?clock(r.deadline):r.state==='Pending prerequisites'?'Calculated on activation':'No deadline'}</p>)}</div>}
 <label>Reason for configuration<input required value={reason} onChange={e=>why(e.target.value)}/></label>
 <label className="toggle"><input type="checkbox" checked={confirmed} onChange={()=>confirm(!confirmed)}/>I reviewed the workflow and its effects</label>
 {task.error&&<p role="alert">{task.error}</p>}
 <div className="projectLine"><Button type="button" onClick={close}>Cancel</Button><Button type="submit" variant="primary" disabled={!confirmed||task.busy}>Save revision</Button></div>
 </form>
}
export function Business({csrf}:{csrf:string}){
 const [template,setTemplate]=useState(false)
 const {data:c,isError}=useCatalog(csrf),[edit,open]=useState<Definition|null>()
 if(!c)return <p>{isError?'Configuration unavailable':'Loading workflows…'}</p>
 const current=c.recipes.filter((r,i)=>c.recipes.findIndex(x=>x.series===r.series)===i)
 return <section className="projectArea flow"><p className="eyebrow">Business configuration</p><h1>Workflows</h1>
 {edit!==undefined?<Builder template={template} c={c} csrf={csrf} initial={edit||undefined} close={()=>open(undefined)}/>:<>
 <p>Configure actions and internal events. Revisions apply to new events unless you review and apply changes to a project.</p>
 <div className="projectLine"><Button variant="primary" onClick={()=>{setTemplate(false);open(null)}}>New workflow</Button>
 <Button onClick={()=>{setTemplate(true);open(null)}}>New kickoff template</Button></div>
 <Kickoffs csrf={csrf}/>
 {!current.length&&<p>No workflows yet. Start with the editable website kickoff example.</p>}
 {current.map(r=><section className="panel projectCard" key={r.id}><h2>{r.spec.name} · v{r.version}</h2><p>{r.spec.description}</p><Preview s={r.spec}/><Button onClick={()=>open(r)}>Edit workflow</Button>
 <details><summary>Revision history</summary>{c.recipes.filter(x=>x.series===r.series).map(v=><div key={v.id}>{clock(v.at)} · {v.actor} · v{v.version}<Preview s={v.spec}/></div>)}</details></section>)}</>}</section>
}
const closed=(w:Work)=>['Completed','Skipped','Cancelled'].includes(w.state)
export function WorkLinks({items,label}:{items:Work[],label:string}){
 return items?.length?<><h3>{label}</h3>{items.map(w=><Link className="opRow" key={w.id} to={'/projects/'+w.project}><span>{w.title}<small>{w.projectName} · {w.priority} · {w.state} · {w.party}</small></span><span>{w.timing}<small>{w.deadline&&clock(w.deadline)}</small></span></Link>)}</>:null
}
function ExecutionControls({csrf,project,info}:{csrf:string,project:string,info:Execution}){
 const cache=useQueryClient(), task=useTask()
 const [selection,choose]=useState<{operation:string,label:string,open:boolean,version:number}>()
 const commands:[string,string,boolean][]=info.enabled?[
  ['change',info.change?'Resolve change request':'Open change request',!info.change],
  ['approval',info.approval?'Record approval':'Await approval',!info.approval]
 ]:info.status==='Planning'?[['start','Enable automated execution',true]]:[]
 return <section className="execution" aria-label="Synthetic project execution">
  <h3>Synthetic execution · {info.status}</h3>
  {info.enabled&&info.status==='Completed'&&!info.held&&<p>Project acceptance and final payment verified.</p>}
  {!info.enabled&&<p>Enable automatic stages and closeout on this test project. Finish every task, milestone and checklist item before final review.</p>}
  {info.enabled&&info.status!=='Completed'&&<p>Change requests and approval holds pause this project. Closeout requires payment in full and a Project Acceptance signed after review begins.</p>}
  {info.issues.map(issue=><p key={issue}>{issue}</p>)}
  {info.held?<Link to="/business">Review workflow evidence</Link>:info.status!=='Completed'&&(
   selection?<form className="projectForm" onSubmit={e=>{
    e.preventDefault()
    const reason=new FormData(e.currentTarget).get('reason')
    task.run(async()=>{
     const result=await call<Board>(csrf,{action:'execution',project,operation:selection.operation,
      version:selection.version,open:selection.open,confirmed:true,reason})
     cache.setQueryData(['work',project],result)
     for(const key of ['project','projects','overview','kickoffs'])void cache.invalidateQueries({queryKey:[key]})
     choose(undefined)
    })
   }}>
    <strong>{selection.label}</strong>
    <p>{selection.operation==='start'?'Jasper One will manage the project status. This switch is permanent for this test.':selection.open?'Task updates pause until all holds are resolved. Original deadlines stay in place.':'Resolving an internal hold cannot replace a signed Project Acceptance.'}</p>
    <label>Reason for this change<input required name="reason" maxLength={240}/></label>
    {selection.version!==info.version&&<p role="alert">The project changed. Cancel and review the latest stage.</p>}
    {task.error&&<p role="alert">{task.error}</p>}
    <div className="projectLine"><Button type="button" disabled={task.busy} onClick={()=>choose(undefined)}>Cancel</Button>
     <Button variant="primary" type="submit" disabled={task.busy||selection.version!==info.version}>{task.busy?'Saving…':'Confirm change'}</Button></div>
   </form>:<div className="projectLine">{commands.map(([operation,label,open])=>
    <Button key={operation} onClick={()=>choose({operation,label,open,version:info.version})}>{label}</Button>)}</div>
  )}
 </section>
}

export function WorkPanel({csrf,project,version}:{csrf:string,project:string,version?:number}){
 const {data:c,isError}=useCatalog(csrf),cache=useQueryClient(),task=useTask()
 const queryKey=['work',project]
 const {data:b,isError:failed}=useQuery({queryKey,queryFn:()=>call<Board>(csrf,{project,action:'list'}),retry:false,refetchInterval:q=>q.state.data?.execution?30000:false})
 const [mode,set]=useState(''),[w,pick]=useState<Work>(),[draft,change]=useState(()=>row('','None'))
 const [review,show]=useState<Review>(),[key,id]=useState(()=>crypto.randomUUID()),[state,status]=useState(''),[adjust,toggle]=useState(false)
 useEffect(()=>{
  if(version&&b?.execution&&b.execution.version>version)void cache.invalidateQueries({queryKey:['project',project]})
 },[cache,project,version,b?.execution?.version])
 if(!c||!b)return <p>{failed||isError?'Actions unavailable. Reload to retry.':'Loading actions…'}</p>
 function open(m:string,item?:Work){
 set(m);pick(item);change(row('','None'));toggle(false);status(item?.state||'');show(undefined);id(crypto.randomUUID())
 if(m==='apply')task.run(async()=>show(await call<Review>(csrf,{action:'review',project,signal:item?.signal,series:item?.series})))
 }
 const editable=b.editable&&!b.execution?.held&&!b.execution?.paused
 const active=b.tasks.filter(x=>!closed(x)),done=b.tasks.filter(closed)
 const ready=active.filter(x=>['Ready','In progress'].includes(x.state)&&x.party==='Operator'&&x.type==='Action')
 const late=ready.filter(x=>x.timing==='Overdue').length
 function group(title:string,items:Work[]){
 return items.length?<><h3>{title}</h3>{items.map(x=><div className="workLine" key={x.id}>
 <div><strong>{x.title}</strong> · {x.state} · {x.party}<p>{x.priority} · <b className={x.timing==='Overdue'?'late':''}>{x.timing}</b> {x.deadline&&clock(x.deadline)} {x.completed&&'Completed '+clock(x.completed)}</p>
 <small>{x.event} · {x.origin} {x.revision&&' · v'+x.revision} · {x.type==='Event'?'Internal event':x.criteria} · Original due {clock(x.original)}</small></div>
 {editable&&!closed(x)&&<Button onClick={()=>open('edit',x)}>Manage</Button>}
 </div>)}</>:null
 }
 return <section className="panel projectCard flow"><h2>Project actions</h2>
 {b.execution&&!mode&&<ExecutionControls project={project} csrf={csrf} info={b.execution}/>}
 <p>{b.execution?.paused||b.execution?.held?'Project paused':late?late+' overdue for you':ready.length?'Ready to proceed':'No immediate operator work'} · {done.filter(x=>x.state==='Completed'&&x.type==='Action').length} of {b.tasks.filter(x=>x.type==='Action').length} actions completed · Eastern time</p>
 {editable&&!mode&&<div className="projectLine"><Button variant="primary" onClick={()=>open('add')}>Add action</Button>{!b.execution?.enabled&&<Button onClick={()=>open('record')}>Record event</Button>}<Link to="/business">Configure workflows</Link>
 {b.tasks.filter((x,i,a)=>x.series&&a.findIndex(t=>t.series===x.series&&t.signal===x.signal)===i&&!a.some(t=>t.series===x.series&&t.signal===x.signal&&t.revision===c.recipes.find(r=>r.series===x.series)?.version)).map(x=>{
 const latest=c.recipes.find(r=>r.series===x.series)
 return latest?.spec.enabled&&latest.version>x.revision?<Button key={x.id} onClick={()=>open('apply',x)}>Review {latest.spec.name} v{latest.version} · {clock(x.occurred)}</Button>:null
 })}</div>}
 {b.failures.map(f=><p key={f.id} role="alert">{f.name} · {f.failures} failed attempts · {f.retry?'Retry '+clock(f.retry):'Needs review'} {b.editable&&<Button onClick={()=>open('retry',{id:f.id} as Work)}>Retry event</Button>}</p>)}
 {mode&&<form key={key} ref={el=>{if(el&&el.dataset.open!==key){el.dataset.open=key;el.scrollIntoView({block:"nearest"})}}} className="projectForm" onSubmit={e=>{
 e.preventDefault()
 const f=new FormData(e.currentTarget)
 task.run(async()=>{
 const result=await call<Board>(csrf,{project,key,action:mode,id:w?.id,version:w?.version,signal:w?.signal,series:w?.series,token:review?.token,confirmed:f.has('confirmed'),reason:f.get('reason'),
 ...(mode==='record'?{event:f.get('event'),domain:f.has('domain'),hosting:f.has('hosting'),occurred:f.get('occurred')}:mode==='add'?{spec:{...example(),rows:[draft]}}:mode==='edit'?{state,priority:f.get('priority'),...(f.has('party')?{party:f.get('party')}:{}),...(adjust?{deadline:f.get('deadline')}:{})}:{})})
 cache.setQueryData(queryKey,result)
 for(const key of ['overview','project','projects','kickoffs'])void cache.invalidateQueries({queryKey:[key]})
 open('')
 })
 }}>
 <h3>{{add:'New project action',record:'Manual attestation',edit:w?.title,apply:'Review changes',retry:'Retry failed event'}[mode]}</h3>
 {mode==='apply'&&review?.changes.map((d,i)=><p key={i}>{d.change} · {d.title} · {d.state} {d.priority} · {clock(d.before)} → {clock(d.after)}</p>)}
 {mode==='record'&&<p>Manual evidence cannot verify payment or signature. Confirm the following facts as of the event.</p>}
 {mode==='edit'&&<p>Only this action changes. Completion releases eligible prerequisites. {b.execution?.enabled?'All execution tasks are required.':'Skipping or cancelling leaves dependent work blocked.'}</p>}
 <div className="projectFields">
 {mode==='add'&&<><label>Action name<input required value={draft.title} onChange={e=>change({...draft,title:e.target.value})}/></label><Timing c={c} r={draft} update={v=>change({...draft,...v})}/></>}
 {mode==='record'&&<><label>Event<select name="event">{c.manual.map(x=><option key={x}>{x}</option>)}</select></label><label>Occurred · blank means now<input name="occurred" type="datetime-local"/></label>
 <label className="toggle"><input type="checkbox" name="domain"/>Domain already available</label><label className="toggle"><input type="checkbox" name="hosting"/>Hosting already available</label></>}
 {mode==='edit'&&w&&<>{select('Action status',c.states.filter(s=>!b.execution?.enabled||!['Skipped','Cancelled'].includes(s)).filter(s=>w.state==='Pending prerequisites'?[w.state,'Skipped','Cancelled'].includes(s):s!==c.states[0]&&(s!=='Completed'||w.criteria==='Manual'&&w.type==='Action')),state,status)}
 {state!=='Completed'&&<><label>Priority<select name="priority" defaultValue={w.priority}>{c.priorities.map(x=><option key={x}>{x}</option>)}</select></label>
 {w.activated&&<label>Responsible<select name="party" defaultValue={w.party}>{c.parties.map(x=><option key={x}>{x}</option>)}</select></label>}
 {w.activated&&<label className="toggle"><input type="checkbox" checked={adjust} onChange={()=>toggle(!adjust)}/>Change deadline</label>}
 {adjust&&<><p>Only this deadline changes. Dependent actions still wait for actual completion.</p><label>New deadline · Eastern · blank removes<input type="datetime-local" name="deadline"/></label></>}</>}</>}
 <label>Reason or evidence<input name="reason" required maxLength={500}/></label>
 {['apply','record'].includes(mode)&&<label className="toggle"><input name="confirmed" type="checkbox" required/>I confirm this {mode==='apply'?'revision plan':'manual event'}</label>}
 </div><div className="projectLine"><Button type="button" onClick={()=>open('')}>Cancel</Button><Button type="submit" variant="primary" disabled={task.busy||mode==='apply'&&!review}>Save changes</Button></div></form>}
 {task.error&&<p role="alert">{task.error}</p>}
 {group('Next actions',ready)}{group('Waiting, blocked & scheduled events',active.filter(x=>!ready.includes(x)))}
 {!!done.length&&<details><summary>Closed outcomes ({done.length})</summary>{group('History',done)}</details>}
 <details><summary>Workflow activity ({b.history.length})</summary>{b.history.map(h=><p key={h.id}>{clock(h.at)} · {h.actor} · {h.action} {h.after?.title} {h.event} {h.origin} {h.before&&h.before.state+" "+h.before.priority+' '+clock(h.before.deadline)+' → '}{h.after&&h.after.state+" "+h.after.priority+' '+clock(h.after.deadline)} {h.reason}</p>)}</details>
 </section>
}

type Kickoff = {
 execution?:Execution,overdue?:number,waiting?:number,upcoming?:{title:string,due:string}[],
 id:string, customer:string, customerId:string, job:string, state:string, template:string,
 version?:number, required:number, project?:string, issue?:string, token?:string, count?:number
}
function Kickoffs({csrf}:{csrf:string}){
 const [page,go]=useState(0)
 const {data,isError,refetch}=useQuery({
  queryKey:['kickoffs',page],
  queryFn:()=>call<{rows:Kickoff[],more:boolean}>(csrf,{action:'kickoffs',page}),
  refetchInterval:30000,retry:false
 })
 const task=useTask()
 return <section className="panel projectCard" aria-label="Synthetic kickoffs">
  <h2>Test project kickoffs &amp; execution</h2>
  {isError?<p role="alert">Workflow checks unavailable. <Button onClick={()=>refetch()}>Retry</Button></p>
   :!data?<p>Loading kickoffs…</p>
   :!data.rows.length?<p>No visible enrollments on this page. Enable a template and select it on a test opportunity.</p>
   :data.rows.map(r=><article className="kickoffRow" key={r.id}>
    <div><Link to={'/customers/'+r.customerId+'?tab=opportunities'}>{r.customer} · {r.job}</Link>
     <p>{r.template} {r.version&&'· v'+r.version} · ${(r.required/100).toFixed(2)} deposit</p>
     {r.project&&<Link to={'/projects/'+r.project}>Open project</Link>}
    </div>
    <div><strong>{r.execution?.enabled&&!r.execution.held?r.execution.status:r.state}</strong>
     {r.execution?.issues.map(issue=><p key={issue}>{issue}</p>)}
     {!!r.overdue&&<p className="late">{r.overdue} overdue</p>}
     {!!r.waiting&&<p>{r.waiting} waiting or blocked</p>}
     {r.upcoming?.map((t,i)=><p key={i}>{t.title} · {clock(t.due)} ET</p>)}{r.issue&&<p>{r.issue}</p>}
     {r.token&&<form key={r.token} className="projectForm" onSubmit={e=>{
      e.preventDefault()
      const reason=new FormData(e.currentTarget).get('reason')
      task.run(async()=>{await call(csrf,{action:'resume',id:r.id,token:r.token,reason});await refetch()})
     }}>
      <p>Original evidence restored. {r.count} held tasks can resume with their original deadlines.</p>
      <label>Reason for resuming<input name="reason" required maxLength={240}/></label>
      <Button disabled={task.busy} type="submit">Confirm and resume</Button>
     </form>}
    </div>
   </article>)}
  {task.error&&<p role="alert">{task.error}</p>}
  <div className="projectLine">{page>0&&<Button onClick={()=>go(page-1)}>Previous</Button>}
   {data?.more&&<Button onClick={()=>go(page+1)}>Next</Button>}</div>
 </section>
}
