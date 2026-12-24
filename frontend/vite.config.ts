import tailwindcss from '@tailwindcss/vite'
import {createHash} from 'node:crypto'
import {readFileSync, readdirSync, statSync, writeFileSync} from 'node:fs'
import {join, resolve, sep} from 'node:path'
import {defineConfig, type Plugin} from 'vite'

function files(root: string, current = root): string[] {
  const result: string[] = []
  for (const name of readdirSync(current)) {
    const path = join(current, name)
    if (statSync(path).isDirectory()) result.push(...files(root, path))
    else result.push(path.slice(root.length + 1).split(sep).join('/'))
  }
  return result
}

function pwa(): Plugin {
  return {
    name: 'jasper-pwa',
    apply: 'build',
    closeBundle() {
      const dist = resolve(import.meta.dirname, 'dist')
      const precache = files(dist)
        .filter(path => path === 'index.html' || path === 'manifest.webmanifest'
          || path.startsWith('assets/') || path.startsWith('icons/'))
        .filter(path => path !== 'sw.js')
        .map(path => '/' + path)
        .sort()
      const index = readFileSync(join(dist, 'index.html'))
      const version = createHash('sha256')
        .update(index)
        .update(precache.join('\n'))
        .digest('hex')
        .slice(0, 16)
      const template = readFileSync(resolve(import.meta.dirname, 'sw.template.js'), 'utf8')
      writeFileSync(
        join(dist, 'sw.js'),
        template.replace('__VERSION__', version).replace('__PRECACHE__', JSON.stringify(precache)),
      )
    },
  }
}

export default defineConfig({plugins: [tailwindcss(), pwa()]})
