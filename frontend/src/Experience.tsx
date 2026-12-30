import {createContext,useContext,useEffect,useState,useSyncExternalStore,type ReactNode} from 'react'
import {MotionConfig,motion,useReducedMotion} from 'motion/react'
import {Check,Clock3,Info,TriangleAlert} from 'lucide-react'

const preference=matchMedia('(prefers-reduced-motion: reduce)')
function listen(sync:()=>void){
  preference.addEventListener('change',sync)
  document.addEventListener('visibilitychange',sync)
  return ()=>{
    preference.removeEventListener('change',sync)
    document.removeEventListener('visibilitychange',sync)
  }
}
const MotionChoice=createContext('expressive')
export function useStill(){
  const choice=useContext(MotionChoice)
  const initial=useReducedMotion()
  return useSyncExternalStore(listen,()=>preference.matches||document.hidden||choice==='reduced',()=>!!initial)
}
export const settle={type:'spring',stiffness:480,damping:27,mass:.75} as const
const ease=[.2,.7,.2,1] as const
export function Experience({children,choice='expressive'}:{children:ReactNode,choice?:string}){
  return <MotionChoice.Provider value={choice}><Policy>{children}</Policy></MotionChoice.Provider>
}
function Policy({children}:{children:ReactNode}){
  const still=useStill()
  const motionLevel=useContext(MotionChoice)
  useEffect(()=>{
    document.documentElement.toggleAttribute('data-still',still)
    if(still)document.querySelectorAll('.app .track,.app .vista,.app .gem,.app .reveal').forEach(el=>el.getAnimations().forEach(a=>a.cancel()))
  },[still])
  return <MotionConfig reducedMotion={still?"always":"user"} transition={still?{duration:0}:motionLevel==='gentle'?{duration:.13,ease}:settle}>
    {children}
  </MotionConfig>
}
export function Indicator(){
  const still=useStill()
  return still?<span aria-hidden className="selectionLine"/>:
    <motion.span aria-hidden className="selectionLine" layoutId="selection" layout="position"/>
}

// affectUI Badge Clean with local tokens, wrapping text and a redundant glyph.
export function Status({tone,children}:{tone:'ready'|'waiting'|'attention'|'success'|'neutral',children:ReactNode}){
  const Icon=tone==='success'?Check:tone==='waiting'?Clock3:tone==='attention'?TriangleAlert:Info
  return <span data-tone={tone} className="experienceStatus"><Icon aria-hidden/>{children}</span>
}

// Magic UI circular progress, with the actual checklist total and no demo clock.
export function Checklist({items,previous,finish}:{finish?:boolean,items:{done?:unknown,name?:unknown}[],previous?:number}){
  const still=useStill()
  const count=items.filter(i=>i.done===true).length
  const next=items.find(i=>!i.done)
  const total=items.length
  const animate=!still&&previous!==undefined&&count!==previous
  const [from,setFrom]=useState(animate)
  const [burst,celebrate]=useState(finish&&!still)
  useEffect(()=>{
    if(still||!finish){celebrate(false);return}
    const id=setTimeout(()=>celebrate(false),680)
    return ()=>clearTimeout(id)
  },[finish,still])
  useEffect(()=>{
    if(!from)return
    let frame=requestAnimationFrame(()=>{frame=requestAnimationFrame(()=>setFrom(false))})
    return ()=>cancelAnimationFrame(frame)
  },[from])
  if(!total)return null
  const n=animate&&from?previous:count
  return <div className="checklistSummary">
    <span className={burst&&finish&&!still?'savedRing finish':'savedRing'}>
    <svg viewBox="0 0 48 48" fill="none" strokeWidth="4" aria-hidden="true">
      <circle cx="24" cy="24" r="21" stroke="var(--edge)"/>
      <circle cx="24" cy="24" r="21" stroke="currentColor" strokeLinecap="round"
        transform="rotate(-90 24 24)" pathLength="100" strokeDasharray="100"
        style={{strokeDashoffset:100-100*n/total,transition:animate?'stroke-dashoffset .2s var(--arrival)':'none'}}/>
      {!next&&<Check x="12" y="12" width="24" height="24"/>}
    </svg>
    {burst&&finish&&!still&&Array.from({length:12},(_,i)=><i key={i} style={{rotate:i*30+'deg'}}/>)}
    </span>
    <div><strong>Internal checklist</strong>
      <span className="sr-only">{count} of {total} complete</span>
      <span aria-hidden="true" className="checkCount">
        <b>{count}</b> of {total} complete
      </span>
      <p>{next?'Next · '+String(next.name||'Unnamed item'):'Checklist complete'}</p>
    </div>
  </div>
}

export function displayAccent(hex:string,dark:boolean){
  const fallback=dark?'#86b6ff':'#155de0'
  if(!/^#[0-9a-f]{6}$/i.test(hex))return fallback
  const [r,g,b]=hex.slice(1).match(/../g)!.map(s=>{
    const c=parseInt(s,16)/255
    return c<=.04045?c/12.92:((c+.055)/1.055)**2.4
  })
  const luminance=.2126*r+.7152*g+.0722*b
  // Compare against the more demanding selected surface in each theme.
  return (dark?luminance>=.32:luminance<=.15)?hex:fallback
}
