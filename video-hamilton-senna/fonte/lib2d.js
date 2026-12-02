/* ---------- personagens ---------- */
// boneco: cabeça grande, tronco arredondado, membros de traço. (x,y) = pés.
function P(o){const s=o.s||1, skin=o.skin||'#8d5a3b', suit=o.suit||'#222', f=o.flip?-1:1, t=o.t||0;
  const bob=(o.bob||0)*Math.sin(t*6), sh=o.shake?Math.sin(t*47)*5:0;
  const aL=o.aL??20, aR=o.aR??20;                   // ângulo dos braços (graus; 180 = para cima)
  const arm=(sx,a,side)=>{const r=a*Math.PI/180, ex=sx+side*Math.sin(r)*105, ey=-250+Math.cos(r)*105;return `<path d="M${sx} -250 L${ex} ${ey}" stroke="#111" stroke-width="11" stroke-linecap="round"/><circle cx="${ex}" cy="${ey}" r="13" fill="${o.gloves||skin}" stroke="#111" stroke-width="4"/>`};
  let hair='';
  if(o.hair==='kid') hair=`<path d="M-78 -415 Q-80 -500 0 -500 Q80 -500 78 -415 Q40 -455 0 -452 Q-40 -455 -78 -415Z" fill="#1b1310"/>`;
  if(o.hair==='braids') hair=`<path d="M-80 -410 Q-84 -505 0 -505 Q84 -505 80 -410 Q40 -458 0 -455 Q-40 -458 -80 -410Z" fill="#1b1310"/>`+[-74,-58,58,74].map((bx,i)=>`<path d="M${bx} -420 q${bx<0?-10:10} 60 ${bx<0?-4:4} 120" stroke="#1b1310" stroke-width="15" stroke-linecap="round" fill="none"/>`).join('')+`<path d="M-30 -340 Q0 -322 30 -340 Q26 -312 0 -308 Q-26 -312 -30 -340Z" fill="#1b1310" opacity=".85"/>`;
  if(o.hair==='dad') hair=`<path d="M-76 -420 Q-78 -492 0 -494 Q78 -492 76 -420 Q40 -448 0 -446 Q-40 -448 -76 -420Z" fill="#1b1310"/><path d="M-26 -352 Q0 -362 26 -352" stroke="#1b1310" stroke-width="9" fill="none" stroke-linecap="round"/>`;
  if(o.hair==='grey') hair=`<path d="M-78 -405 Q-84 -498 0 -498 Q84 -498 78 -405 Q60 -450 0 -458 Q-60 -450 -78 -405Z" fill="#c9ccd1"/>`;
  if(o.hair==='brown') hair=`<path d="M-80 -400 Q-88 -505 0 -505 Q88 -505 80 -400 Q62 -452 0 -458 Q-62 -452 -80 -400Z" fill="#4a2f1d"/>`;
  const m=o.mood||'ok'; let face='';
  const ey=-405;
  if(m==='sad'||m==='cry') face=`<path d="M-46 ${ey-12} L-18 ${ey-24}" stroke="#111" stroke-width="7" stroke-linecap="round"/><path d="M46 ${ey-12} L18 ${ey-24}" stroke="#111" stroke-width="7" stroke-linecap="round"/><ellipse cx="-30" cy="${ey+6}" rx="8" ry="10" fill="#111"/><ellipse cx="30" cy="${ey+6}" rx="8" ry="10" fill="#111"/><path d="M-22 -348 Q0 -364 22 -348" stroke="#111" stroke-width="7" fill="none" stroke-linecap="round"/>`;
  else if(m==='det') face=`<path d="M-46 ${ey-14} L-16 ${ey-4}" stroke="#111" stroke-width="8" stroke-linecap="round"/><path d="M46 ${ey-14} L16 ${ey-4}" stroke="#111" stroke-width="8" stroke-linecap="round"/><ellipse cx="-30" cy="${ey+10}" rx="8" ry="7" fill="#111"/><ellipse cx="30" cy="${ey+10}" rx="8" ry="7" fill="#111"/><path d="M-18 -352 L18 -352" stroke="#111" stroke-width="7" stroke-linecap="round"/>`;
  else if(m==='happy') face=`<path d="M-42 ${ey+4} Q-30 ${ey-12} -18 ${ey+4}" stroke="#111" stroke-width="7" fill="none" stroke-linecap="round"/><path d="M42 ${ey+4} Q30 ${ey-12} 18 ${ey+4}" stroke="#111" stroke-width="7" fill="none" stroke-linecap="round"/><path d="M-28 -362 Q0 -328 28 -362Z" fill="#111"/>`;
  else if(m==='wow') face=`<circle cx="-30" cy="${ey}" r="13" fill="#fff" stroke="#111" stroke-width="5"/><circle cx="30" cy="${ey}" r="13" fill="#fff" stroke="#111" stroke-width="5"/><circle cx="-30" cy="${ey}" r="5" fill="#111"/><circle cx="30" cy="${ey}" r="5" fill="#111"/><ellipse cx="0" cy="-352" rx="11" ry="14" fill="#111"/>`;
  else face=`<ellipse cx="-30" cy="${ey}" rx="8" ry="10" fill="#111"/><ellipse cx="30" cy="${ey}" rx="8" ry="10" fill="#111"/><path d="M-20 -356 Q0 -344 20 -356" stroke="#111" stroke-width="7" fill="none" stroke-linecap="round"/>`;
  if(o.back){face='';hair=`<ellipse cx="0" cy="-415" rx="86" ry="84" fill="#1b1310"/>`}
  let tears='';
  if(m==='cry'){for(const sx of[-30,30]){const k=((t*1.3+(sx>0?.5:0))%1);tears+=`<path d="M${sx} ${ey+18+k*80} q-9 16 0 22 q9 -6 0 -22Z" fill="#6ec6ff" opacity="${1-k*.6}"/>`}}
  const stripe=o.stripe?`<rect x="-52" y="-262" width="104" height="26" fill="${o.stripe}"/>`:'';
  const extra=o.tie?`<path d="M-20 -276 L0 -262 L-20 -248Z M20 -276 L0 -262 L20 -248Z" fill="#111"/><rect x="-10" y="-285" width="20" height="150" fill="#fff" opacity=".9"/>`:'';
  const helmet=o.helmet?`<g transform="translate(0,-10)">${H(0,-415,1.16,o.helmet)}</g>`:'';
  return `<g transform="translate(${o.x+sh},${o.y+bob}) scale(${s*f},${s})" opacity="${o.op??1}">
  <ellipse cx="0" cy="4" rx="90" ry="14" fill="#000" opacity=".25"/>
  <path d="M-24 -135 L-30 0 M24 -135 L30 0" stroke="#111" stroke-width="12" stroke-linecap="round"/>
  <path d="M-46 0 h30 M16 0 h30" stroke="#111" stroke-width="14" stroke-linecap="round"/>
  ${arm(-48,aL,-1)}
  <rect x="-54" y="-290" width="108" height="168" rx="44" fill="${suit}" stroke="#111" stroke-width="5"/>${stripe}${extra}
  ${arm(48,aR,1)}
  <ellipse cx="0" cy="-405" rx="84" ry="92" fill="${skin}" stroke="#111" stroke-width="5"/>${hair}${face}${tears}${helmet}</g>`}
