const story = __STORY__;
const lime = "#c7f57b", lilac = "#d6c7ff", ink = "#eef4ec";
const clamp01 = (v) => Math.min(1, Math.max(0, v));
const smooth = (v) => { const t = clamp01(v); return t*t*(3-2*t); };
const move = (a,b,t) => a+(b-a)*t;
const TAU=Math.PI*2;

function label(ctx, value, x, y, size, color = ink, weight = 650) {
  ctx.font = weight+" "+size+"px Arial, sans-serif";
  ctx.fillStyle=color; ctx.fillText(value,x,y);
}
function stroke(ctx, color, width=1.5, alpha=1) {
  ctx.globalAlpha=alpha; ctx.strokeStyle=color; ctx.lineWidth=width;
  ctx.lineCap="round"; ctx.lineJoin="round"; ctx.stroke(); ctx.globalAlpha=1;
}
function round(ctx,x,y,w,h,r, color, alpha=1) {
  ctx.beginPath(); ctx.roundRect(x,y,w,h,r); ctx.globalAlpha=alpha;
  ctx.fillStyle=color; ctx.fill(); ctx.globalAlpha=1;
}
function polygon(ctx,x,y,r,n,angle=0) {
  ctx.beginPath();
  for(let i=0;i<n;i++) {
    const a=angle+i*TAU/n, px=x+Math.cos(a)*r, py=y+Math.sin(a)*r;
    if (i===0) ctx.moveTo(px,py); else ctx.lineTo(px,py);
  }
  ctx.closePath();
}
function prism(ctx,x,y,r,color,angle=0,alpha=1) {
  polygon(ctx,x,y,r,6,angle);
  ctx.globalAlpha=alpha; ctx.fillStyle=color; ctx.fill();
  polygon(ctx,x,y,r*.55,6,angle); ctx.fillStyle="#233529"; ctx.fill();
  polygon(ctx,x,y,r*.20,6,angle); ctx.fillStyle="#f6f9ee"; ctx.fill();
  ctx.globalAlpha=1;
  for(let i=0;i<6;i++) {
    const a=angle+i*TAU/6;
    ctx.beginPath(); ctx.moveTo(x+Math.cos(a)*r*.55,y+Math.sin(a)*r*.55);
    ctx.lineTo(x+Math.cos(a)*r,y+Math.sin(a)*r);
    stroke(ctx,"#15251f",2,alpha*.45);
  }
}
function line(ctx,pts,color,width=2,alpha=1) {
  ctx.beginPath(); ctx.moveTo(pts[0][0],pts[0][1]);
  for(const [x,y] of pts.slice(1))ctx.lineTo(x,y);
  stroke(ctx,color,width,alpha);
}
function backdrop(ctx, chapter) {
  ctx.fillStyle="#101812"; ctx.fillRect(0,0,1080,1080);
  const wash=ctx.createLinearGradient(44,245,1045,865);
  wash.addColorStop(0,"#20392b"); wash.addColorStop(.62,"#172722"); wash.addColorStop(1,"#2c263c");
  round(ctx,40,247,1000,588,38,wash);
  ctx.save(); ctx.clip();
  ctx.beginPath();
  for(let x=64;x<1040;x+=40){ctx.moveTo(x,247);ctx.lineTo(x,835);}
  for(let y=269;y<835;y+=40){ctx.moveTo(40,y);ctx.lineTo(1040,y);}
  stroke(ctx,"#b6ceb4",1,.13);
  line(ctx,[[540,247],[540,835]],"#b6ceb4",1,.18);
  line(ctx,[[40,540],[1040,540]],"#b6ceb4",1,.18);
  ctx.restore();
  ctx.beginPath();ctx.moveTo(78,72);
  ctx.bezierCurveTo(71,59,65,57,61,62);ctx.bezierCurveTo(53,69,58,85,66,85);ctx.bezierCurveTo(70,85,73,82,74,80);
  stroke(ctx,lime,5);
  ctx.beginPath();ctx.moveTo(78,72);
  ctx.bezierCurveTo(85,85,91,87,95,82);ctx.bezierCurveTo(103,75,98,59,90,59);ctx.bezierCurveTo(86,59,83,62,82,64);
  stroke(ctx,lilac,5);
  label(ctx,"dotagents",122,85,39,ink,700);
  ctx.textAlign="right";
  label(ctx, "0"+(chapter+1)+" / 05", 1023,84,35,"#b7c8b6",600);
  ctx.textAlign="left";
}
function memory(ctx,p) {
  const pull=smooth((p-.17)/.55);
  const reveal=smooth((p-.02)/.56);
  const x=move(318,650,pull), y=move(540,515,pull);
  for(let i=0;i<4;i++) {
    polygon(ctx,318,540,145+i*33,6,Math.PI/6+i*.08);
    stroke(ctx,i%2?lilac:lime,2.5,.22+reveal*.13);
  }
  line(ctx,[[318,540],[474,540],[530,515],[830,515]],lilac,3,.36);
  const height=move(45,124,pull);
  round(ctx,642,515-height/2,180,height,21,"#a390d3",.12+pull*.20);
  round(ctx,648,515-height/2+4,168,height-8,17,"#172822",1);
  prism(ctx,x,y,move(46,67,pull),lime,move(-.45,.52,pull));
  prism(ctx,move(334,753,pull),move(554,515,pull),move(23,31,pull),lilac,-.52,.95);
}
function orchestration(ctx,p) {
  const spread=smooth((p-.04)/.66);
  const cx=540,cy=535;
  for(let i=0;i<3;i++) {
    const a=(-Math.PI/2)+i*TAU/3+move(-.37,.04,spread);
    const radius=move(39,225,spread);
    const x=cx+Math.cos(a)*radius,y=cy+Math.sin(a)*radius*.74;
    const color=i===1?lilac:lime;
    ctx.beginPath(); ctx.moveTo(cx,cy);ctx.quadraticCurveTo(x,cy,x,y);
    stroke(ctx,color,4,spread*.6);
    polygon(ctx,x,y,69,6,a);stroke(ctx,color,2,.21+spread*.39);
    prism(ctx,x,y,move(24,50,spread),color,a);
  }
  polygon(ctx,cx,cy,101,6,.52);stroke(ctx,lime,2,.36);
  prism(ctx,cx,cy,58,lime,move(.05,.52,spread));
}
function planning(ctx,p) {
  const build=smooth((p-.06)/.65);
  const offsets=[-91,55,-57,44,-41,15,0];
  for(let i=0;i<offsets.length;i++) {
    const k=smooth(build*1.47-i*.076), x=187+i*115;
    const y=558+offsets[i]*(1-k);
    const color=i%2?lilac:lime;
    line(ctx,[[x,379],[x,685]],color,2,.16);
    round(ctx,x-50,y-28,100,56,13,color,.27+k*.6);
    round(ctx,x-41,y-20,82,40,9,"#233527",.91);
  }
  line(ctx,[[138,558],[942,558]],lilac,3,.38+build*.34);
  const x=move(150,915,build);
  prism(ctx,x,move(529,558,build),47,lime,.52);
  polygon(ctx,914,557,75,6,.52);stroke(ctx,lime,3,.14+build*.58);
}
function production(ctx,p) {
  const release=smooth((p-.10)/.66);
  for(let i=0;i<3;i++) {
    const x=move(540,220+i*320,release);
    const y=move(520,540,release);
    const color=i===1?lilac:lime;
    const radius=move(38,121,release);
    if(i===0) {
      ctx.beginPath();ctx.arc(x,y,radius,0,TAU);stroke(ctx,color,4,.28+release*.55);
      for(let j=0;j<6;j++) {
        const a=j*TAU/6 + release*.38;
        line(ctx,[[x+Math.cos(a)*radius*.41,y+Math.sin(a)*radius*.41],[x+Math.cos(a)*radius*.85,y+Math.sin(a)*radius*.85]],color,3,.56+release*.30);
      }
      prism(ctx,x,y,39,color,.52);
    } else if(i===1) {
      round(ctx,x-radius,y-radius*.72,radius*2,radius*1.44,23,color,.33+release*.45);
      round(ctx,x-radius+5,y-radius*.72+5,radius*2-10,radius*1.44-10,19,"#1e2c25");
      line(ctx,[[x-radius,y-radius*.33],[x+radius,y-radius*.33]],color,3,.60);
      prism(ctx,x,y+12,43,color,.52);
    } else {
      for(let j=0;j<3;j++) round(ctx,x-radius+j*18,y-radius*.57+j*23,radius*1.66,radius*.80,13,color,.22+j*.20);
      prism(ctx,x,y,38,color,-.52);
    }
  }
}
function verification(ctx,p) {
  const scan=smooth((p-.08)/.68);
  const center=540, cy=540;
  for(let i=0;i<7;i++){
    const a=i*TAU/7-Math.PI/2, r=195;
    const x=center+Math.cos(a)*r,y=cy+Math.sin(a)*r;
    const pass=smooth((scan-i*.115)/.17);
    ctx.beginPath();ctx.arc(x,y,34,0,TAU);stroke(ctx,lilac,2,.33);
    prism(ctx,x,y,move(15,30,pass),i%2?lilac:lime,a,move(.35,1,pass));
  }
  ctx.beginPath();ctx.arc(center,cy,195,0,TAU);stroke(ctx,lilac,3,.28);
  ctx.beginPath();ctx.arc(center,cy,195,-Math.PI/2,-Math.PI/2+TAU*scan);stroke(ctx,lime,6,.87);
  polygon(ctx,center,cy,102,6,.52);stroke(ctx,lime,2,.35+scan*.5);
  prism(ctx,center,cy,70,lime,move(-.1,.52,scan));
}
const art=[memory,orchestration,planning,production,verification];
const titles=["Remember the work","Organize the work","Plan before building","Make what’s needed","Verify what changed"];
window.SCENE_UPDATE=(scene,time)=>{
  const canvas=scene.firstElementChild, ctx=canvas.getContext("2d"), idx=Number(scene.dataset.chapter);
  const chapter=story.scenes[idx];
  const p=clamp01(time/story.durationPerScene);
  backdrop(ctx,idx);
  label(ctx,titles[idx],55,198,79,ink,700);
  art[idx](ctx,p);
  const progress=smooth((p-.57)/.09);
  const reverse=1-smooth((p-.49)/.08);
  ctx.globalAlpha=reverse;
  label(ctx,chapter.from,61,946,51,"#d9e5d7",620);
  ctx.globalAlpha=progress;
  label(ctx,chapter.to,61,946,51,idx%2?lilac:lime,700);
  ctx.globalAlpha=1;
  for(let i=0;i<5;i++) {
    round(ctx,61+193*i,997,174,8,4,"#a9bda3",.25);
    if(i<=idx) round(ctx,61+193*i,997,174*(i===idx?p:1),8,4,i%2?lilac:lime);
  }
};
