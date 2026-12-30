import {useLayoutEffect,useRef,useState,type ReactNode} from 'react'
import {ChevronLeft,ChevronRight,Expand,X,ZoomIn,ZoomOut} from 'lucide-react'
import {useStill} from './Experience'

type Photo={photo:string,name:string}
export function Gallery({photos,photo,children}:{photos:Photo[],photo:string,children?:ReactNode}){
  const [current,show]=useState('')
  const [zoom,enlarge]=useState(false)
  const [failed,error]=useState(false)
  const modal=useRef<HTMLDialogElement>(null)
  const anim=useRef<Animation|null>(null)
  const trigger=useRef<HTMLButtonElement>(null)
  const start=useRef<number|null>(null)
  const still=useStill()
  const index=current?photos.findIndex(p=>p.photo===current):-1
  const item=photos[index]
  function move(delta:number){
    if(photos.length>1)show(photos[(index+delta+photos.length)%photos.length].photo)
  }
  useLayoutEffect(()=>{
    if(!item){if(current)show('');return}
    anim.current?.cancel()
    error(false);enlarge(false)
    const dialog=modal.current!
    if(!dialog.open){
      dialog.showModal()
      const rect=trigger.current!.getBoundingClientRect()
      if(!still&&dialog.animate&&!dialog.closest('[data-motion="gentle"]'))anim.current=dialog.animate([{opacity:.45,transform:'translate('+
        (rect.left+rect.width/2-innerWidth/2)+'px,'+(rect.top+rect.height/2-innerHeight/2)+'px) scale(.18)'},{opacity:1,transform:'none'}],
        {duration:270,easing:'cubic-bezier(.17,.85,.3,1)'})
    }
    return ()=>anim.current?.cancel()
  },[current,item?.photo,still])
  return <>
    <button className={children?'photoOpen':'photoExpand'} ref={trigger} data-gallery-source={photo} type="button" aria-label={'Enlarge '+photos.find(p=>p.photo===photo)?.name}
      onClick={()=>show(photo)}>{children||<Expand/>}</button>
    {item&&<dialog ref={modal} className="imageViewer" aria-label="Photo viewer" onKeyDown={e=>{
      if(e.key==='ArrowRight'||e.key==='ArrowLeft'){e.preventDefault();move(e.key==='ArrowRight'?1:-1)}
    }} onClose={()=>{
      show('')
      const targets=trigger.current?.closest('.fmGrid,.fmList,.projectGrid,.eqGallery,.quickPhotos')
      const source=Array.from(targets?.querySelectorAll<HTMLButtonElement>('[data-gallery-source]')||[])
        .find(el=>el.dataset.gallerySource===current)
      ;(source||trigger.current)?.focus({preventScroll:!source||source===trigger.current})
    }}>
      <div className="viewerBar">
        <button type="button" aria-label="Close viewer" onClick={()=>modal.current?.close()}><X/></button>
        <span aria-live="polite">{index+1} / {photos.length} · {item.name}</span>
        <button type="button" aria-label={zoom?'Zoom out':'Zoom in'} onClick={()=>enlarge(!zoom)}>{zoom?<ZoomOut/>:<ZoomIn/>}</button>
        {photos.length>1&&<>
          <button type="button" aria-label="Previous photo" onClick={()=>move(-1)}><ChevronLeft/></button>
          <button type="button" aria-label="Next photo" onClick={()=>move(1)}><ChevronRight/></button></>}
      </div>
      <div key={current} className={'viewerStage'+(zoom?' enlarged':'')}
        onTouchStart={e=>start.current=!zoom&&e.touches.length===1?e.touches[0].clientX:null}
        onTouchCancel={()=>start.current=null}
        onTouchEnd={e=>{
          if(start.current===null)return
          const dx=e.changedTouches[0].clientX-start.current
          if(Math.abs(dx)>55)move(dx>0?-1:1)
          start.current=null
        }}>
        {failed?<p role="alert">Preview unavailable. Close and refresh files to check access.</p>:
          <img src={current.replace(/\/thumb$/, '/preview?page=1')} alt={item.name} onError={()=>error(true)}/>}
      </div>
    </dialog>}
  </>
}
