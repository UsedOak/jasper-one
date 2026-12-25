import {defineConfig} from '@playwright/test'

// Chromium needs this flag to fetch the service worker script from the
// self-signed development certificate. WebKit rejects the Chromium-only flag.
const webkit = process.env.JASPER_TEST_BROWSER === 'webkit'
  || process.argv.some(arg => arg === 'webkit' || arg.endsWith('=webkit'))

export default defineConfig({
  use: {
    launchOptions: webkit ? {} : {args: ['--ignore-certificate-errors']},
    // Existing browser tests mock API routes; keep them off the app service worker.
    // field.spec.ts explicitly allows service workers for the PWA checks.
    serviceWorkers: 'block',
  },
})
