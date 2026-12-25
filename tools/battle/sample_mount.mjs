// Sample the supplied rig through the same forward-flight controller as the web game.
// GLTFLoader only needs the skeleton, animation and bind matrices. Python reads the paint.
import {readFileSync, writeFileSync, mkdirSync} from 'node:fs';
import * as T from 'three';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {RiggedDragon} from '../../src/dragon/rigged.js';
import {knightRig, weightKnight} from '../../src/dragon/knight.js';

const out = process.argv[2];
mkdirSync(out, {recursive:true});
async function geometry(file) {
  const raw = readFileSync('public/models/'+file);
  const size = raw.readUInt32LE(12);
  const doc = JSON.parse(raw.toString('utf8', 20, 20+size));
  for (const m of doc.meshes) for (const p of m.primitives) delete p.material;
  delete doc.images; delete doc.textures; delete doc.materials;
  raw.fill(32,20,20+size);
  raw.write(JSON.stringify(doc),20);
  return new GLTFLoader().parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),'');
}
const knight = knightRig();
const scan = await geometry('rider_knight.glb');
let piece = 0;
scan.scene.traverse(o=>{
  if (!o.isMesh) return;
  weightKnight(o.geometry,piece===1);
  for (const key of ['skinIndex','skinWeight'])
    writeFileSync(out+'/'+piece+key+'.bin',new Uint8Array(o.geometry.attributes[key].array.buffer));
  ++piece;
});
const {scene,animations} = await geometry('drogon_rig.glb');
const clips = Object.fromEntries(animations.map(a=>[a.name,a]));
const dragon = new RiggedDragon({scale:1}, {scene,clips});
let skeleton;
dragon.model.traverse(o=>{if(o.isSkinnedMesh) skeleton=o.skeleton;});
const bones = skeleton.bones;
const info = {names:bones.map(b=>b.name), parents:bones.map(b=>bones.indexOf(b.parent)),clips:{}};
info.rider = knight.bones.map((b,i)=>[b.name,b.parent?.name,knight.pivots[i].toArray()]);
const point = b=>b.getWorldPosition(new T.Vector3()).toArray().map(v=>+v.toFixed(3));
const aim = {flap:0,rate:.65,tuck:0,brake:0,landed:0,mouth:0,lookYaw:0,lookPitch:0,bank:0,yawRate:0,pitchRate:0,walk:0};
const step = (dt)=>{dragon.update(dt,aim); dragon.group.updateMatrixWorld(true);};
for(let i=0;i<90;i++)step(1/30);
// Bake both jaw states at exactly the same phases. The game blends between them
// independently of the dive and stroke so breathing fire never restarts the wings.
for (const mouth of [0,1]) {
  for (const [mode,flap,tuck] of [['Glide',0,0],['Fly',1,0],['Dive',0,.48]]) {
    const name = mouth ? (mode==='Glide'?'Breathe':mode+'Fire') : mode;
    const frames = 96; // 1.6 s at 60 Hz, plus a shared endpoint
    const data = new Float32Array((frames+1)*(bones.length+1)*16);
    const seated = new Float32Array((frames+1)*knight.bones.length*16);
    Object.assign(aim,{mouth,flap,tuck,lookPitch:-.05*mouth});
    Object.assign(dragon.pose,aim);
    dragon.flapping = flap===1;
    dragon.beatS=dragon.beatL=flap;
    for(let i=0;i<40;i++)step(1/30);
    for(let i=0;i<=frames;i++) {
      const u=i/frames, a=2*Math.PI*u;
      // The tail now travels with wing phase even while gliding.
      dragon.wph=u;
      dragon.pose.lookYaw=.031*Math.sin(a)* (1-mouth);
      dragon.pose.lookPitch=-.05*mouth+.021*Math.cos(a+.45);
      step(0);
      knight.pose(0,tuck ? 1.35 : .72,dragon.pose.lookYaw,dragon.pose.lookPitch,0,u,flap ? .91 : .23);
      knight.seat.updateMatrixWorld(true);
      knight.bones.forEach((b,j)=>b.matrixWorld.toArray(seated,16*(i*knight.bones.length+j)));
      const start=i*(bones.length+1);
      for (const [j,b] of bones.entries()) b.matrixWorld.toArray(data,16*(start+j));
      dragon.bones.saddle.matrixWorld.toArray(data,16*(start+bones.length));
      if(i===0)console.log(name, 'snout', point(dragon._b.snout), 'seat',point(dragon.bones.saddle));
    }
    info.clips[name]=frames+1;
    writeFileSync(out+'/'+name+'Rider.f32',new Uint8Array(seated.buffer));
    writeFileSync(out+'/'+name+'.f32',new Uint8Array(data.buffer));
  }
}
writeFileSync(out+'/rig.json',JSON.stringify(info));

