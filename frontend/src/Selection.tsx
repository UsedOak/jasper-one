import {useState,useEffect,type ComponentProps,type ReactNode} from 'react'
import {Building2,UserRound,Check} from 'lucide-react'
import {Button} from './Button'
import './selection.css'

export function Select(props:ComponentProps<'select'>){
  return <select {...props} className={'joSelect '+(props.className||'')}/>
}

type SearchProps<T>={compact?:boolean,label:string,hint:string,render:(item:T)=>ReactNode,
  search:(q:string,page:number,signal:AbortSignal)=>Promise<{count:number,items:T[]}>,
  selected:T|null,onSelect:(item:T|null)=>void}

export function RelationshipPicker<T extends {id:string}>({compact,label,hint,render,search,selected,onSelect}:SearchProps<T>){
  const [composing,compose]=useState(false)
  const [query,setQuery]=useState('')
  const [page,setPage]=useState(1)
  const [result,display]=useState<{count:number,items:T[]}>()
  const [failed,fail]=useState(false)
  const [attempt,retry]=useState(0)
  useEffect(()=>{
    if(composing||selected||(compact&&!query.trim()))return
    const controller=new AbortController()
    const {signal}=controller
    const timer=setTimeout(()=>{
      search(query.trim(),page,signal).then(value=>{if(!signal.aborted)display(value)})
        .catch(()=>{if(!signal.aborted)fail(true)})
    },180)
    return ()=>{clearTimeout(timer);controller.abort()}
  },[query,page,attempt,selected,search,composing])
  function reset(){display(undefined);fail(false)}
  if(selected)return <div className="joChoice">
    <div className="joResult" role="status"><Check/>{render(selected)}</div>
    <Button type="button" onClick={()=>{reset();onSelect(null)}}>Change selection</Button>
  </div>
  return <section className="joPicker">
    <label>{label}<input type="search" autoComplete="off" maxLength={180} value={query}
      onCompositionStart={()=>compose(true)} onCompositionEnd={()=>compose(false)} placeholder={hint} onKeyDown={e=>{if(e.key==='Enter')e.preventDefault()}}
      onChange={e=>{reset();setPage(1);setQuery(e.target.value)}}/></label>
    {compact&&!query.trim()?null:failed?<div role="alert">Search unavailable. <Button type="button" onClick={()=>{reset();retry(attempt+1)}}>Retry</Button></div>:
      <p role="status">{!result?'Searching…':result.count?result.count+' found · Choose a record':'No matches. Try a different name or reference.'}</p>}
    {result&&<><div className="joResults" key={page}>
      {result.items.map(item=><button className="joResult" key={item.id} type="button"
        onClick={()=>onSelect(item)}>{render(item)}</button>)}
    </div>
    {(page>1||result.count>24)&&<div className="fmRow">
      <Button type="button" disabled={page===1} onClick={()=>{reset();setPage(page-1)}}>Previous</Button>
      Page {page}<Button type="button" disabled={page*24>=result.count} onClick={()=>{reset();setPage(page+1)}}>Next</Button>
    </div>}</>}
  </section>
}

export type CustomerOption={id:string,name:string,number:string,status:string,kind:string,
  legal_name:string,photo?:string,email:string,phone:string}

function Portrait({item}:{item:CustomerOption}){
  const [failed,set]=useState(false)
  return <span className="avatar">{item.photo&&!failed?<img src={item.photo} alt="" onError={()=>set(true)}/>:
    item.kind==='Business'?<Building2/>:<UserRound/>}</span>
}
export function customerLabel(item:CustomerOption){
  return <><Portrait item={item}/><span><b>{item.name}</b>
    <small>{item.number} · {item.kind}</small>
    {item.legal_name&&item.legal_name!==item.name&&<small>{item.legal_name}</small>}
    <small>{item.email||item.phone}</small></span>
    <span className="joStatus" data-status={item.status}>{item.status}</span></>
}
export function customerSearch(csrf:string){
  return async(q:string,page:number,signal:AbortSignal)=>{
    const r=await fetch('/api/customers/search?page='+page,{method:'POST',signal,
      headers:{'X-CSRFToken':csrf,'Content-Type':'application/json'},body:JSON.stringify({q})})
    if(!r.ok)throw Error('Search failed')
    return r.json()
  }
}
