import {createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode} from 'react'

export type BrandInfo = {
  version?: string
  display_name:string,
  accent:string,
  accent_colors:{light:string, dark:string},
  logo:string|null,
}
export type CalendarInfo = {timezone:string, label:string}
type BusinessValue = {
  brand:BrandInfo,
  calendar:CalendarInfo,
  refreshBusiness:(saved?:CalendarInfo)=>Promise<void>,
}

const FALLBACK_BRAND:BrandInfo = {
  display_name:'Jasper IT Solutions',
  accent:'default',
  accent_colors:{light:'#155de0', dark:'#86b6ff'},
  logo:null,
}
const FALLBACK_CALENDAR:CalendarInfo = {timezone:'America/New_York', label:'Eastern time'}
const BusinessContext = createContext<BusinessValue>({
  brand:FALLBACK_BRAND,
  calendar:FALLBACK_CALENDAR,
  refreshBusiness:async()=>{},
})

async function fetchJson<T>(path:string):Promise<T|null> {
  try {
    const response = await fetch(path, {
      cache:'no-store',
      headers:{Accept:'application/json'},
      signal:AbortSignal.timeout(12000),
    })
    if(!response.ok) return null
    return await response.json() as T
  } catch {
    return null
  }
}

export function BusinessProvider({children}:{children:ReactNode}) {
  const [brand, setBrand] = useState<BrandInfo>(FALLBACK_BRAND)
  const [calendar, setCalendar] = useState<CalendarInfo>(FALLBACK_CALENDAR)

  const generation = useRef(0)
  const refreshBusiness = useCallback(async(saved?:CalendarInfo,publicOnly=false)=>{
    const request = ++generation.current
    if (saved) setCalendar(saved)
    else if (!publicOnly) {
      const current = await fetchJson<CalendarInfo>('/api/business/calendar')
      if (request !== generation.current) return
      if (current?.timezone && current.label) setCalendar(current)
    }
    const data = await fetchJson<BrandInfo>('/api/brand')
    if(request !== generation.current || !data || typeof data.display_name !== 'string') return
    const next:BrandInfo = {
      version:data.version,
      display_name:data.display_name || FALLBACK_BRAND.display_name,
      accent:typeof data.accent === 'string' ? data.accent : FALLBACK_BRAND.accent,
      accent_colors:{
        light:data.accent_colors?.light || FALLBACK_BRAND.accent_colors.light,
        dark:data.accent_colors?.dark || FALLBACK_BRAND.accent_colors.dark,
      },
      logo:typeof data.logo === 'string' && data.logo ? data.logo : null,
    }
    setBrand(next)
  }, [])

  useEffect(()=>{void refreshBusiness(undefined,true)},[refreshBusiness])

  return <BusinessContext.Provider value={{brand, calendar, refreshBusiness}}>{children}</BusinessContext.Provider>
}

export function useBusiness() {
  return useContext(BusinessContext)
}

export function useBusinessDate() {
  const {calendar} = useBusiness()
  return (value:string) => new Date(value).toLocaleString('en-US', {
    timeZone:calendar.timezone, timeZoneName:'short',
  })
}


export const Administrator = createContext(false)
export function useAdministrator() { return useContext(Administrator) }
