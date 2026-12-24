import {createContext, useCallback, useContext, useEffect, useState, type ReactNode} from 'react'

export type BrandInfo = {
  display_name:string,
  accent:string,
  accent_colors:{light:string, dark:string},
  logo:string|null,
}
export type CalendarInfo = {timezone:string, label:string}
type BusinessValue = {
  brand:BrandInfo,
  calendar:CalendarInfo,
  refreshBrand:()=>Promise<BrandInfo|null>,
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
  refreshBrand:async()=>null,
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

  const refreshBrand = useCallback(async()=>{
    const data = await fetchJson<BrandInfo>('/api/brand')
    if(!data || typeof data.display_name !== 'string') return null
    const next:BrandInfo = {
      display_name:data.display_name || FALLBACK_BRAND.display_name,
      accent:typeof data.accent === 'string' ? data.accent : FALLBACK_BRAND.accent,
      accent_colors:{
        light:data.accent_colors?.light || FALLBACK_BRAND.accent_colors.light,
        dark:data.accent_colors?.dark || FALLBACK_BRAND.accent_colors.dark,
      },
      logo:typeof data.logo === 'string' && data.logo ? data.logo : null,
    }
    setBrand(next)
    return next
  }, [])

  useEffect(()=>{
    void refreshBrand()
    let active = true
    void (async()=>{
      const data = await fetchJson<CalendarInfo>('/api/business/calendar')
      if(!active || !data) return
      if(typeof data.timezone === 'string' && typeof data.label === 'string') {
        setCalendar({timezone:data.timezone || FALLBACK_CALENDAR.timezone, label:data.label || FALLBACK_CALENDAR.label})
      }
    })()
    return ()=>{active = false}
  }, [refreshBrand])

  return <BusinessContext.Provider value={{brand, calendar, refreshBrand}}>{children}</BusinessContext.Provider>
}

export function useBusiness() {
  return useContext(BusinessContext)
}
