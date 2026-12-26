import {useAdministrator} from './business'
import { useEffect, useRef, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { ChevronDown, ChevronUp, Copy, GripVertical, MoreVertical, Pencil, Plus, Trash2, TriangleAlert, X } from 'lucide-react'
import { Button } from './Button'
import { useBusiness } from './business'
import './workflows.css'

type Escalation = {unit:string,amount:number,anchor:string}
type Row = {key:string,title:string,type:string,condition:string,unit:string,amount:number,priority:string,party:string,criteria:string,anchor:string,deps:string[],base:string,fixed:string,notify:boolean,escalation?:Escalation|null}
type Spec = {kickoff?:{percent:number,platform:string},name:string,description:string,trigger:string,module:string,category:string,classification:string,completedName:string,condition:string,enabled:boolean,holidays:string[],rows:Row[],calendar?:unknown}
type Definition = {id:string,series:string,version:number,spec:Spec,actor:string,at:string}
type Catalog = {serviceTriggers:string[],recipes:Definition[],manual:string[],events:string[],triggers:string[],criteria:string[],conditions:string[],units:string[],priorities:string[],parties:string[],states:string[],timezone:string,timezoneLabel?:string,escalationUnits?:string[],escalationAnchors?:string[],depositPercent?:number|null}
type Section = 'basics'|'trigger'|'actions'|'review'
type DueMode = 'Immediately'|'Period'|'Fixed'|'None'
type Issue = {section:Section,rowKey?:string,field?:string,message:string}
type RequestError = Error & {status?:number}

const clone = <T,>(value:T):T => JSON.parse(JSON.stringify(value)) as T
const sectionLabels:Record<Section,string> = {basics:'1 · Basics',trigger:'2 · Trigger',actions:'3 · Actions',review:'4 · Review'}
const sectionNames:Record<Section,string> = {basics:'Basics',trigger:'Trigger',actions:'Actions',review:'Review'}
let zone = 'America/New_York'
let zoneLabel = 'Eastern'
const clock = (value?:string) => value ? new Date(value).toLocaleString('en-US',{timeZone:zone,dateStyle:'medium',timeStyle:'short'}) : 'No deadline'
const escalationText = (value?:Escalation|null) => value ? `Escalates ${value.amount} ${value.unit.toLowerCase()} from ${value.anchor === 'Deadline' ? 'the deadline' : 'activation'}` : ''
const periodUnits = (units:string[]) => units.filter(unit => ['Hours','Calendar days','Business days','Weeks'].includes(unit))
const isPeriod = (unit:string) => ['Hours','Calendar days','Business days','Weeks'].includes(unit)
const priorityCue = (priority:string) => `priority-${priority.toLowerCase()}`

function row(title='',unit='Immediately',priority='Standard'):Row{
  return {key:crypto.randomUUID(),title,type:'Action',condition:'Always',unit,amount:1,priority,party:'Operator',criteria:'Manual',anchor:'Activation',deps:[],base:'',fixed:'',notify:false}
}
function example():Spec{
  return {kickoff:undefined,name:'Website kickoff',description:'Plan purchases and the initial design after verified acceptance, signing and deposit.',trigger:'Website release verified',module:'Projects',category:'Website',classification:'',completedName:'',condition:'Always',enabled:false,holidays:[],
    rows:[{...row('Purchase domain','Immediately','High'),condition:'Needs domain'},{...row('Purchase hosting','Immediately','High'),condition:'Needs hosting'},
      {...row('Produce first customer design preview','Hours'),amount:72,anchor:'Event'}]}
}
const defaultDeposit = (c:Catalog) => c.depositPercent != null && c.depositPercent >= 1 && c.depositPercent <= 100 ? c.depositPercent : 50
function templateExample(c:Catalog):Spec{
  return {...example(),name:'Project kickoff',trigger:'Synthetic project kickoff',description:'Create a test project after acceptance, payment and signing.',kickoff:{platform:'Static',percent:defaultDeposit(c)},rows:[row('Review project scope'),{...row('Prepare project plan','Hours'),amount:72,anchor:'Event'}]}
}
function blankExample(c:Catalog,template:boolean):Spec{
  const projectTrigger = c.triggers.find(trigger => trigger === 'Website release verified') || c.triggers[0] || 'project.created'
  if(template) return {...example(),kickoff:{percent:defaultDeposit(c),platform:'Static'},name:'',description:'',trigger:'Synthetic project kickoff',rows:[row('')]}
  return {...example(),kickoff:undefined,name:'',description:'',trigger:projectTrigger,module:'Projects',category:'Website',classification:'',condition:'Always',rows:[row('')]}
}

async function call<T>(csrf:string,body:object):Promise<T>{
  const response = await fetch('/api/workflows',{method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':csrf},body:JSON.stringify(body)})
  const data = await response.json()
  if(!response.ok){
    const error = new Error(data.detail || data[0] || 'Check access and reload.') as RequestError
    error.status = response.status
    throw error
  }
  return data
}

const conditionLabels:Record<string,string> = {
  Always:'Every matching trigger','Needs domain':'Only when a domain is needed','Has domain':'Only when a domain already exists',
  'Needs hosting':'Only when hosting is needed','Has hosting':'Only when hosting already exists',
  WordPress:'Only for WordPress',Static:'Only for Static websites',Other:'Only for Other platforms',
}
const conditionText = (condition:string) => conditionLabels[condition] || condition
const conditionHelp:Record<string,string> = {
  'Needs domain':'Created only when the trigger facts say a domain is needed.',
  'Has domain':'Created only when a domain already exists.',
  'Needs hosting':'Created only when the trigger facts say hosting is needed.',
  'Has hosting':'Created only when hosting already exists.',
  WordPress:'Created only for WordPress websites.',
  Static:'Created only for Static websites.',
  Other:'Created only for Other platforms.',
}
const criteriaHelp:Record<string,string> = {
  Manual:'A person completes this action with a reason. Manual completion never verifies payment or a signature.',
  'Deposit verified':'Inkvoice must verify a qualifying deposit. A manual entry cannot satisfy it.',
  'Agreement executed':'DocuSeal must complete the required agreement. Manual confirmation cannot satisfy it.',
}
const partyHelp:Record<string,string> = {
  Operator:'Jasper One operator does the work.',
  Customer:'The workflow waits for the customer to act.',
  'External provider':'The workflow waits for an external provider.',
}

const monthNames = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
function localText(value:string){
  if(!value) return 'a date and time not set'
  const [datePart,timePart] = value.split('T')
  const parts = datePart?.split('-').map(Number) || []
  if(parts.length !== 3 || parts.some(Number.isNaN)) return value
  const [year,month,day] = parts
  const [hourValue,minuteValue] = (timePart || '00:00').split(':').map(Number)
  const hour = hourValue % 12 || 12
  const suffix = hourValue < 12 ? 'AM' : 'PM'
  return `${monthNames[month-1] || month} ${day}, ${year} at ${hour}:${String(minuteValue || 0).padStart(2,'0')} ${suffix} ${zoneLabel}`
}
function dateText(value:string){
  const parts = value.split('-').map(Number)
  if(parts.length !== 3 || parts.some(Number.isNaN)) return value
  return `${monthNames[parts[1]-1] || parts[1]} ${parts[2]}, ${parts[0]}`
}

function rowName(rows:Row[],key:string){
  return rows.find(item => item.key === key)?.title.trim() || 'the selected prerequisite'
}
function scheduleText(r:Row,rows:Row[]){
  const title = r.title.trim() || `Untitled ${r.type === 'Event' ? 'event' : 'action'}`
  const verb = r.type === 'Event' ? 'occurs' : 'is due'
  const deps = r.deps.map(key => rows.find(item => item.key === key)?.title.trim()).filter(Boolean) as string[]
  const others = r.deps.filter(key => key !== r.base).map(key => rows.find(item => item.key === key)?.title.trim()).filter(Boolean) as string[]
  if(r.unit === 'None') return `${title} has no deadline${deps.length ? ` and still waits for ${deps.join(' and ')}` : ''}.`
  if(r.unit === 'Immediately'){
    const action = r.type === 'Event' ? 'occurs' : 'starts'
    if(r.anchor === 'Event') return `${title} ${action} when the workflow trigger occurs${deps.length ? `, after ${deps.join(' and ')} complete` : ''}.`
    if(r.anchor === 'Prerequisite' && r.base) return `${title} ${action} as soon as ${rowName(rows,r.base)} completes${deps.length > 1 ? ', after all prerequisites complete' : ''}.`
    return `${title} ${action} as soon as it becomes available${deps.length ? ` after ${deps.join(' and ')} complete` : ''}.`
  }
  if(r.unit === 'Fixed'){
    let text = `${title} ${verb} on ${localText(r.fixed)}`
    if(deps.length) text += ` even if ${deps.length === 1 ? `${deps[0]} is` : `${deps.join(' and ')} are`} still pending`
    return text + '.'
  }
  const duration = `${r.amount} ${r.unit.toLowerCase()}`
  if(r.anchor === 'Event'){
    let text = `${title} ${verb} ${duration} after the workflow trigger`
    if(deps.length) text += `, even if ${deps.length === 1 ? `${deps[0]} is` : `${deps.join(' and ')} are`} still pending`
    return text + '.'
  }
  if(r.anchor === 'Prerequisite'){
    let text = `${title} ${verb} ${duration} after ${rowName(rows,r.base)} completes`
    if(others.length) text += `, even if ${others.length === 1 ? `${others[0]} is` : `${others.join(' and ')} are`} still pending`
    return text + '.'
  }
  let text = `${title} ${verb} ${duration} after it becomes available`
  if(deps.length) text += `, once ${deps.length === 1 ? `${deps[0]} is` : `${deps.join(' and ')} are`} complete`
  return text + '.'
}
function deadlineWarning(r:Row,rows:Row[]){
  if(!r.deps.length) return ''
  if(r.unit === 'Fixed') return 'This date can arrive while this action is still blocked by its prerequisites.'
  if(r.anchor === 'Prerequisite'){
    const others = r.deps.filter(key => key !== r.base).map(key => rows.find(item => item.key === key)?.title.trim()).filter(Boolean)
    if(others.length) return `The deadline starts when ${rowName(rows,r.base)} completes, even if ${others.length === 1 ? `${others[0]} is` : `${others.join(' and ')} are`} still incomplete.`
  }
  if(r.unit !== 'None' && r.unit !== 'Immediately' && r.anchor === 'Event') return 'The deadline counts from the workflow trigger, even if a prerequisite is still incomplete when it arrives.'
  return ''
}
function dependencyText(r:Row,rows:Row[]){
  if(!r.deps.length) return 'Independent · can start with other actions'
  return 'Requires ' + r.deps.map(key => rows.find(item => item.key === key)?.title.trim() || 'an earlier action').join(', ')
}
function triggerSentence(s:Spec){
  const condition = s.condition !== 'Always' ? ` Only if ${conditionText(s.condition).replace(/^Only (when|for) /,'').toLowerCase()}.` : ''
  if(s.module === 'Service') return `Runs when a service ticket reaches “${s.trigger}”. Only internal operator actions are created.`
  if(s.trigger === 'Synthetic project kickoff'){
    const percent = s.kickoff ? `${s.kickoff.percent}%` : 'the configured'
    const platform = s.kickoff ? (s.kickoff.platform === 'Infrastructure' ? 'an Infrastructure project' : `a ${s.kickoff.platform} website project`) : 'the configured project type'
    return `Runs when a test opportunity is enrolled and its quote, deposit and acceptance evidence qualify. Requires a ${percent} deposit for ${platform}. Synthetic only.`
  }
  if(s.trigger === 'Action completed') return `Runs when a matching action${s.completedName ? ` named “${s.completedName}”` : ''} completes.${condition}`
  if(s.trigger === 'Deposit verified') return `Runs when Inkvoice verifies a qualifying deposit for the record.${condition}`
  if(s.trigger === 'Agreement executed') return `Runs when DocuSeal completes the required signing.${condition}`
  if(s.trigger === 'Website release verified') return `Runs when a website release passes the required checks.${condition}`
  return `Runs on ${s.trigger}.${condition}`
}
function dueMode(r:Row):DueMode{
  if(r.unit === 'Immediately') return 'Immediately'
  if(r.unit === 'None') return 'None'
  if(r.unit === 'Fixed') return 'Fixed'
  return 'Period'
}

function useModalFocus<T extends HTMLElement>(onClose:()=>void){
  const ref = useRef<T | null>(null)
  const close = useRef(onClose)
  close.current = onClose
  useEffect(() => {
    const node = ref.current
    const previous = document.activeElement instanceof HTMLElement ? document.activeElement : null
    const overflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    const items = () => node ? Array.from(node.querySelectorAll<HTMLElement>('button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),a[href],[tabindex]:not([tabindex="-1"])')).filter(element => element.getClientRects().length > 0) : []
    function onKey(event:KeyboardEvent){
      if(event.key === 'Escape'){
        event.preventDefault()
        event.stopPropagation()
        close.current()
        return
      }
      if(event.key !== 'Tab') return
      const list = items()
      if(!list.length){ event.preventDefault(); return }
      const first = list[0], last = list[list.length - 1]
      if(event.shiftKey && (document.activeElement === first || !node?.contains(document.activeElement))){ event.preventDefault(); last.focus() }
      else if(!event.shiftKey && (document.activeElement === last || !node?.contains(document.activeElement))){ event.preventDefault(); first.focus() }
    }
    node?.addEventListener('keydown',onKey)
    if(node){
      const target = node.querySelector<HTMLElement>('[data-autofocus]') || items()[0] || node
      target.focus({preventScroll:true})
    }
    return () => {
      node?.removeEventListener('keydown',onKey)
      document.body.style.overflow = overflow
      previous?.focus({preventScroll:true})
    }
  },[])
  return ref
}

function ConfirmDialog({title,lines,confirmLabel,onConfirm,onCancel}:{title:string,lines:string[],confirmLabel:string,onConfirm:()=>void,onCancel:()=>void}){
  const dialog = useModalFocus<HTMLDivElement>(onCancel)
  return <div className="editorBackdrop centered" onClick={event => { if(event.target === event.currentTarget) onCancel() }}>
    <div className="confirmDialog" role="dialog" aria-modal="true" aria-label={title} ref={dialog} tabIndex={-1}>
      <h2>{title}</h2>
      {lines.map((line,index) => <p key={index}>{line}</p>)}
      <div className="projectLine">
        <Button type="button" onClick={onCancel} data-autofocus>Cancel</Button>
        <Button type="button" variant="primary" onClick={onConfirm}>{confirmLabel}</Button>
      </div>
    </div>
  </div>
}

function validateRow(draft:Row,rows:Row[],index:number,c:Catalog,internal:boolean,websiteRelease:boolean){
  const issues:{field:string,message:string}[] = []
  const title = draft.title.trim()
  if(!title) issues.push({field:'title',message:draft.type === 'Event' ? 'Choose an internal event.' : 'Enter an action name.'})
  else if(title.length > 160) issues.push({field:'title',message:'Use 160 characters or fewer.'})
  if(draft.type === 'Event' && !c.events.includes(draft.title)) issues.push({field:'title',message:'Choose a supported internal event.'})
  if(draft.type === 'Event' && draft.unit === 'None') issues.push({field:'unit',message:'Events need a deadline.'})
  if(draft.unit === 'Fixed' && !draft.fixed) issues.push({field:'fixed',message:'Choose the local date and time.'})
  if(isPeriod(draft.unit) && (!Number.isInteger(draft.amount) || draft.amount < 0 || draft.amount > 3660)) issues.push({field:'amount',message:'Enter a whole amount from 0 to 3660.'})
  if((draft.unit === 'Fixed' || isPeriod(draft.unit)) && draft.anchor === 'Prerequisite' && !draft.deps.includes(draft.base)) issues.push({field:'start',message:'Select the prerequisite action that starts this deadline.'})
  const earlier = rows.slice(0,index).map(item => item.key)
  if(draft.deps.some(key => !earlier.includes(key))) issues.push({field:'deps',message:'Choose prerequisites from earlier actions only.'})
  if(!c.priorities.includes(draft.priority)) issues.push({field:'priority',message:'Choose a supported priority.'})
  if(!c.conditions.includes(draft.condition)) issues.push({field:'condition',message:'Choose a supported condition.'})
  if(!c.units.includes(draft.unit)) issues.push({field:'unit',message:'Choose a supported timing mode.'})
  if(draft.type === 'Event' && draft.criteria !== 'Manual') issues.push({field:'criteria',message:'Internal events use manual completion only.'})
  const units = c.escalationUnits || ['Hours','Business days']
  const anchors = c.escalationAnchors || ['Deadline','Activation']
  if(draft.escalation){
    if(!units.includes(draft.escalation.unit)) issues.push({field:'escalation-unit',message:'Choose Hours or Business days for escalation.'})
    if(!Number.isInteger(draft.escalation.amount) || draft.escalation.amount < 1 || draft.escalation.amount > 3660) issues.push({field:'escalation-amount',message:'Enter a whole escalation amount from 1 to 3660.'})
    if(!anchors.includes(draft.escalation.anchor)) issues.push({field:'escalation-anchor',message:'Choose whether escalation counts from the deadline or activation.'})
  }
  if(draft.type === 'Action' && !websiteRelease && !internal && !c.criteria.includes(draft.criteria)) issues.push({field:'criteria',message:'Choose supported completion criteria.'})
  if(internal && (draft.type !== 'Action' || draft.condition !== 'Always' || draft.party !== 'Operator' || draft.criteria !== 'Manual')) issues.push({field:'title',message:'Internal workflows support operator actions with manual completion only.'})
  if(websiteRelease && (draft.type !== 'Action' || draft.criteria !== 'Manual')) issues.push({field:'criteria',message:'Website release workflows create operator actions with manual completion only.'})
  return issues
}

function validateSpec(s:Spec,c:Catalog,internal:boolean,websiteRelease:boolean){
  const issues:Issue[] = []
  const service = s.module === 'Service'
  const title = s.name.trim()
  if(!title) issues.push({section:'basics',field:'name',message:'Enter a workflow name.'})
  else if(title.length > 160) issues.push({section:'basics',field:'name',message:'Use 160 characters or fewer for the workflow name.'})
  if(s.description.length > 800) issues.push({section:'basics',field:'description',message:'Use 800 characters or fewer for the description.'})
  if(s.classification.length > 100) issues.push({section:'basics',field:'classification',message:'Use 100 characters or fewer for the service classification.'})
  if(s.completedName.length > 160) issues.push({section:'trigger',field:'completed',message:'Use 160 characters or fewer for the completed action name.'})
  const triggers = service ? c.serviceTriggers : c.triggers.filter(t=>t!=="Synthetic project kickoff")
  if(!triggers.includes(s.trigger)) issues.push({section:'trigger',field:'when',message:'Choose a supported trigger.'})
  if(!c.conditions.includes(s.condition)) issues.push({section:'trigger',field:'condition',message:'Choose a supported workflow condition.'})
  if(s.kickoff){
    if(!Number.isInteger(s.kickoff.percent) || s.kickoff.percent < 1 || s.kickoff.percent > 100) issues.push({section:'trigger',field:'percent',message:'Enter a whole deposit percentage from 1 to 100.'})
    const platforms = s.category === 'Website' ? ['Static','WordPress'] : ['Infrastructure']
    if(!platforms.includes(s.kickoff.platform)) issues.push({section:'trigger',field:'platform',message:'Choose a supported website platform.'})
    if(s.condition !== 'Always' || s.classification) issues.push({section:'trigger',field:'condition',message:'Synthetic kickoff templates use every matching trigger and no service classification.'})
  }
  if(s.holidays.length > 120) issues.push({section:'trigger',field:'holidays',message:'Use 120 holidays or fewer.'})
  for(const value of s.holidays){
    if(!/^\d{4}-\d{2}-\d{2}$/.test(value) || Number.isNaN(Date.parse(value + 'T00:00:00Z')) || new Date(value + 'T00:00:00Z').toISOString().slice(0,10) !== value){
      issues.push({section:'trigger',field:'holidays',message:'Remove invalid business holiday dates.'})
      break
    }
  }
  if(new Set(s.holidays).size !== s.holidays.length) issues.push({section:'trigger',field:'holidays',message:'Remove duplicate business holiday dates.'})
  if(s.rows.length < 1) issues.push({section:'actions',field:'rows',message:'Add at least one action.'})
  if(s.rows.length > 24) issues.push({section:'actions',field:'rows',message:'Use 24 outcomes or fewer.'})
  s.rows.forEach((r,index) => {
    for(const item of validateRow(r,s.rows,index,c,internal,websiteRelease)){
      issues.push({section:'actions',rowKey:r.key,field:item.field,message:`${r.title.trim() || `Action ${index+1}`}: ${item.message}`})
    }
  })
  return issues
}

function describeChanges(oldSpec:Spec,newSpec:Spec){
  const changes:string[] = []
  const diff = (label:string,before:string,after:string) => { if((before || '') !== (after || '')) changes.push(`${label}: ${before || 'None'} → ${after || 'None'}`) }
  diff('Name',oldSpec.name,newSpec.name)
  diff('Description',oldSpec.description,newSpec.description)
  diff('Module',oldSpec.module,newSpec.module)
  diff('Applies to',oldSpec.category,newSpec.category)
  diff('Service classification',oldSpec.classification,newSpec.classification)
  diff('Trigger',oldSpec.trigger,newSpec.trigger)
  diff('Workflow condition',oldSpec.condition,newSpec.condition)
  diff('Completed action name',oldSpec.completedName,newSpec.completedName)
  diff('Enabled',oldSpec.enabled ? 'Yes' : 'No',newSpec.enabled ? 'Yes' : 'No')
  diff('Required deposit',oldSpec.kickoff ? `${oldSpec.kickoff.percent}%` : '',newSpec.kickoff ? `${newSpec.kickoff.percent}%` : '')
  diff('Platform',oldSpec.kickoff?.platform || '',newSpec.kickoff?.platform || '')
  if(oldSpec.holidays.join(',') !== newSpec.holidays.join(',')) changes.push(`Business holidays: ${oldSpec.holidays.join(', ') || 'None'} → ${newSpec.holidays.join(', ') || 'None'}`)
  const oldRows = new Map(oldSpec.rows.map(item => [item.key,item]))
  const newRows = new Map(newSpec.rows.map(item => [item.key,item]))
  for(const item of oldSpec.rows) if(!newRows.has(item.key)) changes.push(`Removed ${item.type.toLowerCase()}: “${item.title.trim() || 'Untitled'}”`)
  for(const item of newSpec.rows){
    const before = oldRows.get(item.key)
    const title = item.title.trim() || 'Untitled'
    if(!before){ changes.push(`Added ${item.type.toLowerCase()}: “${title}”`); continue }
    const parts:string[] = []
    if(before.title !== item.title) parts.push(`name “${before.title || 'Untitled'}” → “${item.title || 'Untitled'}”`)
    if(before.type !== item.type) parts.push(`result ${before.type} → ${item.type}`)
    if(before.condition !== item.condition) parts.push(`condition ${conditionText(before.condition)} → ${conditionText(item.condition)}`)
    if(before.priority !== item.priority) parts.push(`priority ${before.priority} → ${item.priority}`)
    if(before.party !== item.party) parts.push(`responsible ${before.party} → ${item.party}`)
    if(before.criteria !== item.criteria) parts.push(`completion ${before.criteria} → ${item.criteria}`)
    const beforeTiming = scheduleText(before,oldSpec.rows)
    const afterTiming = scheduleText(item,newSpec.rows)
    if(beforeTiming !== afterTiming) parts.push(`timing “${beforeTiming}” → “${afterTiming}”`)
    const beforeDeps = before.deps.map(key => oldSpec.rows.find(x => x.key === key)?.title || 'Removed prerequisite').join(', ')
    const afterDeps = item.deps.map(key => newSpec.rows.find(x => x.key === key)?.title || 'Removed prerequisite').join(', ')
    if(beforeDeps !== afterDeps) parts.push(`prerequisites ${beforeDeps || 'None'} → ${afterDeps || 'None'}`)
    if(before.notify !== item.notify) parts.push(`notify request ${before.notify ? 'Yes' : 'No'} → ${item.notify ? 'Yes' : 'No'}`)
    const beforeEsc = before.escalation ? escalationText(before.escalation) : 'None'
    const afterEsc = item.escalation ? escalationText(item.escalation) : 'None'
    if(beforeEsc !== afterEsc) parts.push(`escalation ${beforeEsc} → ${afterEsc}`)
    if(parts.length) changes.push(`Changed “${before.title || title}”: ${parts.join('; ')}`)
  }
  const oldOrder = oldSpec.rows.map(item => item.key).filter(key => newRows.has(key)).join(',')
  const newOrder = newSpec.rows.map(item => item.key).filter(key => oldRows.has(key)).join(',')
  if(oldOrder !== newOrder) changes.push('Outcome order changed. Display order only; dependencies still control execution order.')
  return changes
}

function ActionCard({r,index,count,rows,internal,onEdit,onMove,onDuplicate,onRemove,dragKey,setDragKey,onDropKey}:{
  r:Row,index:number,count:number,rows:Row[],internal:boolean,onEdit:(timing?:boolean)=>void,onMove:(key:string,target:number)=>void,
  onDuplicate:()=>void,onRemove:()=>void,dragKey:string,setDragKey:(key:string)=>void,onDropKey:(dragged:string,target:string)=>void
}){
  const title = r.title.trim() || 'Untitled outcome'
  const conditions = r.condition !== 'Always' ? conditionText(r.condition) : ''
  return <article className="actionCard"
    onDragOver={event => { if(dragKey){ event.preventDefault(); event.dataTransfer.dropEffect = 'move' } }}
    onDrop={event => {
      event.preventDefault()
      const dragged = dragKey || event.dataTransfer.getData('text/plain')
      if(dragged && dragged !== r.key) onDropKey(dragged,r.key)
      setDragKey('')
    }}>
    <div className="actionRail">
      <span className="dragHandle" draggable role="img" aria-label={`Drag to reorder ${title}`} title="Drag to reorder"
        onDragStart={event => { event.dataTransfer.setData('text/plain',r.key); event.dataTransfer.effectAllowed = 'move'; setDragKey(r.key) }}
        onDragEnd={() => setDragKey('')}><GripVertical aria-hidden size={18}/></span>
      <span className="actionNumber" aria-hidden="true">{String(index + 1).padStart(2,'0')}</span>
    </div>
    <div className="actionBody">
      <div className="actionTitle">
        <strong>{title}</strong>
        <span className={`typeTag ${r.type === 'Event' ? 'eventTag' : 'actionTag'}`}>{r.type === 'Event' ? 'Internal event' : 'Action'}</span>
        {r.type === 'Action' && <span className={`priorityBadge ${priorityCue(r.priority)}`}><span className="cue" aria-hidden="true"/>{r.priority}</span>}
      </div>
      <button type="button" className="actionSchedule" aria-label={`Change timing for ${title}: ${scheduleText(r,rows)}`} onClick={() => onEdit(true)}>{scheduleText(r,rows)}</button>
      <div className="actionMeta">
        {conditions && <span>{conditions}</span>}
        {!conditions && r.type === 'Action' && <span>Every matching trigger</span>}
        <span>{dependencyText(r,rows)}</span>
        {r.type === 'Action' && <span>Responsible: {internal ? 'Operator' : r.party}</span>}
        {r.type === 'Action' && !internal && <span>Completion: {r.criteria}</span>}
        {r.escalation && <span>{escalationText(r.escalation)}</span>}
        {r.notify && <span>Notify when ready</span>}
      </div>
    </div>
    <div className="actionControls">
      <button type="button" className="actionEdit" data-edit-key={r.key} aria-label={`Edit ${title}`} onClick={() => onEdit()}><Pencil aria-hidden size={16}/>Edit</button>
      <div className="actionMove">
        <button type="button" className="iconButton" aria-label={`Move ${title} up`} disabled={index === 0} onClick={() => onMove(r.key,index - 1)}><ChevronUp aria-hidden size={18}/></button>
        <button type="button" className="iconButton" aria-label={`Move ${title} down`} disabled={index === count - 1} onClick={() => onMove(r.key,index + 1)}><ChevronDown aria-hidden size={18}/></button>
      </div>
      <details className="actionMenu">
        <summary aria-label={`More actions for ${title}`}><MoreVertical aria-hidden size={18}/></summary>
        <div className="menuPanel">
          <button type="button" onClick={event => { event.currentTarget.closest('details')?.removeAttribute('open'); onDuplicate() }}><Copy aria-hidden size={16}/>Duplicate</button>
          <button type="button" className="destructive" onClick={event => { event.currentTarget.closest('details')?.removeAttribute('open'); onRemove() }}><Trash2 aria-hidden size={16}/>Remove</button>
        </div>
      </details>
    </div>
  </article>
}

function ActionEditor({timing,row:initialRow,index,rows,c,internal,websiteRelease,isNew,onApply,onCancel}:{
  timing?:boolean,row:Row,index:number,rows:Row[],c:Catalog,internal:boolean,websiteRelease:boolean,isNew:boolean,onApply:(row:Row)=>void,onCancel:()=>void
}){
  const [draft,setDraft] = useState<Row>(() => ({...initialRow,deps:[...initialRow.deps]}))
  const [errors,setErrors] = useState<{field:string,message:string}[]>([])
  const [showCondition,setShowCondition] = useState(!internal && initialRow.condition !== 'Always')
  const [showDeps,setShowDeps] = useState(initialRow.deps.length > 0)
  const [search,setSearch] = useState('')
  const dialog = useModalFocus<HTMLElement>(onCancel)
  useEffect(() => {
    if(!timing) return
    const target = dialog.current?.querySelector<HTMLInputElement>('[data-field="amount"], [data-field="fixed"]')
      ?? dialog.current?.querySelector<HTMLInputElement>('input[name="wf-due"]:checked')
    target?.focus({preventScroll:true})
    target?.scrollIntoView({block:'center'})
  },[timing,dialog])
  const eligible = rows.slice(0,index)
  const currentRows = rows.some(item => item.key === draft.key) ? rows.map(item => item.key === draft.key ? draft : item) : [...rows,draft]
  const bothTypes = !internal && !websiteRelease
  const actionOnly = !internal && !websiteRelease
  const mode = dueMode(draft)
  const warning = deadlineWarning(draft,currentRows)
  const units = periodUnits(c.units)
  const startValue = draft.anchor === 'Prerequisite' ? (draft.deps.includes(draft.base) ? 'prereq:' + draft.base : '') : draft.anchor
  const invalidDeps = draft.deps.filter(key => !eligible.some(item => item.key === key))
  const currentEscalation = draft.escalation

  function change(next:Partial<Row>){
    setDraft(current => ({...current,...next}))
    setErrors([])
  }
  function setType(type:string){
    if(type === 'Event'){
      const noDeadline = draft.unit === 'None'
      change({type,title:c.events[0] || '',criteria:'Manual',party:'Operator',notify:false,
        unit:noDeadline ? 'Immediately' : draft.unit,anchor:noDeadline ? 'Activation' : draft.anchor,
        base:noDeadline ? '' : draft.base,fixed:noDeadline ? '' : draft.fixed,amount:noDeadline ? 1 : draft.amount})
    } else change({type,title:'',criteria:'Manual'})
  }
  function setMode(next:DueMode){
    if(next === 'None' && draft.type === 'Event') return
    if(next === 'Immediately') change({unit:'Immediately',anchor:'Activation',base:'',fixed:''})
    else if(next === 'Period'){
      const unit = isPeriod(draft.unit) ? draft.unit : 'Hours'
      const keepBase = draft.anchor === 'Prerequisite' && draft.deps.includes(draft.base)
      change({unit,fixed:'',anchor:keepBase ? 'Prerequisite' : draft.anchor === 'Prerequisite' ? 'Activation' : draft.anchor,base:keepBase ? draft.base : ''})
    } else if(next === 'Fixed'){
      const keepBase = draft.anchor === 'Prerequisite' && draft.deps.includes(draft.base)
      change({unit:'Fixed',anchor:keepBase ? 'Prerequisite' : draft.anchor === 'Prerequisite' ? 'Activation' : draft.anchor,base:keepBase ? draft.base : ''})
    } else change({unit:'None',anchor:'Activation',base:'',fixed:''})
  }
  function setStart(value:string){
    if(value === 'Event' || value === 'Activation') change({anchor:value,base:''})
    else if(value.startsWith('prereq:')) change({anchor:'Prerequisite',base:value.slice(7)})
  }
  function toggleDep(key:string,on:boolean){
    const deps = on ? [...draft.deps,key] : draft.deps.filter(item => item !== key)
    let anchor = draft.anchor
    let base = draft.base
    if(!deps.length){
      base = ''
      if(anchor === 'Prerequisite') anchor = 'Activation'
    } else if(base && !deps.includes(base)) base = deps[0]
    else if(anchor === 'Prerequisite' && !deps.includes(base)) base = deps[0]
    change({deps,base,anchor})
  }
  function focusField(field:string){
    if(field === 'deps') setShowDeps(true)
    if(field === 'condition') setShowCondition(true)
    requestAnimationFrame(() => {
      const node = dialog.current?.querySelector<HTMLElement>(`[data-field="${field}"]`)
      if(node){ node.scrollIntoView({block:'nearest'}); node.focus({preventScroll:true}) }
    })
  }
  function apply(){
    const issues = validateRow(draft,rows,index,c,internal,websiteRelease)
    if(issues.length){
      setErrors(issues)
      focusField(issues[0].field)
      return
    }
    const clean:Row = {...draft,title:draft.title.trim(),deps:[...draft.deps],fixed:draft.unit === 'Fixed' ? draft.fixed : '',base:''}
    if(!clean.escalation) delete clean.escalation
    if(clean.anchor === 'Prerequisite'){
      clean.base = clean.deps.includes(draft.base) ? draft.base : clean.deps[0] || ''
      if(!clean.base) clean.anchor = 'Activation'
    }
    if(clean.unit === 'Immediately' || clean.unit === 'None'){ clean.anchor = 'Activation'; clean.base = '' }
    if(internal){ clean.type = 'Action'; clean.condition = 'Always'; clean.party = 'Operator'; clean.criteria = 'Manual' }
    if(websiteRelease){ clean.type = 'Action'; clean.criteria = 'Manual' }
    if(clean.type === 'Event'){ clean.criteria = 'Manual'; clean.notify = false }
    if(!Number.isInteger(clean.amount)) clean.amount = 0
    onApply(clean)
  }
  const filteredEligible = eligible.filter(item => item.title.toLowerCase().includes(search.trim().toLowerCase()))
  const titleLabel = isNew ? (draft.type === 'Event' ? 'New event' : 'New action') : (draft.type === 'Event' ? 'Edit event' : 'Edit action')
  return <div className="editorBackdrop">
    <section className="actionEditor" role="dialog" aria-modal="true" aria-label={titleLabel} ref={dialog} tabIndex={-1}>
      <div className="editorHead">
        <div>
          <p className="eyebrow">Outcome {index + 1}</p>
          <h2>{titleLabel}</h2>
        </div>
        <button type="button" className="editorClose" aria-label="Close editor" onClick={onCancel}><X aria-hidden size={20}/></button>
      </div>

      {errors.length > 0 && <div className="editorErrors" role="alert">
        <strong>Fix these before applying</strong>
        <ul>{errors.map((issue,item) => <li key={item}><button type="button" onClick={() => focusField(issue.field)}>{issue.message}</button></li>)}</ul>
      </div>}

      <div className="editorGroup">
        <h3>What happens</h3>
        <div className="projectFields">
          {bothTypes && <label>Result<select value={draft.type} data-field="type" onChange={event => setType(event.target.value)}><option value="Action">Action</option><option value="Event">Internal event</option></select></label>}
          {draft.type === 'Action'
            ? <div className="fieldWrap"><label>Action name<input required maxLength={160} value={draft.title} data-field="title" onChange={event => change({title:event.target.value})}/></label></div>
            : <label>Internal event<select value={draft.title} data-field="title" onChange={event => change({title:event.target.value})}>{c.events.map(name => <option key={name}>{name}</option>)}</select></label>}
          {!internal && <div className="fieldWrap">
            {showCondition ? <>
              <label>Condition for this outcome<select value={draft.condition === 'Always' ? c.conditions.find(item => item !== 'Always') || 'Needs domain' : draft.condition} data-field="condition" onChange={event => change({condition:event.target.value})}>
                {c.conditions.filter(item => item !== 'Always').map(name => <option key={name} value={name}>{conditionText(name)}</option>)}
              </select></label>
              <p className="hint">{conditionHelp[draft.condition] || 'Applies to this outcome only.'}</p>
              <Button type="button" onClick={() => { change({condition:'Always'}); setShowCondition(false) }}>Remove condition</Button>
            </> : <>
              {draft.condition !== 'Always' && <p className="hint">Saved condition: {conditionText(draft.condition)}</p>}
              <Button type="button" onClick={() => { change({condition:c.conditions.find(item => item !== 'Always') || 'Needs domain'}); setShowCondition(true) }}><Plus aria-hidden size={16}/>Add condition</Button>
            </>}
          </div>}
          {draft.type === 'Action' && <fieldset className="wfChoices">
            <legend>Priority</legend>
            <div className="choiceGrid">{c.priorities.map(priority => <label key={priority} className={`choice ${priorityCue(priority)}`}>
              <input type="radio" name="wf-priority" value={priority} checked={draft.priority === priority} onChange={() => change({priority})}/>
              <span className="cue" aria-hidden="true"/><span>{priority}</span>
            </label>)}</div>
          </fieldset>}
          {draft.type === 'Action' && !internal && <div className="fieldWrap">
            <label>Responsible<select value={draft.party} data-field="party" onChange={event => change({party:event.target.value})}>{c.parties.map(item => <option key={item}>{item}</option>)}</select></label>
            <p className="hint">{partyHelp[draft.party] || 'Choose who does the work. Prerequisites wait for completion regardless of who acts.'}</p>
          </div>}
          {draft.type === 'Action' && actionOnly && <div className="fieldWrap">
            <label>Completion criteria<select value={draft.criteria} data-field="criteria" onChange={event => change({criteria:event.target.value})}>{c.criteria.map(item => <option key={item}>{item}</option>)}</select></label>
            <p className="hint">{criteriaHelp[draft.criteria] || 'Choose how this action completes.'}</p>
          </div>}
          {draft.type === 'Action' && websiteRelease && <p className="hint">Completion criteria: Manual. Website release workflows create operator tasks only.</p>}
          {draft.type === 'Event' && <p className="hint">Internal events schedule a registered signal with manual completion. Action-only settings are hidden.</p>}
          {internal && draft.type === 'Action' && <p className="hint">Internal operator action with manual completion. Completing an action never authorizes work or replaces verified evidence.</p>}
          {draft.type === 'Action' && <label className="toggle"><input type="checkbox" checked={draft.notify} onChange={() => change({notify:!draft.notify})}/>Notify when this action is ready</label>}
          {draft.type === 'Action' && draft.notify && <p className="hint">Creates one in-app task-ready notice when this action becomes ready for an operator. Reminders and overdue notices use each account's saved offsets. Escalation notices do not depend on this setting. Push devices arrive later.</p>}
        </div>
      </div>

      <div className="editorGroup">
        <h3>When it happens</h3>
        <fieldset className="wfChoices">
          <legend>When is this due?</legend>
          <div className="choiceGrid">
            {([
              ['Immediately','Immediately','Starts as soon as the action becomes available.'],
              ['Period','After a period of time','Count hours, days, business days or weeks from a named starting point.'],
              ['Fixed','On a specific date',`Use a local date and time in ${zoneLabel} business time.`],
              ['None','No deadline','Never sets a due date. Prerequisites still apply.'],
            ] as [DueMode,string,string][]).map(([value,label,help]) => <label key={value} className="choice">
              <input type="radio" name="wf-due" value={value} checked={mode === value} disabled={value === 'None' && draft.type === 'Event'} onChange={() => setMode(value)}/>
              <span>{label}<small>{help}</small></span>
            </label>)}
          </div>
        </fieldset>
        {mode === 'Period' && <>
          <div className="deadlineLine">
            <label>Amount<input type="number" min={0} max={3660} step={1} required value={draft.amount} data-field="amount" onChange={event => change({amount:event.target.value === '' ? 0 : Number(event.target.value)})}/></label>
            <label>Unit<select value={draft.unit} data-field="unit" onChange={event => change({unit:event.target.value})}>{units.map(unit => <option key={unit}>{unit}</option>)}</select></label>
            <label>Starting point<select value={startValue} data-field="start" onChange={event => setStart(event.target.value)}>
              <option value="Event">Workflow trigger</option>
              <option value="Activation">Action becomes available</option>
              {draft.deps.map(key => <option key={key} value={'prereq:' + key}>After “{rowName(currentRows,key)}”</option>)}
              {draft.anchor === 'Prerequisite' && !draft.deps.includes(draft.base) && <option value="">Choose a prerequisite</option>}
            </select></label>
          </div>
          <p className="hint">“Workflow trigger” counts from when the event starts the workflow. “Action becomes available” counts from when all prerequisites are complete. Hours are elapsed time; calendar days, business days and weeks keep {zoneLabel} wall time.</p>
        </>}
        {mode === 'Fixed' && <>
          <label>Due date and time · {zoneLabel}<input type="datetime-local" required value={draft.fixed} data-field="fixed" onChange={event => change({fixed:event.target.value})}/></label>
          <p className="hint">Enter local {zoneLabel} business time ({zone}). Missing times or times that do not exist during a daylight-saving change are rejected.</p>
        </>}
        {mode === 'Immediately' && <p className="hint">Immediately hides interval inputs. The action still waits for every prerequisite before it becomes available.</p>}
        {mode === 'None' && <p className="hint">No deadline hides timing inputs. The action still waits for its prerequisites and never starts earlier.</p>}
        <div className="deadlineSummary" aria-live="polite"><small>Deadline summary</small><p>{scheduleText(draft,currentRows)}</p></div>
        {warning && <p className="deadlineWarning" role="note"><TriangleAlert aria-hidden size={18}/><span>{warning}</span></p>}
      </div>

      <div className="editorGroup">
        <h3>Escalation <small>optional</small></h3>
        <p className="hint">Escalation marks this outcome once when it stays open past its threshold. It sends no message and changes no evidence. Holds pause it.</p>
        <label className="toggle"><input type="checkbox" data-field="escalation" checked={!!currentEscalation} onChange={() => change({escalation:currentEscalation ? null : {unit:(c.escalationUnits || ['Hours'])[0],amount:24,anchor:'Deadline'}})}/>Escalate this outcome if still open</label>
        {currentEscalation && <>
          <div className="deadlineLine">
            <label>Escalation amount<input type="number" min={1} max={3660} step={1} required value={currentEscalation.amount} data-field="escalation-amount" onChange={event => change({escalation:{...currentEscalation,amount:event.target.value === '' ? 0 : Number(event.target.value)}})}/></label>
            <label>Escalation unit<select value={currentEscalation.unit} data-field="escalation-unit" onChange={event => change({escalation:{...currentEscalation,unit:event.target.value}})}>{(c.escalationUnits || ['Hours','Business days']).map(unit => <option key={unit}>{unit}</option>)}</select></label>
            <label>Escalation starts from<select value={currentEscalation.anchor} data-field="escalation-anchor" onChange={event => change({escalation:{...currentEscalation,anchor:event.target.value}})}>{(c.escalationAnchors || ['Deadline','Activation']).map(anchor => <option key={anchor}>{anchor === 'Deadline' ? 'The deadline' : 'Activation'}</option>)}</select></label>
          </div>
          <p className="hint">Enter 1 to 3660. “The deadline” counts from the current deadline; “Activation” counts from when the outcome becomes available. Business days use the workflow calendar.</p>
          <div className="deadlineSummary" aria-live="polite"><small>Escalation summary</small><p>{escalationText(currentEscalation)} while the outcome stays open.</p></div>
        </>}
      </div>

      <div className="editorGroup">
        <h3>What it depends on</h3>
        <p className="hint">Actions wait until every required action completes. Prerequisites must be earlier actions in the list. Display order alone does not change execution order.</p>
        {invalidDeps.length > 0 && <p className="fieldError" role="alert">Some prerequisites are not earlier actions any more. Remove them before applying.</p>}
        {draft.deps.length > 0
          ? <ul className="chipList">{draft.deps.map(key => <li key={key} className="chip"><span>{rowName(currentRows,key)}</span>
              <button type="button" aria-label={`Remove prerequisite ${rowName(currentRows,key)}`} onClick={() => toggleDep(key,false)}><X aria-hidden size={16}/></button></li>)}</ul>
          : <p className="hint">No prerequisite. This outcome can start independently.</p>}
        {draft.deps.length === 0 && !showDeps && <Button type="button" onClick={() => setShowDeps(true)}><Plus aria-hidden size={16}/>Require another action</Button>}
        {showDeps && <div className="depPicker" data-field="deps">
          <label>Find prerequisite<input type="search" value={search} placeholder="Search earlier actions" onChange={event => setSearch(event.target.value)}/></label>
          {eligible.length
            ? filteredEligible.length
              ? <ul className="depList">{filteredEligible.map(item => <li key={item.key}><label>
                  <input type="checkbox" checked={draft.deps.includes(item.key)} onChange={event => toggleDep(item.key,event.target.checked)}/>
                  <span>{item.title || 'Untitled outcome'}</span>
                </label></li>)}</ul>
              : <p className="hint">No matching earlier actions.</p>
            : <p className="hint">No earlier actions are available. Move this outcome later or add an earlier action first.</p>}
          {draft.deps.length > 0 && <div className="projectLine"><Button type="button" onClick={() => setShowDeps(false)}>Done choosing prerequisites</Button></div>}
        </div>}
        {draft.deps.length > 0 && draft.anchor === 'Prerequisite' && !draft.deps.includes(draft.base) && <p className="fieldError" role="alert">Choose the prerequisite that starts this deadline in When it happens.</p>}
      </div>

      <div className="projectLine editorActions">
        <Button type="button" onClick={onCancel}>Cancel</Button>
        <Button type="button" variant="primary" onClick={apply}>Apply changes</Button>
      </div>
    </section>
  </div>
}

export function Builder({c,csrf,initial,close,template}:{template:boolean,c:Catalog,csrf:string,initial?:Definition,close:()=>void}){
  const business = useBusiness()
  zone = c.timezone || business.calendar?.timezone || 'America/New_York'
  zoneLabel = (c.timezoneLabel || business.calendar?.label || 'Eastern time').replace(/\s*time$/i,'') || 'Eastern'
  const [startSpec] = useState<Spec>(() => clone(initial?.spec || (template ? templateExample(c) : example())))
  const [s,set] = useState<Spec>(() => clone(startSpec))
  const [section,setSection] = useState<Section>('basics')
  const admin=useAdministrator()
  const [reason,why] = useState('')
  const [confirmed,confirm] = useState(false)
  const [facts,fact] = useState({domain:false,hosting:false,platform:'Static'})
  const [sim,result] = useState<{state:string,deadline:string|null,local?:string,localDeadline?:string,escalation?:string,escalationDue?:string,skippedReason?:string,reason?:string,config:Row}[]>()
  const [edit,setEdit] = useState<{row:Row,isNew:boolean,timing?:boolean}|null>(null)
  const [removing,setRemoving] = useState<{row:Row,dependents:Row[]}|null>(null)
  const [confirmState,setConfirm] = useState<{title:string,lines:string[],confirmLabel:string,action:()=>void}|null>(null)
  const [discard,setDiscard] = useState(false)
  const [saveErrors,setSaveErrors] = useState<Issue[]>([])
  const [saveError,setSaveError] = useState<{message:string,conflict?:boolean}|null>(null)
  const [simError,setSimError] = useState('')
  const [busy,setBusy] = useState(false)
  const [lastAction,setLastAction] = useState<'save'|'simulate'|null>(null)
  const [moveError,setMoveError] = useState('')
  const [dragKey,setDragKey] = useState('')
  const [pendingFocus,setPendingFocus] = useState<string|null>(null)
  const [holidayDate,setHolidayDate] = useState('')
  const [holidayError,setHolidayError] = useState('')
  const cache = useQueryClient()
  const dirty = JSON.stringify(s) !== JSON.stringify(startSpec)

  useEffect(() => {
    if(!dirty) return
    const warn = (event:BeforeUnloadEvent) => { event.preventDefault() }
    window.addEventListener('beforeunload',warn)
    return () => window.removeEventListener('beforeunload',warn)
  },[dirty])
  useEffect(() => {
    if(edit || !pendingFocus) return
    const node = document.querySelector<HTMLElement>(`[data-edit-key="${pendingFocus}"]`)
    if(node){ node.focus({preventScroll:true}); setPendingFocus(null) }
  },[edit,pendingFocus])

  function patch(d:Partial<Spec>){
    set(current => ({...current,...d}))
    result(undefined)
    confirm(false)
    setSaveErrors([])
    setSaveError(null)
    setSimError('')
    setMoveError('')
  }
  function guard(title:string,lines:string[],confirmLabel:string,action:()=>void){
    setConfirm({title,lines,confirmLabel,action})
  }
  function requestClose(){
    if(dirty) setDiscard(true)
    else close()
  }
  const service = s.module === 'Service'
  const k = s.kickoff
  const internal = service || !!k
  const websiteRelease = s.trigger === 'Website release verified'
  const businessDaysUsed = s.rows.some(item => item.unit === 'Business days')
  const basicNameIssue = saveErrors.find(item => item.section === 'basics' && item.field === 'name')
  const whenIssue = saveErrors.find(item => item.section === 'trigger' && item.field === 'when')
  const percentIssue = saveErrors.find(item => item.section === 'trigger' && item.field === 'percent')
  const reasonIssue = saveErrors.find(item => item.section === 'review' && item.field === 'reason')

  function requestModule(module:string){
    if(module === s.module) return
    const nextSpec = module === 'Service'
      ? {...example(),module,category:'Any',trigger:'Ticket created',name:'Ticket review',description:'Review the issue and agree on a next step.',rows:[row('Review ticket')]}
      : example()
    guard(`Change module to ${module}?`,[
      `Changing Module from ${s.module} to ${module} replaces the current draft with the ${module} example.`,
      `These values will be lost: “${s.name || 'Untitled'}”, the description, the trigger and ${s.rows.length} ${s.rows.length === 1 ? 'outcome' : 'outcomes'} with their timing and dependencies.`,
      'Cancel keeps your current draft.',
    ],'Replace draft',() => {
      set(current => ({...current,...nextSpec}))
      result(undefined); confirm(false); setSaveErrors([]); setSaveError(null); setSimError(''); setMoveError(''); setSection('basics')
    })
  }
  function requestCategory(category:string){
    if(category === s.category) return
    const current = s.kickoff
    const nextPlatform = category === 'Website' ? (current && ['Static','WordPress'].includes(current.platform) ? current.platform : 'Static') : 'Infrastructure'
    const apply = () => patch({category,kickoff:current ? {...current,platform:nextPlatform} : undefined})
    if(current && nextPlatform !== current.platform){
      guard(`Change project type to ${category}?`,[
        `The kickoff template currently uses the ${current.platform} website platform.`,
        `Changing Applies to ${category} replaces the platform with ${nextPlatform}.`,
        'Cancel keeps the current platform and draft.',
      ],'Change type',apply)
    } else apply()
  }
  function requestTrigger(next:string){
    if(next === s.trigger) return
    if(next === 'Synthetic project kickoff'){
      const loses = s.rows.some(item => item.condition !== 'Always' || item.type !== 'Action' || item.party !== 'Operator' || item.criteria !== 'Manual')
      const apply = () => patch({
        trigger:next,category:s.category === 'Infrastructure' ? 'Infrastructure' : 'Website',classification:'',condition:'Always',
        kickoff:{percent:defaultDeposit(c),platform:s.category === 'Infrastructure' ? 'Infrastructure' : 'Static'},completedName:'',
        rows:s.rows.map(item => ({...item,condition:'Always',type:'Action',party:'Operator',criteria:'Manual',
          unit:item.unit === 'None' ? 'Immediately' : item.unit,anchor:item.unit === 'None' ? 'Activation' : item.anchor,
          fixed:item.unit === 'None' ? '' : item.fixed})),
      })
      if(loses) guard('Use the synthetic kickoff trigger?',[
        'Synthetic kickoff supports operator actions only. Every outcome becomes a manual operator action with the condition Every matching trigger; custom conditions and action types are lost.',
        'Timing, order and prerequisites are preserved. Completed action names are cleared.',
        'Cancel keeps the current trigger and draft.',
      ],'Change trigger',apply)
      else apply()
      return
    }
    const apply = () => patch({trigger:next,completedName:'',kickoff:undefined})
    if(k) guard('Change trigger away from synthetic kickoff?',[
      'Leaving Synthetic project kickoff removes its deposit percentage, platform and template settings.',
      'Existing outcomes, timing and prerequisites are kept.',
      'Cancel keeps the current trigger and draft.',
    ],'Change trigger',apply)
    else apply()
  }
  function startDraft(kind:'blank'|'example'){
    const next = kind === 'blank' ? blankExample(c,template) : (template ? templateExample(c) : example())
    const run = () => {
      set(current => ({...current,...next}))
      result(undefined); confirm(false); setSaveErrors([]); setSaveError(null); setSimError(''); setMoveError('')
    }
    if(dirty) guard(kind === 'blank' ? 'Start a blank workflow?' : 'Use the editable example?',[
      'This replaces your current draft and its unsaved edits.',
      'Cancel keeps your current draft.',
    ],kind === 'blank' ? 'Start blank' : 'Use example',run)
    else run()
  }
  function addHoliday(){
    const value = holidayDate.trim()
    const parsed = new Date(value + 'T00:00:00Z')
    if(!/^\d{4}-\d{2}-\d{2}$/.test(value) || Number.isNaN(parsed.getTime()) || parsed.toISOString().slice(0,10) !== value){
      setHolidayError('Enter a valid date.')
      return
    }
    if(s.holidays.includes(value)){ setHolidayError('That date is already listed.'); return }
    if(s.holidays.length >= 120){ setHolidayError('Use 120 holidays or fewer.'); return }
    setHolidayError('')
    patch({holidays:[...s.holidays,value].sort()})
    setHolidayDate('')
  }
  function removeHoliday(value:string){
    setHolidayError('')
    patch({holidays:s.holidays.filter(item => item !== value)})
  }
  function openNew(event:boolean){
    const initialRow = event
      ? {...row(c.events[0] || '','Immediately','Standard'),type:'Event',title:c.events[0] || '',criteria:'Manual',party:'Operator',notify:false}
      : row('')
    setEdit({row:initialRow,isNew:true})
  }
  function applyRow(next:Row){
    const exists = s.rows.some(item => item.key === next.key)
    const rows = exists ? s.rows.map(item => item.key === next.key ? next : item) : [...s.rows,next]
    patch({rows})
    setEdit(null)
    if(!exists) setPendingFocus(next.key)
  }
  function duplicateRow(r:Row){
    const copy:Row = {...clone(r),key:crypto.randomUUID(),title:(r.title + ' (copy)').slice(0,160),deps:[...r.deps]}
    const index = s.rows.findIndex(item => item.key === r.key)
    const rows = [...s.rows]
    rows.splice(index + 1,0,copy)
    patch({rows})
    setPendingFocus(copy.key)
  }
  function moveTo(from:number,to:number){
    if(from === to || from < 0 || to < 0 || from >= s.rows.length || to >= s.rows.length) return
    const step = to > from ? 1 : -1
    const rows = [...s.rows]
    let index = from
    while(index !== to){
      const nextIndex = index + step
      const moved = rows[index], other = rows[nextIndex]
      if(moved.deps.includes(other.key)){
        const movedTitle = moved.title.trim() || 'Untitled outcome'
        const otherTitle = other.title.trim() || 'Untitled outcome'
        setMoveError(`“${movedTitle}” requires “${otherTitle}”, so it must stay after that action. Move “${otherTitle}” or remove the prerequisite first.`)
        return
      }
      if(other.deps.includes(moved.key)){
        const movedTitle = moved.title.trim() || 'Untitled outcome'
        const otherTitle = other.title.trim() || 'Untitled outcome'
        setMoveError(`“${otherTitle}” requires “${movedTitle}”, so “${movedTitle}” must stay before it. Move “${otherTitle}” or remove its prerequisite first.`)
        return
      }
      rows[nextIndex] = moved
      rows[index] = other
      index = nextIndex
    }
    patch({rows})
  }
  function moveKey(key:string,target:number){
    moveTo(s.rows.findIndex(item => item.key === key),target)
  }
  function dropKey(dragged:string,target:string){
    moveTo(s.rows.findIndex(item => item.key === dragged),s.rows.findIndex(item => item.key === target))
  }
  function askRemove(r:Row){
    setRemoving({row:r,dependents:s.rows.filter(item => item.deps.includes(r.key))})
  }
  function removeConfirmed(){
    if(!removing) return
    const key = removing.row.key
    const rows = s.rows.filter(item => item.key !== key).map(item => {
      if(!item.deps.includes(key)) return item
      const deps = item.deps.filter(dep => dep !== key)
      let base = item.base
      let anchor = item.anchor
      if(base === key || !deps.includes(base)) base = deps[0] || ''
      if(anchor === 'Prerequisite' && !base) anchor = 'Activation'
      return {...item,deps,base,anchor}
    })
    patch({rows})
    setRemoving(null)
    requestAnimationFrame(() => document.querySelector<HTMLElement>('[data-builder-add]')?.focus({preventScroll:true}))
  }
  function changeFact(next:Partial<typeof facts>){
    fact(current => ({...current,...next}))
    result(undefined)
    setSimError('')
  }
  async function simulate(){
    if(busy) return
    setSimError(''); setSaveError(null)
    setBusy(true); setLastAction('simulate')
    try{
      const response = await call<{simulation:typeof sim}>(csrf,{spec:s,series:initial?.series,version:initial?.version || 0,reason,confirmed,facts,action:'simulate'})
      result(response.simulation || [])
    } catch(error){
      setSimError(error instanceof Error ? error.message : 'Check your connection.')
    } finally { setBusy(false) }
  }
  function issuesForSave(){
    const issues = validateSpec(s,c,internal,websiteRelease)
    if(!admin && !reason.trim()) issues.push({section:'review',field:'reason',message:'Enter a reason for configuration.'})
    else if(reason.length > 500) issues.push({section:'review',field:'reason',message:'Use 500 characters or fewer for the reason.'})
    if(!confirmed) issues.push({section:'review',field:'confirmed',message:'Confirm that you reviewed the workflow and its effects.'})
    return issues
  }
  function jumpTo(issue:Issue){
    setSection(issue.section)
    if(issue.rowKey){
      const found = s.rows.find(item => item.key === issue.rowKey)
      if(found){ setEdit({row:clone(found),isNew:false}); return }
    }
    requestAnimationFrame(() => {
      const node = issue.field ? document.querySelector<HTMLElement>(`[data-builder-field="${issue.field}"]`) : null
      if(node){ node.scrollIntoView({block:'nearest'}); node.focus({preventScroll:true}) }
    })
  }
  async function handleSubmit(event:React.FormEvent){
    event.preventDefault()
    setSaveError(null)
    const issues = issuesForSave()
    setSaveErrors(issues)
    if(issues.length){ setSection('review'); return }
    if(busy) return
    setBusy(true); setLastAction('save')
    try{
      await call(csrf,{spec:s,series:initial?.series,version:initial?.version || 0,reason,confirmed,facts,action:'save'})
      await cache.invalidateQueries({queryKey:['recipes']})
      close()
    } catch(error){
      const message = error instanceof Error ? error.message : 'Check your connection.'
      setSaveError({message,conflict:(error as RequestError).status === 409})
    } finally { setBusy(false) }
  }
  function reloadLatest(){
    void cache.invalidateQueries({queryKey:['recipes']})
    close()
  }
  const firstIssues = (['basics','trigger','actions','review'] as Section[]).map(name => saveErrors.find(item => item.section === name)).filter(Boolean) as Issue[]
  const triggers = service ? c.serviceTriggers : c.triggers.filter(t=>t!=="Synthetic project kickoff")
  const othersHelp = k
    ? 'Enroll each test opportunity after discovery. The deposit invoice must match the percentage of the quote rounded to cents. Event deadlines start when the final requirement is met. Enrolled opportunities keep this revision.'
    : service
      ? 'Internal operator actions only. Completing a task cannot authorize work. Changes apply to future events.'
      : 'Verified deposit and agreement events require future authoritative integrations. For manual records choose Deposit attested. A manual record cannot verify payment.'

  return <>
    <form className="panel projectForm builder" noValidate onSubmit={handleSubmit}>
      <div className="builderHead">
        <div>
          <p className="eyebrow">Workflow builder</p>
          <h2>{initial ? 'Revise workflow' : 'New workflow · editable example'}</h2>
        </div>
        <div className="builderStatus">
          {dirty && <span className="unsavedBadge" role="status">Unsaved changes</span>}
          <Button type="button" onClick={requestClose}>Cancel</Button>
        </div>
      </div>
      <p className="builderHint">{initial ? `Revising ${initial.spec.name} · v${initial.version}. ` : template ? 'Editable kickoff template example. ' : 'Editable example. '}{s.module} · {zoneLabel} time. Each outcome is independent unless it has prerequisites. This creates internal work only.</p>
      <nav className="builderSections" aria-label="Workflow sections">
        {(['basics','trigger','actions','review'] as Section[]).map(name => <button key={name} type="button" aria-current={section === name ? 'step' : undefined} onClick={() => setSection(name)}>{sectionLabels[name]}</button>)}
      </nav>

      {section === 'basics' && <div className="builderPanel" role="region" aria-label="Basics">
        <h3>{sectionLabels.basics}</h3>
        <p className="builderHint">Name the workflow and choose what it applies to. {initial ? `Module is locked on revisions; create a new workflow to change modules.` : 'Use the editable example or clear it to start blank. Nothing runs until you save and a future event matches.'}</p>
        {!initial && <div className="draftStart">
          <p><strong>Editable example</strong> · {template ? 'Synthetic kickoff template draft.' : 'Website workflow draft.'} You can edit every value before saving.</p>
          <div className="projectLine">
            <Button type="button" onClick={() => startDraft('blank')}>Start blank</Button>
            <Button type="button" onClick={() => startDraft('example')}>Load editable example</Button>
          </div>
        </div>}
        <div className="projectFields">
          {initial
            ? <div className="lockedField"><span>Module</span><strong>{s.module}</strong><small>Locked on revisions. Create a new workflow to change modules.</small></div>
            : <label>Module<select value={s.module} onChange={event => requestModule(event.target.value)}><option>Projects</option><option>Service</option></select></label>}
          <div className="fieldWrap">
            <label>Workflow name<input required maxLength={160} value={s.name} data-builder-field="name" aria-invalid={!!basicNameIssue} onChange={event => patch({name:event.target.value})}/></label>
            {basicNameIssue && <p className="fieldError" role="alert">{basicNameIssue.message}</p>}
          </div>
          {!service && <label>Applies to<select value={s.category} onChange={event => requestCategory(event.target.value)}>{(k ? ['Website','Infrastructure'] : ['Website','Infrastructure','Any']).map(item => <option key={item}>{item}</option>)}</select></label>}
          {!internal && <label>Service classification<input placeholder="Any classification" maxLength={100} value={s.classification} onChange={event => patch({classification:event.target.value})}/></label>}
          <label>Description<input maxLength={800} value={s.description} onChange={event => patch({description:event.target.value})}/></label>
        </div>
      </div>}

      {section === 'trigger' && <div className="builderPanel" role="region" aria-label="Trigger">
        <h3>{sectionLabels.trigger}</h3>
        <p className="builderHint">Choose what starts this workflow. Only matching future events use the saved revision.</p>
        <div className="projectFields">
          <div className="fieldWrap">
            <label>When<select value={s.trigger} data-builder-field="when" aria-invalid={!!whenIssue} onChange={event => requestTrigger(event.target.value)}>{triggers.map(trigger => <option key={trigger}>{trigger}</option>)}</select></label>
            {whenIssue && <p className="fieldError" role="alert">{whenIssue.message}</p>}
          </div>
          {!internal && <label>Workflow condition<select value={s.condition} onChange={event => patch({condition:event.target.value})}>{c.conditions.map(item => <option key={item}>{item}</option>)}</select></label>}
          {k && <div className="fieldWrap">
            <label>Required deposit (%)<input type="number" min={1} max={100} required value={k.percent || ''} data-builder-field="percent" aria-invalid={!!percentIssue} onChange={event => patch({kickoff:{...k,percent:event.target.value === '' ? 0 : Number(event.target.value)}})}/></label>
            {percentIssue && <p className="fieldError" role="alert">{percentIssue.message}</p>}
          </div>}
          {k && s.category === 'Website' && <label>Website platform<select value={k.platform} onChange={event => patch({kickoff:{...k,platform:event.target.value}})}><option>Static</option><option>WordPress</option></select></label>}
          {s.trigger === 'Action completed' && <label>Completed action name<input placeholder="Any action" maxLength={160} value={s.completedName} onChange={event => patch({completedName:event.target.value})}/></label>}
        </div>
        <p className="triggerSentence"><strong>Trigger:</strong> {triggerSentence(s)}</p>
        <small>{othersHelp}</small>
        {businessDaysUsed && <fieldset className="holidayEditor">
          <legend>Business holidays</legend>
          <p className="builderHint">Business-day deadlines skip weekends and these dates. Dates are stored on this workflow revision and keep older revisions reproducible.</p>
          {s.holidays.length > 0
            ? <ul className="holidayList">{s.holidays.map(value => <li key={value}><span>{dateText(value)} <small>({value})</small></span>
                <button type="button" aria-label={`Remove holiday ${value}`} onClick={() => removeHoliday(value)}><X aria-hidden size={16}/></button></li>)}</ul>
            : <p className="hint">No business holidays added.</p>}
          <div className="holidayAdd">
            <label>Add business holiday<input type="date" value={holidayDate} onChange={event => { setHolidayDate(event.target.value); setHolidayError('') }}/></label>
            <Button type="button" onClick={addHoliday}>Add holiday</Button>
          </div>
          {holidayError && <p className="fieldError" role="alert">{holidayError}</p>}
        </fieldset>}
      </div>}

      {section === 'actions' && <div className="builderPanel" role="region" aria-label="Actions">
        <div className="actionsHead">
          <div>
            <h3>{sectionLabels.actions}</h3>
            <p className="builderHint">Display order only. Independent actions can start together; dependencies control execution order.</p>
          </div>
        </div>
        {moveError && <p className="fieldError" role="alert">{moveError}</p>}
        {!s.rows.length && <p className="hint">No outcomes yet. Add an action to start.</p>}
        <div className="actionList">{s.rows.map((item,index) => <ActionCard key={item.key} r={item} index={index} count={s.rows.length} rows={s.rows} internal={internal}
          onEdit={timing => setEdit({row:clone(item),isNew:false,timing})}
          onMove={moveKey}
          onDuplicate={() => duplicateRow(item)}
          onRemove={() => askRemove(item)}
          dragKey={dragKey} setDragKey={setDragKey} onDropKey={dropKey}/>)}</div>
        <div className="projectLine actionsAdd">
          {s.rows.length < 24 && <Button type="button" data-builder-add="" onClick={() => openNew(false)}><Plus aria-hidden size={16}/>Add action</Button>}
          {!internal && !websiteRelease && s.rows.length < 24 && <Button type="button" onClick={() => openNew(true)}><Plus aria-hidden size={16}/>Add event</Button>}
          {s.rows.length >= 24 && <small>Use 24 outcomes or fewer.</small>}
        </div>
      </div>}

      {section === 'review' && <div className="builderPanel" role="region" aria-label="Review">
        <h3>{sectionLabels.review}</h3>
        {firstIssues.length > 0 && <div className="saveSummary" role="alert">
          <p><strong>Fix these before saving</strong></p>
          <ul>{firstIssues.map(issue => <li key={issue.section}><button type="button" onClick={() => jumpTo(issue)}>{sectionNames[issue.section]}: {issue.message}</button></li>)}</ul>
        </div>}
        <div className="reviewGrid">
          <section className="reviewBlock">
            <h4>Basics</h4>
            <p><strong>{s.name || 'Untitled workflow'}</strong> · {s.module} · {service ? 'Service tickets' : k ? 'Synthetic kickoff' : s.category === 'Any' ? 'Any project type' : s.category + ' projects'}</p>
            {s.description && <p>{s.description}</p>}
            {s.classification && <p>Service classification: {s.classification}</p>}
            <button type="button" className="reviewEdit" onClick={() => setSection('basics')}>Edit basics</button>
          </section>
          <section className="reviewBlock">
            <h4>Trigger</h4>
            <p>{triggerSentence(s)}</p>
            {k && <p>{k.platform} · {k.percent}% deposit · Synthetic only</p>}
            {s.trigger === 'Action completed' && s.completedName && <p>Completed action: {s.completedName}</p>}
            {s.condition !== 'Always' && !internal && <p>Workflow condition: {conditionText(s.condition)}</p>}
            {s.holidays.length > 0 && businessDaysUsed && <p>Business holidays: {s.holidays.map(dateText).join(', ')}</p>}
            <button type="button" className="reviewEdit" onClick={() => setSection('trigger')}>Edit trigger</button>
          </section>
          <section className="reviewBlock reviewActions">
            <h4>Outcomes ({s.rows.length})</h4>
            <p>Display order only. Independent actions can start together.</p>
            <ol className="reviewOutcomes">{s.rows.map((item,index) => <li key={item.key}>
              <strong>{item.title.trim() || `Untitled ${item.type.toLowerCase()} ${index + 1}`}</strong>
              <p>{scheduleText(item,s.rows)}</p>
              <small>{[conditionText(item.condition),dependencyText(item,s.rows),item.type === 'Action' ? item.priority : '',item.escalation ? escalationText(item.escalation) : ''].filter(Boolean).join(' · ')}</small>
            </li>)}</ol>
            <button type="button" className="reviewEdit" onClick={() => setSection('actions')}>Edit actions</button>
          </section>
        </div>
        {initial && <section className="reviewBlock">
          <h4>Changes in this revision</h4>
          {(() => { const changes = describeChanges(initial.spec,s); return changes.length ? <ul className="changeList">{changes.map((line,index) => <li key={index}>{line}</li>)}</ul> : <p>No changes yet.</p> })()}
          <p>Future matching events use version {initial.version + 1} after saving. Existing projects keep their previous version unless you review and apply changes to a project.</p>
        </section>}
        {!initial && <p className="reviewEffect">Saving creates version 1 for future matching events. {s.enabled ? 'This workflow will be enabled on save.' : 'This workflow stays disabled until enabled.'}</p>}

        <section className="simulateArea" aria-label="Simulation">
          <h4>Simulation · test only</h4>
          <p className="builderHint">Test the current draft with synthetic facts. Simulation never saves the workflow or creates actions or project execution.</p>
          {!internal && <div className="projectFields">
            {(['domain','hosting'] as const).map(key => <label key={key} className="toggle"><input type="checkbox" checked={facts[key]} onChange={() => changeFact({[key]:!facts[key]})}/>Existing {key}</label>)}
            <label>Platform<select value={facts.platform} onChange={event => changeFact({platform:event.target.value})}><option>Static</option><option>WordPress</option><option>Other</option></select></label>
          </div>}
          <div className="projectLine"><Button type="button" disabled={busy} onClick={simulate}>{busy && lastAction === 'simulate' ? 'Simulating…' : 'Run simulation'}</Button></div>
          {sim && <div className="simResult" role="status">
            <p><strong>Simulation · No actions saved</strong></p>
            {!sim.length && <p>Trigger condition unmet.</p>}
            {sim.map(item => <p key={item.config.key}><strong>{item.config.title || 'Untitled'}</strong> · {item.state}{item.state === 'Skipped' ? ` · ${item.skippedReason || item.reason || 'Condition not met'}` : ''} · {item.deadline ? `${clock(item.deadline)}${item.local || item.localDeadline ? ` (${item.local || item.localDeadline})` : ''}` : item.state === 'Pending prerequisites' ? 'Calculated on activation' : 'No deadline'}{item.escalation || item.escalationDue ? ` · Escalates ${item.escalation || item.escalationDue}` : ''}</p>)}
          </div>}
          {simError && <p className="fieldError" role="alert">{simError}</p>}
        </section>

        <section className="saveArea">
          <h4>Enable and save</h4>
          <label className="toggle"><input type="checkbox" checked={s.enabled} onChange={() => patch({enabled:!s.enabled})}/>Enable for future events</label>
          <div className="fieldWrap">
            <label>Reason for configuration{admin?" (optional)":""}<input required={!admin} maxLength={500} data-builder-field="reason" aria-invalid={!!reasonIssue} value={reason} onChange={event => { why(event.target.value); setSaveErrors([]) }}/></label>
            {reasonIssue && <p className="fieldError" role="alert">{reasonIssue.message}</p>}
          </div>
          <label className="toggle"><input type="checkbox" checked={confirmed} onChange={() => { confirm(!confirmed); setSaveErrors([]) }}/>I reviewed the workflow and its effects</label>
          {saveError && <div className="saveConflict" role="alert">
            <p>{saveError.message}</p>
            {saveError.conflict && <p>The saved workflow changed since you opened it. Your draft is still here. Reload the latest workflow to review the changes before saving again.</p>}
            {saveError.conflict && <div className="projectLine"><Button type="button" onClick={reloadLatest}>Reload latest</Button></div>}
          </div>}
          <div className="projectLine">
            <Button type="button" onClick={requestClose}>Cancel</Button>
            <Button type="submit" variant="primary" disabled={!confirmed || busy}>{busy && lastAction === 'save' ? 'Saving…' : 'Save revision'}</Button>
          </div>
        </section>
      </div>}
    </form>

    {edit && <ActionEditor timing={edit.timing} row={edit.row} index={s.rows.findIndex(item => item.key === edit.row.key) >= 0 ? s.rows.findIndex(item => item.key === edit.row.key) : s.rows.length}
      rows={s.rows} c={c} internal={internal} websiteRelease={websiteRelease} isNew={edit.isNew}
      onCancel={() => setEdit(null)} onApply={applyRow}/>}
    {removing && <ConfirmDialog title={`Remove “${removing.row.title.trim() || 'Untitled outcome'}”?`}
      lines={removing.dependents.length
        ? [`These outcomes require it: ${removing.dependents.map(item => `“${item.title.trim() || 'Untitled outcome'}”`).join(', ')}.`, 'Removing it clears that prerequisite from them. Their timing starting point changes to Action becomes available when needed.', 'Cancel keeps the outcome and its prerequisites.']
        : ['This removes the outcome from the workflow draft.', 'Cancel keeps the current draft.']}
      confirmLabel={removing.dependents.length ? `Remove and clear ${removing.dependents.length} requirement${removing.dependents.length === 1 ? '' : 's'}` : 'Remove outcome'}
      onCancel={() => setRemoving(null)} onConfirm={removeConfirmed}/>}
    {confirmState && <ConfirmDialog title={confirmState.title} lines={confirmState.lines} confirmLabel={confirmState.confirmLabel}
      onCancel={() => setConfirm(null)}
      onConfirm={() => { const action = confirmState.action; setConfirm(null); action() }}/>}
    {discard && <ConfirmDialog title="Discard unsaved changes?" lines={['Your edits to this workflow draft will be lost.', 'Cancel keeps you in the builder with your draft.']} confirmLabel="Discard changes"
      onCancel={() => setDiscard(false)} onConfirm={() => { setDiscard(false); close() }}/>}
  </>
}
