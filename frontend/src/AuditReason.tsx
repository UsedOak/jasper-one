import {useAdministrator} from './business'

export function AuditReason({multiline,substantive,optional,...props}: {
  multiline?:boolean
  optional?:boolean
  substantive?:boolean
  maxLength:number
  placeholder?:string
}) {
  const admin = useAdministrator()
  const Field = multiline ? 'textarea' : 'input'
  return <Field {...props} name="reason" required={substantive || (!optional && !admin)}
    placeholder={admin && !substantive ? 'Optional reason' : props.placeholder}/>
}
