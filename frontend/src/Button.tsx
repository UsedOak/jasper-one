import {isValidElement, type ComponentProps, type ReactNode} from 'react'
import {Slot} from '@radix-ui/react-slot'
import {cva} from 'class-variance-authority'

const styles = cva('joButton inline-flex items-center justify-center gap-2 rounded-xl min-h-11 px-3 font-semibold', {
  variants: {
    variant: {primary:'bg-blue-600 text-white', ghost:'ghost', secondary:'secondary', destructive:'destructive', icon:'iconAction'},
    full:{true:'w-full'}
  },
  defaultVariants:{variant:'ghost'}
})

// Adapted from affectUI Spinner Clean. Its parent supplies the accessible name.
export function Spinner(){
  return <svg className="joSpinner" aria-hidden="true" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.8">
    <circle cx="8" cy="8" r="6" strokeOpacity=".22"/>
    <path d="M8 2a6 6 0 0 1 6 6" strokeLinecap="round"/>
  </svg>
}

export function Button({asChild,variant,className,full,pending,disabled,children,...props}: ComponentProps<'button'> & {
  asChild?:boolean, full?:boolean, pending?:boolean, variant?:'ghost'|'primary'|'secondary'|'destructive'|'icon'
}){
  const classes=styles({variant,full,className})
  if(asChild){
    // Remove the actual destination, including context menu and middle-click access.
    if(disabled||pending)return <span role="link" className={classes} aria-disabled="true"
      aria-label={props['aria-label']} aria-busy={pending||undefined}>
      {isValidElement<{children:ReactNode}>(children)?children.props.children:children}
    </span>
    return <Slot {...props} className={classes}>{children}</Slot>
  }
  return <button {...props} className={classes} disabled={disabled||pending}
    aria-busy={pending||props['aria-busy']}>
    {pending?<><span className="pendingLabel">{children}</span><Spinner/></>:children}
  </button>
}
