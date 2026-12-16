// Validate locally. Keep the original spelling, path, query and fragment.
export function normalizeWebsite(raw:string):string|null {
  const text=raw.trim()
  if(!text)return ''
  if(/[\s\\<>"\x00-\x1f\x7f]|%(?![a-f\d]{2})/i.test(text))return null
  const value=/^https?:\/\//i.test(text)?text:'https://'+text
  const authority=value.split('://',2)[1]?.split(/[/?#]/,1)[0]
  if(!authority||/[@%]|:$/.test(authority)||value.length>200)return null
  try {
    const url=new URL(value)
    if(url.port==='0')return null
    if(!url.hostname.startsWith('[')){
      const host=url.hostname.replace(/\.$/,'')
      const labels=host.split('.')
      if(labels.length<2||host.length>253||labels.some(l=>!/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/i.test(l)))return null
      if(/^\d+\.\d+\.\d+\.\d+$/.test(host)){
        if(authority.split(':')[0]!==host)return null
      }else if(!/^(?:[a-z]{2,63}|xn--[a-z0-9-]+)$/i.test(labels.at(-1)!))return null
    }
    return value
  } catch {return null}
}