// capacete (c:'y' amarelo com faixas verde/azul; outras cores sólidas)
function H(x,y,s,c){const base=c==='y'||c==='ys'?'#ffd60a':c;const st=c==='ys'?`<path d="M-96 -18 Q0 -52 96 -18 L96 4 Q0 -30 -96 4Z" fill="#0a8f3c"/><path d="M-94 34 Q0 2 94 34 L92 54 Q0 24 -92 54Z" fill="#1c3f9e"/>`:(c==='y'?`<path d="M-96 -22 Q0 -54 96 -22 L96 -6 Q0 -38 -96 -6Z" fill="#fff" opacity=".85"/>`:'');
  return `<g transform="translate(${x},${y}) scale(${s})"><path d="M-96 40 Q-104 -96 0 -98 Q104 -96 96 40 Q96 84 60 88 L-60 88 Q-96 84 -96 40Z" fill="${base}" stroke="#111" stroke-width="5"/><clipPath id="hc${x|0}${y|0}"><path d="M-96 40 Q-104 -96 0 -98 Q104 -96 96 40 Q96 84 60 88 L-60 88 Q-96 84 -96 40Z"/></clipPath><g clip-path="url(#hc${x|0}${y|0})">${st}</g><path d="M-70 -8 Q0 -30 70 -8 L66 34 Q0 16 -66 34Z" fill="#161a22" stroke="#111" stroke-width="4"/><path d="M-50 -2 Q-20 -12 4 -10" stroke="#fff" stroke-width="5" opacity=".35" fill="none" stroke-linecap="round"/></g>`}
