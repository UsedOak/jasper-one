import {useState} from 'react'
import {ChevronDown,ChevronRight,Check,Image,FileText,FileSpreadsheet} from 'lucide-react'
import {Button} from '../Button'
import type {Job,useUploads} from './queue'

type Queue=ReturnType<typeof useUploads>
type Actions={queue:Queue,open:(id:string)=>void,revise:(job:Job)=>void}
function Transfer({j,queue,open,revise}:Actions&{j:Job}){
  const [name,rename]=useState(j.name)
  const [more,toggle]=useState(false)
  const Glyph=j.file.type.startsWith('image/')?Image:j.name.endsWith('.csv')?FileSpreadsheet:FileText
  return <div className="transfer" data-step={j.status}>
    <div className="fmRow">
      <Button aria-expanded={more} onClick={()=>toggle(!more)}>{more?<ChevronDown/>:<ChevronRight/>}<Glyph aria-hidden/>{j.name}</Button>
      <span>{j.status==='Verifying'?'Uploaded · verifying storage':j.status}
        {j.status==='Uploading'&&j.total?' · '+j.progress+'%':''}</span>
      {j.status==='Saved'?<Check/>:!j.error&&<>
        <progress aria-label={j.name} value={j.total?j.loaded:undefined} max={j.total}/><Button onClick={()=>queue.cancel(j)}>Cancel</Button></>}
    </div>
    {more&&<p>{j.path&&j.path+'/'}{j.file.name} · {j.file.size.toLocaleString('en-US')} bytes · {j.fields.id?'Revision':'Upload'}</p>}
    {j.error&&<>
      <div role="alert">{j.error}</div>
      {j.existing&&<div className="fmRow"><b>{j.existing.name} · v{j.existing.current}</b>
        <Button onClick={()=>open(j.existing!.id)}>Open existing document</Button>
        <Button onClick={()=>revise(j)}>Save as new revision</Button></div>}
      <div className="fmRow">
        {!j.fields.id&&<label>Rename and retry<input aria-label="Retry filename" value={name} onChange={e=>rename(e.target.value)}/></label>}
        <Button disabled={!name.trim()} onClick={()=>queue.retry(j,name)}>Retry</Button>
        <Button onClick={()=>queue.skip(j)}>Skip this file</Button>
      </div>
    </>}
  </div>
}

export function Transfers(props:Actions){
  const {jobs,expanded,expand,clear}=props.queue
  if(!jobs.length)return null
  const count=(s:string)=>jobs.filter(j=>j.status===s).length
  const saved=count('Saved'),failed=count('Failed'),canceled=count('Canceled')
  return <section className="panel fmQueue" aria-label="Uploads">
    <div className="fmRow">
      <Button aria-expanded={expanded} onClick={()=>expand(!expanded)}>
        {saved===jobs.length&&<Check className="transferCheck" aria-hidden/>}{expanded?<ChevronDown/>:<ChevronRight/>}<strong>Uploads · {saved} of {jobs.length} saved</strong>
      </Button>
      <span role="status" className={failed||canceled?'needsReview':''}>{failed} failed · {canceled} canceled · {jobs.length-saved-failed-canceled} pending</span>
      {saved>0&&<Button onClick={clear}>Dismiss finished</Button>}
    </div>
    {saved<jobs.length&&<p>Stay in this view. Leaving clears the queue and interrupts transfers.</p>}
    {expanded&&<div className="transferBody">{jobs.map(j=><Transfer key={j.nonce} j={j} {...props}/>)}</div>}
  </section>
}
