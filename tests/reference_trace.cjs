const SM5A=require('./reference_sm5a.cjs'),fs=require('fs');const c=new SM5A(fs.readFileSync(process.argv[2]));
let rnd=12345,h=2166136261>>>0;const H=x=>{h=Math.imul(h^(x&255),16777619)>>>0};const au=new Float32Array(2048),out=[];
for(let k=0;k<16*600;k++){rnd=(Math.imul(rnd,1103515245)+12345)>>>0;c.keys=(rnd>>>28)<9?1<<(rnd>>>16&7):0;if(k===8000)c.reset();
c.run(2048,au);for(const a of au)H(a>0?1:0);for(const a of c.ram)H(a);for(const a of c.segments)H(a);H(c.pc);H(c.acc);H(c.div);out.push(h.toString(16).padStart(8,'0'));}
console.log(out.join('\n'));
