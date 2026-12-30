import {Tile} from './Identity'
import {useState,type ReactNode} from 'react'
import {Ordering,useOrderItem} from './Ordering'
import {Button} from './Button'
import './dashboard.css'

export type WidgetKey = 'actions' | 'opportunities' | 'projects' | 'upcoming' | 'relationships' | 'activity'
export type DashboardWidget = {key: WidgetKey; label: string; visible: boolean}
export type Destination = {key: string; label: string; url: string}
export type DashboardPreference = {
  widgets: DashboardWidget[]
  density: 'comfortable' | 'compact'
  favorites: Destination[]
}

export const WIDGET_ORDER: WidgetKey[] = [
  'actions',
  'opportunities',
  'projects',
  'upcoming',
  'relationships',
  'activity',
]
const LOCKED: WidgetKey = 'actions'

export function storedDashboard(value: DashboardPreference) {
  return {
    widgets: value.widgets.map((w) => ({key: w.key, visible: w.visible})),
    density: value.density,
    favorites: value.favorites.map((f) => f.key),
  }
}

export function defaultDashboard(current: DashboardPreference): DashboardPreference {
  const labels = new Map(current.widgets.map((w) => [w.key, w.label]))
  return {
    widgets: WIDGET_ORDER.map((key) => ({key, label: labels.get(key) || key, visible: true})),
    density: 'comfortable',
    favorites: [],
  }
}

function Widget({item,children}:{item:DashboardWidget,children:ReactNode}){
  const {row,handle}=useOrderItem(item.key,item.label)
  return <li {...row}>{handle}{children}</li>
}

export function LayoutEditor({
  value,
  destinations,
  onChange,
}: {
  value: DashboardPreference
  destinations: Destination[]
  onChange: (next: DashboardPreference) => void
}) {
  const [undo,saveUndo]=useState<WidgetKey[]>()
  const [feedback,say]=useState('')
  const art:Partial<Record<WidgetKey,string>>={actions:'overview',opportunities:'opportunities',projects:'projects',relationships:'customers',activity:'notifications',upcoming:'workflows'}
  const equipment={label:'Equipment and warranty',of:'equipment'}
  const order=value.widgets.filter(w=>w.visible||w.key===LOCKED).flatMap(w=>{
    const row={label:w.label,of:art[w.key]||'overview'}
    if(w.key==='actions')return [row,{label:'Shortcuts',of:'work'}]
    return w.key==='activity'?[equipment,row]:[row]
  })
  if(!value.widgets.some(w=>w.key==='activity'&&w.visible))order.push(equipment)
  function move(index: number, offset: number) {
    const target = index + offset
    if (target < 0 || target >= value.widgets.length) return
    saveUndo(value.widgets.map(w=>w.key))
    const widgets = [...value.widgets]
    const [item] = widgets.splice(index, 1)
    widgets.splice(target, 0, item)
    say(item.label+', position '+(target+1)+' of '+widgets.length)
    onChange({...value, widgets})
  }
  function toggleWidget(key: WidgetKey, visible: boolean) {
    if (key === LOCKED) return
    onChange({
      ...value,
      widgets: value.widgets.map((w) => (w.key === key ? {...w, visible} : w)),
    })
  }
  function toggleFavorite(dest: Destination, checked: boolean) {
    const others = value.favorites.filter((f) => f.key !== dest.key)
    const favorites = checked
      ? value.favorites.length >= 8 && others.length === value.favorites.length
        ? value.favorites
        : [...others, dest]
      : others
    onChange({...value, favorites})
  }
  const chosen = new Set(value.favorites.map((f) => f.key))
  return (
    <div className="layoutEditor">
      <label>
        Dashboard density
        <select
          value={value.density}
          onChange={(e) =>
            onChange({...value, density: e.target.value as DashboardPreference['density']})
          }
        >
          <option value="comfortable">Comfortable</option>
          <option value="compact">Compact</option>
        </select>
        <small>Compact uses tighter spacing. Alerts and required actions stay visible.</small>
      </label>
      <fieldset>
        <legend>Overview widgets</legend>
        <p>
          Choose what appears on your Overview and the order. Required alerts and Action required
          always stay visible.
        </p>
        <div className="orderPreview"><strong>Draft order</strong>
          <div className="miniOrder">{order.map(({label,of})=><span key={label}><Tile size={24} of={of}/>{label}</span>)}</div>
          <span aria-live="polite">{feedback}</span>
          {undo&&<Button type="button" onClick={()=>{
            onChange({...value,widgets:undo.map(k=>value.widgets.find(w=>w.key===k)!)})
            say('Move undone')
            saveUndo(undefined)
          }}>Undo last move</Button>}
        </div>
        <Ordering items={value.widgets} move={(key,to)=>{
          const from=value.widgets.findIndex(w=>w.key===key)
          move(from,to-from)
        }}>
        <ol className="widgetOrder">
          {value.widgets.map((w, i) => (
            <Widget key={w.key} item={w}>
              <label className="tick">
                <input
                  type="checkbox"
                  checked={w.key === LOCKED || w.visible}
                  disabled={w.key === LOCKED}
                  onChange={(e) => toggleWidget(w.key, e.target.checked)}
                />
                Show {w.label}
                {w.key === LOCKED && (
                  <small>Required alerts and Action required always stay visible.</small>
                )}
              </label>
              <div className="orderButtons">
                <Button
                  type="button"
                  aria-label={`Move ${w.label} up`}
                  disabled={i === 0}
                  onClick={() => move(i, -1)}
                >
                  Move up
                </Button>
                <Button
                  type="button"
                  aria-label={`Move ${w.label} down`}
                  disabled={i === value.widgets.length - 1}
                  onClick={() => move(i, 1)}
                >
                  Move down
                </Button>
              </div>
            </Widget>
          ))}
        </ol>
        </Ordering>
      </fieldset>
      <fieldset>
        <legend>Favorites on Overview</legend>
        <p>Choose up to eight pages to show as shortcuts on Overview.</p>
        <div className="favoriteGrid">
          {destinations.map((dest) => {
            const active = chosen.has(dest.key)
            const full = value.favorites.length >= 8 && !active
            return (
              <label className="tick" key={dest.key}>
                <input
                  type="checkbox"
                  checked={active}
                  disabled={full}
                  onChange={(e) => toggleFavorite(dest, e.target.checked)}
                />
                Favorite {dest.label}
              </label>
            )
          })}
        </div>
        {value.favorites.length >= 8 && (
          <small>Eight favorites selected. Remove one before adding another.</small>
        )}
      </fieldset>
    </div>
  )
}
