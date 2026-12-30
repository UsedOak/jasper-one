import {test} from '@playwright/test'
import assert from 'node:assert/strict'
import {collectFromDataTransfer} from '../src/files/collectUploadEntries.ts'

test('In-memory drops and nested folders share the file collector',async()=>{
  const pic=new File(['synthetic'],'Oak.png')
  const memory={kind:'file',getAsFile:()=>pic,webkitGetAsEntry:()=>({
    isFile:true,name:pic.name,file:(_,reject)=>reject(new Error('not a disk file'))
  })}
  assert.deepEqual((await collectFromDataTransfer({items:[memory],files:[pic]})).files,[{relativePath:pic.name,file:pic}])
  function folder(name,...batches){
    return {isDirectory:true,name,createReader(){
      const remaining=batches.slice()
      return {readEntries:ok=>ok(remaining.shift()||[])}
    }}
  }
  const nested=folder('Project',[folder('Empty')],[{isFile:true,name:'Thumbs.db'},{isFile:true,name:pic.name,file:ok=>ok(pic)}])
  const drop={items:[{kind:'file',getAsFile:()=>null,webkitGetAsEntry:()=>nested},memory],files:[pic]}
  const all=await collectFromDataTransfer(drop)
  assert.deepEqual(all.folders,['Project','Project/Empty'])
  assert.deepEqual(all.files.map(f=>f.relativePath),['Project/Oak.png','Oak.png'])
  const flat=await collectFromDataTransfer(drop,{includeFolders:false})
  assert.deepEqual(flat.skippedFolders,['Project'])
  assert.deepEqual(flat.files,[{relativePath:pic.name,file:pic}])
  await assert.rejects(collectFromDataTransfer({items:[{kind:'file',getAsFile:()=>null}],files:[]}))
})
