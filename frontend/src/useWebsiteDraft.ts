import {useLayoutEffect,useRef} from 'react'

// Keep drafts in memory only. Never put form contents into history or storage.
export function useWebsiteDraft(active:boolean, finance=false) {
  const approved=useRef(false)
  useLayoutEffect(()=>{
    approved.current=false
    if(!active)return
    const message=finance?'Discard changes?':'Discard unsaved website changes?'
    const index=history.state?.idx
    let restoring=false
    // Capture before the router unmounts the editor. A cancelled swipe restores
    // the original history entry without persisting any form values.
    const pop=(event:PopStateEvent)=>{
      if(approved.current){approved.current=false;return}
      if(restoring){restoring=false;event.stopImmediatePropagation();return}
      const delta=index-event.state?.idx
      if(delta && !window.confirm(message)){
        event.stopImmediatePropagation()
        restoring=true
        history.go(delta)
      }
    }
    const unload = (event:BeforeUnloadEvent)=>{
      event.preventDefault()
      event.returnValue = true
    }
    const leave = (event:MouseEvent)=>{
      if(!finance&&!document.querySelector("form[data-website-draft]"))return
      if(event.metaKey||event.ctrlKey||event.shiftKey||event.button!==0)return
      const target = event.target instanceof Element && event.target.closest(finance?'a[href],[role=tab],.tabs button,[data-exit-website-form]':'a[href], [data-exit-website-form]')
      if(!target||target.getAttribute('target')==='_blank')return
      if(!window.confirm(message)){
        event.preventDefault()
        event.stopPropagation()
      }else approved.current=true
    }
    window.addEventListener('popstate',pop,true)
    window.addEventListener('beforeunload',unload)
    document.addEventListener('click',leave,true)
    return ()=>{
      window.removeEventListener('popstate',pop,true)
      window.removeEventListener('beforeunload',unload)
      document.removeEventListener('click',leave,true)
    }
  },[active,finance])
  return ()=>{approved.current=true}
}
