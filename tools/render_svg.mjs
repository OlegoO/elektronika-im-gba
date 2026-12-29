// Renders every LCD segment (<title>group.bit.common</title>) of a MAME-style SVG into its own
// 8-bit coverage plane. usage: node render_svg.mjs in.svg out.bin width height x y w h
// (x,y,w,h: where the SVG viewBox lands on the width*height canvas, in pixels)
import {Resvg} from '@resvg/resvg-js'; import fs from 'fs'; import zlib from 'zlib';
const [,,inp,out,W,H,X,Y,w,h]=process.argv; const N=v=>+v;
let src=fs.readFileSync(inp,'utf8');
const vb=src.match(/viewBox="([^"]+)"/)[1].split(/[\s,]+/).map(Number);
// split into segment elements: find every <title>a.b.c</title> and its parent element
const segs={}; const stack=[]; const re=/<!--[\s\S]*?-->|<\?[\s\S]*?\?>|<(\/?)([\w:]+)((?:"[^"]*"|'[^']*'|[^>"'])*?)(\/?)>|([^<]+)/g; let m;
const spans={};
while((m=re.exec(src))){ if(!m[2]) { const t=(m[5]||'').trim(); const top=stack[stack.length-1];
    if(top&&top.n==='title'&&/^\d+\.\d+\.\d+$/.test(t)) stack[stack.length-2].seg=t; continue; }
  if(m[1]){ const e=stack.pop(); if(e.seg) spans[e.seg]={start:e.s,end:re.lastIndex,anc:stack.filter(a=>a.n==='g').map(a=>(a.a.match(/\btransform="[^"]*"/)||[''])[0])}; }
  else if(!m[4]) stack.push({n:m[2],a:m[3],s:m.index}); }
const ns='xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="i" xmlns:sodipodi="s" xmlns:rdf="r" xmlns:cc="c" xmlns:dc="d" xmlns:svg="v"';
const buf=Buffer.alloc(72*W*H); let n=0;
for(const [k,s] of Object.entries(spans)){ const [g,b,c]=k.split('.').map(Number);
  let body=src.slice(s.start,s.end).replace(/<title[\s\S]*?<\/title>/g,'').replace(/<desc[\s\S]*?<\/desc>/g,'');
  for(const t of s.anc.reverse()) body=`<g ${t}>${body}</g>`;
  const svg=`<svg ${ns} width="${W}" height="${H}" viewBox="0 0 ${W} ${H}"><g transform="translate(${X} ${Y}) scale(${w/vb[2]} ${h/vb[3]}) translate(${-vb[0]} ${-vb[1]})">${body}</g></svg>`;
  const p=new Resvg(svg,{font:{loadSystemFonts:false}}).render().pixels; const o=(g*8+b*2+c)*W*H;
  for(let i=0;i<W*H;i++) buf[o+i]=p[i*4+3]; n++; }
fs.writeFileSync(out+'.tmp'+process.pid,zlib.gzipSync(buf,{level:3})); fs.renameSync(out+'.tmp'+process.pid,out); console.log(`${n} segments`);
