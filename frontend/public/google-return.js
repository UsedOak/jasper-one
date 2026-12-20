// Remove the authorization response before fetching any application data.
;(async () => {
  const params = new URLSearchParams(location.search)
  history.replaceState(null, '', '/oauth/google')
  const finish = (status) => location.replace('/admin/integrations?consent=' + status)
  if (!params.get('code') || !params.get('state')) return finish('cancelled')
  try {
    const session = await (await fetch('/api/session', { cache: 'no-store' })).json()
    if (!session.account?.administrator) return finish('expired')
    const response = await fetch('/api/admin/integrations', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': session.csrf },
      body: JSON.stringify({
        provider: 'gmail',
        action: 'callback',
        current: '',
        version: 0,
        reason: 'Google consent returned',
        settings: { code: params.get('code'), state: params.get('state') },
      }),
    })
    finish(response.ok && (await response.json()).verified ? 'complete' : 'failed')
  } catch {
    finish('failed')
  }
})()
