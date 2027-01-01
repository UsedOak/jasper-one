import {createContext,useContext,useLayoutEffect,useRef,useState,useId,type CSSProperties} from 'react'
import {Users,Target,FolderKanban,Wrench,Folder,Globe,Server,ChartColumn,NotebookText,Workflow,KeyRound,Mail,Inbox,ShieldCheck,LayoutDashboard,Search,BriefcaseBusiness,type LucideIcon} from 'lucide-react'
import {useStill} from './Experience'

type Scene='ridge'|'sea'|'city'
function identity(label:string,icon:LucideIcon,light:string,depth:string,art:Scene='city'){
  return {label,icon,art,style:{'--shine':light,'--depth':depth,
    '--tint':'color-mix(in srgb,'+light+' 14%,var(--surface))',
    '--strong':'color-mix(in srgb,'+depth+' 20%,var(--ink))'} as CSSProperties}
}
export const identities={
  overview:identity('Overview',LayoutDashboard,'#489BFF','#234ADC','sea'),
  customers:identity('Customers',Users,'#28CDBF','#007F92','sea'),
  opportunities:identity('Opportunities',Target,'#FFD56A','#AB6504','sea'),
  projects:identity('Projects',FolderKanban,'#AD89FF','#6930DE','ridge'),
  correspondence:identity('Correspondence',Mail,'#549CFF','#4240CA','sea'),
  service:identity('Service',Wrench,'#FF996B','#E13E6B'),
  files:identity('Files',Folder,'#FFBD47','#F3750F'),
  websites:identity('Websites',Globe,'#36CAFA','#1463DE','sea'),
  equipment:identity('Equipment',Server,'#97A8C3','#455278'),
  reports:identity('Reports',ChartColumn,'#F381BD','#B53695'),
  forms:identity('Forms',NotebookText,'#81A1FF','#414DCC'),
  workflows:identity('Workflows',Workflow,'#987BFF','#4933AE'),
  vault:identity('Vault',KeyRound,'#68728D','#25283E'),
  notifications:identity('Inbox',Inbox,'#69A6FF','#3853C6'),
  admin:identity('Administration',ShieldCheck,'#8195B0','#374764'),
  search:identity('Search',Search,'#63afff','#2055da'),
  work:identity('Work',BriefcaseBusiness,'#9084ff','#4339dd','ridge'),
}
const aliases:Record<string,keyof typeof identities>={
  business:'workflows',system:'admin',profile:'admin','business-settings':'admin',customer:'customers',
  contacts:'customers',locations:'customers',project:'projects',website:'websites',opportunity:'opportunities',
  'service orders':'service',asset:'equipment',assets:'equipment',finance:'reports',inbox:'notifications',file:'files'
}
export function moduleFor(path:string){
  const clean=path.toLowerCase().split(/[?#]/)[0]
  const key=clean.replace(/^\//,'').split('/')[0]
  if(clean.startsWith('/business/settings'))return identities.admin
  if(clean.startsWith('/projects/websites'))return identities.websites
  return identities[Object.hasOwn(aliases,key)?aliases[key]:Object.hasOwn(identities,key)?key as keyof typeof identities:'overview']
}
export function Tile({of,size=35}:{of:string,size?:number}){
  const {icon:Icon,style}=moduleFor(of)
  return <span aria-hidden className="gem" style={{...style,'--face':size+'px'} as CSSProperties}><Icon strokeWidth={2.15}/></span>
}
export type Origin={seed:string,rect:DOMRect,progress?:DOMRect,at:number}
export const Travel=createContext<{current:Origin|null}>({current:null})
export function Cover({scene='ridge',seed='',travel=false,pending=false}:{scene?:Scene,seed?:string,travel?:boolean,pending?:boolean}){
  const id=useId().replace(/[^a-z0-9]/gi,'')
  const still=useStill()
  const ref=useRef<HTMLDivElement>(null)
  const journey=useContext(Travel)
  const [placeholder,preview]=useState('')
  useLayoutEffect(()=>{
    const el=ref.current!
    const from=journey.current
    if(!travel)return
    if(still||el.closest('[data-motion="gentle"]')){journey.current=null;return}
    journey.current=null
    // Carry only artwork and geometry while the authorized detail is loading.
    const key=seed||(pending&&from?from.seed:'')
    if(pending&&!seed&&key)preview(key)
    const progress=()=>el.parentElement?.querySelector<HTMLElement>('.miniRing, .savedRing')
    const animations:Animation[]=[]
    function arrive(target:HTMLElement,old:DOMRect){
      const r=target.getBoundingClientRect()
      if(!r.width||!r.height||r.bottom<=0||r.top>=innerHeight||!target.animate)return
      const transform='translate('+(old.x-r.x)+'px,'+(old.y-r.y)+'px) scale('+old.width/r.width+','+old.height/r.height+')'
      animations.push(target.animate([{transformOrigin:'top left',transform},{transformOrigin:'top left',transform:'none'}],
        {duration:390,easing:'cubic-bezier(.18,.78,.22,1)'}))
    }
    if(from?.seed===key&&performance.now()-from.at<650&&from.rect.bottom>0&&from.rect.top<innerHeight){
      arrive(el,from.rect)
      const ring=progress()
      if(ring&&from.progress&&ring.animate){
        // Keep progress within the summary so it never obscures the title in flight.
        const offset=Math.min(16,Math.max(-16,from.progress.top-ring.getBoundingClientRect().top))
        animations.push(ring.animate([{transform:'translateY('+offset+'px) scale(.85)',opacity:.5},
          {transform:'none',opacity:1}],{duration:300,easing:'cubic-bezier(.2,.8,.35,1.4)'}))
      }
    }
    const stop=()=>animations.forEach(a=>a.cancel())
    const events=['pointerdown','keydown','wheel','touchmove','resize','scroll']
    for(const event of events)window.addEventListener(event,stop)
    return ()=>{
      const rect=el.getBoundingClientRect()
      stop()
      for(const event of events)window.removeEventListener(event,stop)
      journey.current=key?{seed:key,rect,progress:pending?from?.progress:progress()?.getBoundingClientRect(),at:performance.now()}:null
    }
  },[travel,seed,still,journey,pending])
  const sea=scene==='sea',city=scene==='city'
  const variant=Array.from(seed||placeholder).reduce((n,c)=>n+c.charCodeAt(0),0)%33
  const sky=sea?['#0760ce','#51d8fc','#ffd185']:city?['#24276b','#476ee7','#61edd8']:['#5135bd','#ce70cd','#ffa075']
  return <div ref={ref} className={'vista '+scene} aria-hidden>
    <svg viewBox="0 0 420 182" preserveAspectRatio="xMidYMid slice" focusable="false">
      <defs>
        <linearGradient id={id+'s'} x2="0" y2="1">{sky.map((color,i)=><stop key={color} offset={i*.34} stopColor={color}/>)}</linearGradient>
        <radialGradient id={id+'g'}><stop stopColor="#fff9ae"/><stop offset="1" stopColor="#ffce94" stopOpacity="0"/></radialGradient>
        <linearGradient id={id+'w'} x2=".1" y2="1"><stop stopColor="#ffefad"/><stop offset="1" stopColor={sea?'#00acca':'#ee8fd4'}/></linearGradient>
      </defs>
      <rect width="420" height="182" fill={'url(#'+id+'s)'}/>
      <g transform={'translate('+variant+' 0)'}>
        <circle cx="231" cy="89" r="108" fill={'url(#'+id+'g)'}/>
        <circle cx="231" cy="83" r="25" fill="#fff9c8"/>
      </g>
      <path d="M6 52l153 9H42m220-24 142-6-70 6m-175 42 93 3h-46" fill="white" opacity=".4"/>
      <path d="M154 42q5 0 7 5 2-7 9-7m8 14q3 0 5 3 2-4 7-4m-60-2q4 0 6 4 2-5 7-5" stroke="#503663" strokeWidth="1.7" fill="none"/>
      {city?<g>
        {Array.from({length:24},(_,i)=>{
          const y=44+(i*37+variant)%75
          return <g key={i}><path d={'M'+i*18+' '+y+'l12 -7 7 4v151h-19Z'} fill={i%2?'#3746ab':'#213887'}/>
            <path stroke="#8ddafa" strokeDasharray="4 6" strokeWidth="5" d={'M'+(i*18+7)+' '+(y+5)+'V180'}/></g>
        })}
        <path d="M0 123L80 91 199 153 312 95 420 135V182H0" fill="#19194f"/>
        <path d="M0 147L86 113 211 151 315 54 420 94M86 113L175 85 316 134 420 94" fill="none" stroke="#8dfffa" strokeWidth="2"/>
        {[[86,113],[211,151],[315,54],[175,85],[316,134]].map(([x,y])=><circle key={x} cx={x} cy={y} r="6" fill="white" stroke="#13cebf" strokeWidth="3"/>)}
      </g>:sea?<g>
        <path d="M0 108L80 72 139 101 187 87 257 113 367 66 420 90V132H0" fill="#487bba"/>
        <path d="M0 111H420V182H0" fill={'url(#'+id+'w)'}/>
        <path d="M0 117h197l-129 8 164 11L0 152m420-38H295l49 9-113 10 189 41" fill="#218dcc"/>
        <path d="M0 65l55 50 48 9 63 58H0m420-83-41 5-27 48-73 30h141" fill="#064978"/>
        <path d="M190 114h98l-66 6 58 3-86 10 51-9-47-5" fill="#fff8c4"/>
        <path fill="white" d="M295 143h-34l34-36zm4 0v-24l15 24z"/><path fill="#143964" d="M254 146h65l-13 7h-40z"/>
      </g>:<g>
        <path fill="#bd649d" d="M0 103L72 65 113 86 135 77 193 96 212 92 255 115 350 52 420 94V182H0"/>
        <path fill="#8b51a3" d="M0 49L85 95 125 88 221 122 335 82 358 93 420 64V182H0"/>
        <path fill="#5e4097" d="M0 80Q69 78 128 116L211 141 298 114 420 76V182H0"/>
        <path fill={'url(#'+id+'w)'} d="M86 119H336L180 148 289 182H119L229 138Z"/>
        <path fill="#fff4bc" d="M185 120h97l-57 5 26 2-24 6 7-6z"/>
        <path fill="#423686" d="M0 76L103 124 215 144 122 182H0M420 65L312 126 210 148 305 182H420"/>
        {Array.from({length:75},(_,i)=>{
          const x=i*83%425,k=Math.abs(x-208)/210
          if(k<.24)return null
          return <path key={i} transform={'translate('+x+' '+(159-k*k*57+i%9)+') scale('+(.22+k*(i%9)/7)+')'} fill={i%3?'#272255':'#372c71'} d="M0-36l-6 15h3l-6 10h4L-12 0h24L5-11h4L3-21h3z"/>
        })}
        <path fill="#23204f" d="M0 96L87 145 184 158 118 182H0M420 98L340 141 242 158 292 182H420"/>
      </g>}
    </svg>
  </div>
}
