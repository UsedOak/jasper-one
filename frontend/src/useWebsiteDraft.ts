import {useLayoutEffect} from 'react'

// Keep drafts in memory only. Never put form contents into history or storage.
export function useWebsiteDraft(active:boolean) {
  useLayoutEffect(()=>{
    if(!active)return
    const unload = (event:BeforeUnloadEvent)=>{
      event.preventDefault()
      event.returnValue = true
    }
    const leave = (event:MouseEvent)=>{
      if(!document.querySelector("form[data-website-draft]"))return
      if(event.metaKey||event.ctrlKey||event.shiftKey||event.button!==0)return
      const target = event.target instanceof Element && event.target.closest('a[href], [data-exit-website-form]')
      if(target&&target.getAttribute('target')!=='_blank'&&!window.confirm('Discard unsaved website changes?')){
        event.preventDefault()
        event.stopPropagation()
      }
    }
    window.addEventListener('beforeunload',unload)
    document.addEventListener('click',leave,true)
    return ()=>{
      window.removeEventListener('beforeunload',unload)
      document.removeEventListener('click',leave,true)
    }
  },[active])
}