/* ---------- veículos ---------- */
function wheel(x,y,r,t,sp){const a=(t*sp*60)%360;return `<g transform="translate(${x},${y})"><circle r="${r}" fill="#151515" stroke="#000" stroke-width="4"/><circle r="${r*.48}" fill="#3a3a3a"/><g transform="rotate(${a})"><path d="M0 ${-r*.45} V${r*.45} M${-r*.45} 0 H${r*.45}" stroke="#777" stroke-width="5"/></g></g>`}
// F1 de perfil, frente à direita. o:{x,y,s,body,top,wing,helm,t,sp,flag}
function CAR(o){const s=o.s||1,t=o.t||0,sp=o.sp??8,b=o.body,tp=o.top||b,w=o.wing||'#111',f=o.flip?-1:1;
  const jit=sp?Math.sin(t*38)*1.5:0;
  const flag=o.flag?`<g transform="translate(-10,-118)"><path d="M0 0 V-150" stroke="#ddd" stroke-width="6" stroke-linecap="round"/>${BR(0,-150,130,t,-1)}</g><path d="M-10 -110 L4 -80" stroke="#111" stroke-width="9" stroke-linecap="round"/>`:'';
  return `<g transform="translate(${o.x},${o.y+jit}) scale(${s*f},${s})"><ellipse cx="10" cy="6" rx="250" ry="12" fill="#000" opacity=".3"/>
  <path d="M-232 -128 h56 v84 h-56Z" fill="${w}" stroke="#111" stroke-width="4"/><path d="M-200 -60 h40" stroke="#111" stroke-width="10"/>
  <path d="M-176 -20 L-170 -70 Q-120 -108 -60 -108 L-20 -108 Q10 -74 60 -64 L210 -36 Q236 -30 236 -20Z" fill="${b}" stroke="#111" stroke-width="5" stroke-linejoin="round"/>
  <path d="M-170 -70 Q-120 -108 -60 -108 L-20 -108 Q10 -74 60 -64 L20 -62 Q-80 -66 -170 -70Z" fill="${tp}"/>
  <path d="M-92 -108 Q-84 -150 -52 -150 L-40 -108Z" fill="${tp}" stroke="#111" stroke-width="4"/>
  ${flag}${H(-2,-112,.3,o.helm||'y')}
  <path d="M196 -20 h56 v-14 h-40Z" fill="${w}" stroke="#111" stroke-width="4"/><path d="M214 -42 h44" stroke="${w}" stroke-width="9"/>
  ${wheel(-128,-38,46,t,sp)}${wheel(148,-34,40,t,sp)}</g>`}
