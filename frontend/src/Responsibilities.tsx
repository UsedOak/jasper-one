import {useState} from 'react'
import {Button} from './Button'
import {Check, X} from 'lucide-react'

export type Catalog=Record<string,Record<string,string>>
export type Duties={responsibilities?:string[],locations?:string[],provider?:string,affiliation?:string,other?:string,role?:string}
export type Place={id:string,name:string,address?:string,archived:boolean}
export function labels(groups:Catalog){
  return Object.assign({},...Object.values(groups)) as Record<string,string>
}
export function Locations({places,selected,change}:{places:Place[],selected:string[],change:(ids:string[])=>void}){
  const [q,find]=useState('')
  const options=places.filter(p=>!p.archived||selected.includes(p.id))
  if(!options.length)return null
  return <fieldset className="ciLocations"><legend>Locations</legend>
    <input type="search" aria-label="Filter locations" placeholder="Name or address" value={q} onChange={e=>find(e.target.value)}/>
    <div>{options.filter(p=>selected.includes(p.id)||[p.name,p.address].join(' ').toLowerCase().includes(q.toLowerCase())).map(p=>
      <label className="check" key={p.id}><input type="checkbox" checked={selected.includes(p.id)}
        onChange={e=>change(e.target.checked?[...selected,p.id]:selected.filter(k=>k!==p.id))}/>
        <span>{p.name}{p.archived?' · Archived':''}<small>{p.address}</small></span></label>)}</div>
    {!selected.length&&<small>Company-wide</small>}
  </fieldset>
}
export function Responsibilities({value,change,groups,places,error}:{value:Duties,change:(d:Duties)=>void,groups:Catalog,places:Place[],error?:string}){
  const titles=labels(groups)
  const duties=value.responsibilities||[]
  function toggle(k:string){
    const next=duties.includes(k)?duties.filter(x=>x!==k):[...duties,k]
    change({...value,responsibilities:next,other:next.includes('other')?value.other:undefined})
  }
  return <section className="ciDuties">
    <label>Responsibilities<select value="" onChange={e=>{if(e.target.value)toggle(e.target.value)}}>
      <option value="">Select responsibilities</option>
      {Object.entries(groups).map(([group,items])=><optgroup label={group} key={group}>
        {Object.entries(items).map(([k,title])=><option key={k} value={k} disabled={duties.includes(k)}>{title}</option>)}
      </optgroup>)}
    </select></label>
    <div className="ciChips">{duties.map(k=><Button type="button" key={k} onClick={()=>toggle(k)} aria-label={'Remove '+titles[k]}><Check/>{titles[k]}<X/></Button>)}</div>
    {duties.includes('other')&&<label>Describe other responsibility<input name="other" autoFocus required maxLength={100}
      value={value.other||''} onChange={e=>change({...value,other:e.target.value})}/>{error&&<span className="fieldError">{error}</span>}</label>}
    {value.role&&<small>Previous role · {value.role}</small>}
    <label>Affiliation<select value={value.affiliation} onChange={e=>change({...value,affiliation:e.target.value,provider:''})}>
      <option value="unspecified">Unspecified</option><option value="internal">Internal</option><option value="external">External provider</option>
    </select></label>
    {value.affiliation==='external'&&<label>Provider company<input maxLength={160} value={value.provider||''} onChange={e=>change({...value,provider:e.target.value})}/></label>}
    <Locations places={places} selected={value.locations||[]} change={locations=>change({...value,locations})}/>
  </section>
}
