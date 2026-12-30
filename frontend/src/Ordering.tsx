import type {ReactNode} from 'react'
import {DndContext,KeyboardSensor,PointerSensor,closestCenter,useSensor,useSensors,type Announcements} from '@dnd-kit/core'
import {SortableContext,sortableKeyboardCoordinates,useSortable,verticalListSortingStrategy} from '@dnd-kit/sortable'
import {CSS} from '@dnd-kit/utilities'
import {GripVertical} from 'lucide-react'
import {useStill} from './Experience'

type Item={key:string;label:string}
export function Ordering({items,move,children}:{
  items:Item[],move:(key:string,index:number)=>void,children:ReactNode
}){
  const keys=items.map(item=>item.key)
  const sensors=useSensors(
    useSensor(PointerSensor,{activationConstraint:{distance:8}}),
    useSensor(KeyboardSensor,{coordinateGetter:sortableKeyboardCoordinates,scrollBehavior:'auto'}),
  )
  function position(id:string,target:string){
    return items[keys.indexOf(id)]?.label+', position '+(keys.indexOf(target)+1)+' of '+keys.length
  }
  const announcements:Announcements={
    onDragStart:({active})=>'Picked up '+position(String(active.id),String(active.id)),
    onDragOver:({active,over})=>over?position(String(active.id),String(over.id)):undefined,
    onDragEnd:({over})=>over?'Dropped. Review the draft order.':'Move cancelled.',
    onDragCancel:()=> 'Move cancelled.',
  }
  return <DndContext sensors={sensors} collisionDetection={closestCenter} accessibility={{announcements,container:document.body}}
    autoScroll={{acceleration:6,threshold:{x:0,y:.12}}}
    onDragEnd={({active,over})=>{
      if(over&&active.id!==over.id)move(String(active.id),keys.indexOf(String(over.id)))
    }}>
    <SortableContext items={keys} strategy={verticalListSortingStrategy}>{children}</SortableContext>
  </DndContext>
}

export function useOrderItem(id:string,title:string){
  const still=useStill()
  const {attributes,listeners,setNodeRef,setActivatorNodeRef,transform,transition,isDragging,isOver}=useSortable({
    id,transition:still?null:{duration:255,easing:'cubic-bezier(.23,1.26,.36,1)'},
  })
  return {
    row:{ref:setNodeRef,style:{transform:CSS.Translate.toString(transform),transition:still?'none':transition},
      'data-moving':isDragging||undefined,'data-insertion':isOver&&!isDragging||undefined},
    handle:<button type="button" ref={setActivatorNodeRef} className="sortGrip dragHandle"
      {...attributes} {...listeners} aria-label={'Reorder '+title}><GripVertical aria-hidden/></button>
  }
}