function KART(x,y,s,t,sp,col){return `<g transform="translate(${x},${y}) scale(${s})"><ellipse cx="0" cy="6" rx="150" ry="10" fill="#000" opacity=".3"/><path d="M-130 -30 H120 L140 -16 H-130Z" fill="${col||'#2b6cff'}" stroke="#111" stroke-width="5"/><path d="M-70 -30 q-6 -60 30 -66 v66Z" fill="#222" stroke="#111" stroke-width="4"/><path d="M60 -30 L44 -78" stroke="#111" stroke-width="8" stroke-linecap="round"/><circle cx="42" cy="-80" r="12" fill="none" stroke="#111" stroke-width="7"/>${wheel(-96,-24,30,t,sp)}${wheel(96,-22,26,t,sp)}</g>`}
/* ---------- objetos ---------- */
function BR(x,y,w,t,dir){const h=w*.68,k=8*Math.sin(t*5),d=dir||1;const pth=`M0 0 Q${w*.25} ${-k} ${w*.5} 0 T${w} 0 V${h} Q${w*.75} ${h+k} ${w*.5} ${h} T0 ${h}Z`;
  return `<g transform="translate(${x},${y}) scale(${d},1)"><path d="${pth}" fill="#0a9b3f" stroke="#111" stroke-width="4"/><path d="M${w*.5} ${h*.12} L${w*.9} ${h*.5} L${w*.5} ${h*.88} L${w*.1} ${h*.5}Z" fill="#ffd60a"/><circle cx="${w*.5}" cy="${h*.5}" r="${h*.21}" fill="#1c3f9e"/><path d="M${w*.36} ${h*.47} Q${w*.5} ${h*.4} ${w*.64} ${h*.56}" stroke="#fff" stroke-width="${h*.045}" fill="none"/></g>`}
function TROPHY(x,y,s){return `<g transform="translate(${x},${y}) scale(${s})"><path d="M-50 -120 H50 Q50 -30 0 -20 Q-50 -30 -50 -120Z" fill="#f5c518" stroke="#111" stroke-width="5"/><path d="M-50 -105 Q-92 -100 -70 -60 Q-58 -44 -40 -50 M50 -105 Q92 -100 70 -60 Q58 -44 40 -50" stroke="#f5c518" stroke-width="11" fill="none"/><rect x="-10" y="-22" width="20" height="26" fill="#d4a40e" stroke="#111" stroke-width="4"/><rect x="-40" y="2" width="80" height="22" rx="4" fill="#333" stroke="#111" stroke-width="4"/><path d="M-30 -104 Q-30 -60 -10 -40" stroke="#fff" stroke-width="7" opacity=".5" fill="none" stroke-linecap="round"/></g>`}
function crowd(y0,rows,cols,pal,t,cheer){let o='';for(let r=0;r<rows;r++)for(let c=0;c<cols;c++){const i=r*97+c*13+7,x=(c+.5+(r%2)*.5)*(1080/cols),j=cheer?Math.abs(Math.sin(t*7+rnd(i)*9))*14*cheer:0;const y=y0+r*46-j;o+=`<rect x="${x-13}" y="${y+12}" width="26" height="30" rx="9" fill="${pal[(rnd(i)*pal.length)|0]}"/><circle cx="${x}" cy="${y}" r="15" fill="${['#e9b98f','#8d5a3b','#f3cfa6','#c98c5e'][(rnd(i+3)*4)|0]}"/>`}return o}
function rain(t,n,op){let o='';for(let i=0;i<n;i++){const x=rnd(i)*1300-100,sp=1500+rnd(i+50)*900,y=((rnd(i+9)*2100+t*sp)%2100)-100;o+=`<path d="M${x} ${y} l-16 62" stroke="#cfe6ff" stroke-width="3.5" opacity="${op??.55}" stroke-linecap="round"/>`}return o}
function confetti(t,n){let o='';const pal=['#ffd60a','#0a9b3f','#ff3b3b','#fff','#2b6cff'];for(let i=0;i<n;i++){const x=rnd(i)*1080+Math.sin(t*2+i)*30,y=((rnd(i+3)*2000+t*(260+rnd(i+7)*260))%2000)-60;o+=`<rect x="${x}" y="${y}" width="16" height="26" fill="${pal[i%5]}" transform="rotate(${(t*200+i*40)%360} ${x} ${y})"/>`}return o}
