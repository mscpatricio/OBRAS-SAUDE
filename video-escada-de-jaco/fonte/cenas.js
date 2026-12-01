const D={};
const ladder=(x,yb,yt,w,n,c=WH,sw=5)=>{let s=`<path class="ln" style="stroke:${c};stroke-width:${sw}" d="M${x-w/2} ${yb} L${x-w/2+w*.12} ${yt} M${x+w/2} ${yb} L${x+w/2-w*.12} ${yt}"/>`;
 for(let i=1;i<=n;i++){const k=i/(n+1),y=yb+(yt-yb)*k,h=w/2-w*.12*k;s+=`<path class="ln" style="stroke:${c};stroke-width:${sw-1}" d="M${x-h} ${y} H${x+h}"/>`}return s};
D.nomes=head('Um nome, duas grafias')+`<path class="ln" d="M640 210 V500" style="stroke:${GY};stroke-width:2;stroke-dasharray:6 10"/>`+
 `<g data-t="2+1.6"><text x="360" y="360" font-size="130" style="font-weight:900">Jacó</text><text x="360" y="420" font-size="24" style="fill:${GY};letter-spacing:5px">a Bíblia</text></g>`+
 `<g data-t="2+3.2"><text x="920" y="360" font-size="130" style="fill:${RD};font-weight:900">Jacob</text><text x="920" y="420" font-size="24" style="fill:${GY};letter-spacing:5px">o símbolo</text></g>`+
 txt(640,540,'o significado muda muito','2+5.4',22,AM);
D.sonho=head('O sonho de Jacó','Gênesis 28')+
 `<g data-t="4+1.0"><path class="ln" d="M250 520 H650" style="stroke:${GY}"/><text x="450" y="552" font-size="20" style="fill:${GY};letter-spacing:5px">terra</text><ellipse cx="330" cy="512" rx="34" ry="12" fill="${GY}"/></g>`+
 `<g data-t="4+2.4">${ladder(450,518,236,150,7)}</g>`+
 `<g data-t="4+4.0"><path d="M300 236 q40 -40 90 -22 q30 -34 80 -14 q50 -22 80 14 q50 -10 50 22z" fill="rgba(241,233,214,.14)" stroke="${WH}" stroke-width="3"/><text x="250" y="226" font-size="20" style="fill:${WH};letter-spacing:5px">céu</text></g>`+
 `<g data-t="4+5.2" data-fx="fade"><circle class="anj up" cx="425" cy="500" r="11" fill="${RD}"/><circle class="anj up2" cx="425" cy="500" r="11" fill="${RD}"/><circle class="anj dn" cx="475" cy="250" r="11" fill="${WH}"/><circle class="anj dn2" cx="475" cy="250" r="11" fill="${WH}"/></g>`+
 txt(900,270,'anjos sobem','4+5.4',28,RD)+txt(900,306,'e descem','4+5.4',28,WH)+
 txt(900,376,'a promessa','5+1.4',20,GY,'letter-spacing:5px')+txt(900,412,'terra · descendência · proteção','5+3.0',20,WH)+
 txt(900,484,'“eu estou contigo”','6+1.2',26,AM,'text-transform:none;font-style:italic;font-family:DejaVu Serif,serif;font-weight:400');
D.painel=head('O painel do aprendiz','Maçonaria')+
 `<g data-t="3+.6"><rect x="330" y="486" width="240" height="44" rx="6" fill="rgba(6,8,14,.92)" stroke="${WH}" stroke-width="4"/><path class="ln" d="M450 486 V530" style="stroke-width:3"/><text x="450" y="562" font-size="18" style="fill:${GY};letter-spacing:4px">livro da lei</text></g>`+
 `<g data-t="3+2.2">${ladder(450,484,230,150,3,WH,5)}</g>`+
 `<g data-t="3+3.6">${[[320,236],[385,206],[515,212],[450,192],[585,240],[640,204],[262,206]].map(([x,y])=>`<path d="M${x} ${y-9} l3 6 l7 1 l-5 5 l1 7 l-6 -3 l-6 3 l1 -7 l-5 -5 l7 -1z" fill="${AM}"/>`).join('')}</g>`+
 [['fé',420.5,1.0],['esperança',357,2.2],['caridade',293.5,3.4]].map(([n,y,t],i)=>`<g data-t="4+${t}"><path class="ln" d="M540 ${y} H690" style="stroke:${RD};stroke-width:3"/><text x="710" y="${y+10}" font-size="32" style="text-anchor:start;fill:${RD};font-weight:900">${n}</text><text x="300" y="${y+8}" font-size="22" style="fill:${GY}">${i+1}º</text></g>`).join('')+
 txt(940,480,'em algumas tradições:','5+.6',18,GY)+txt(940,514,'7 degraus · virtudes','5+1.6',24,WH);
const col=(x,c,tit,sub,l1,l2,l3,up,t)=>`<g data-t="${t}"><rect x="${x-250}" y="206" width="500" height="290" rx="14" fill="rgba(6,8,14,.9)" stroke="${c}" stroke-width="4"/><text x="${x-60}" y="262" font-size="50" style="fill:${c};font-weight:900">${tit}</text><text x="${x-60}" y="294" font-size="17" style="fill:${GY};letter-spacing:4px">${sub}</text>
 <text x="${x-60}" y="356" font-size="30">${l1}</text><text x="${x-60}" y="398" font-size="19" style="fill:${GY}">${l2}</text><text x="${x-60}" y="430" font-size="19" style="fill:${GY}">${l3}</text>
 <path class="ln" style="stroke:${c};stroke-width:7" d="${up?`M${x+170} 440 V262 M${x+146} 296 l24 -36 l24 36`:`M${x+170} 262 V440 M${x+146} 406 l24 36 l24 -36`}"/></g>`;
D.comp=head('A diferença')+col(350,WH,'Jacó','a Bíblia','revelação','Deus toma a iniciativa','os anjos sobem e descem',false,'1+.4')+col(930,RD,'Jacob','o símbolo','método','o ser humano sobe','esforço e virtude',true,'2+.4')+
 txt(350,540,'graça recebida','3+.4',26,WH)+txt(930,540,'trabalho interior','3+2.2',26,RD)+
 `<g data-t="4+1.0"><rect x="390" y="158" width="500" height="36" rx="18" fill="${AM}"/><text x="640" y="183" font-size="18" style="fill:#111">não se anulam — mas não se confundem</text></g>`;
const SH=[
 [0,0,'rays2',[0,0,-1,0],215,`<div class="tag">ensaio</div>`+B('A escada','r',150)+`<div class="sub w" style="margin-top:12px">entre a terra e o céu</div>`,.4,'left'],
 [0,1,'spiral',[0,0,-1,1],250,B('Bíblia · Maçonaria','w',80)+B('e até o cinema','r',70),.5],
 [0,2,'parch','dg','nomes'],
 [0,3,'steps',[0,1,0,-1],260,B('É a mesma escada?','r',92),.2],
 [1,0,'bible',[1,0,-1,0],240,chap(1,'A Escada de Jacó')+`<div class="sub w" style="margin-top:14px">Gênesis 28</div>`,.2],
 [1,2,'dunes',[0,0,-1,0],250,B('Jacó foge','w',104)+B('do irmão, Esaú','r',70),.5],
 [1,3,'desert',[0,0,1,-1],250,B('Uma pedra','w',96)+B('como travesseiro','r',72),1.4],
 [1,4,'milky','dg','sonho'],
 [1,7,'rays',[0,0,-1,0],230,B('Betel','r',170)+`<div class="sub w" style="margin-top:10px">casa de Deus · porta do céu</div>`,3.6],
 [1,8,'angel',[0,1,0,-1],240,`<div class="sub w" style="margin-bottom:12px;opacity:.85">não é o homem que sobe</div>`+B('O céu veio até ele','r',90),2.6],
 [2,0,'lib',[0,0,-1,0],250,chap(2,'A Escada de Jacob'),.2],
 [2,1,'relief',[0,0,0,-1],250,B('Um mapa','w',100)+B('da subida da alma','r',72),1.8],
 [2,2,'mason',[1,0,-1,0],250,`<div class="sub w" style="margin-bottom:12px;opacity:.85">na Maçonaria</div>`+B('O painel do aprendiz','r',78),2.6],
 [2,3,'starman','dg','painel'],
 [2,6,'starman',[0,0,-1,0],240,`<div class="sub w" style="margin-bottom:12px;opacity:.85">a pergunta mudou</div>`+B('O que o homem','w',80)+B('deve fazer?','r',96),2.6],
 [2,7,'steps',[0,1,0,-1],250,B('Degrau por degrau','r',92)+`<div class="sub w" style="margin-top:12px">pelo próprio aperfeiçoamento</div>`,2.0],
 [3,0,'spiral',[0,0,-1,0],250,chap(3,'A diferença'),.1],
 [3,1,'rays','dg','comp'],
 [3,5,'ladder',[0,1,0,-1],235,B('O nome vai além','w',84)+`<div class="sub r" style="margin-top:16px">um filme de 1990</div><div class="sub r" style="margin-top:8px">um aparelho de faíscas elétricas</div>`,1.2],
 [4,0,'milky',[0,0,0,-1],240,B('Uma imagem','w',96)+B('duas leituras','r',96)+`<div class="sub w" style="margin-top:14px">o que está embaixo · o que está em cima</div>`,.4],
 [4,1,'candle',[1,0,-1,0],255,B('Conheça as duas','w',90),.3],
 [4,2,'parch',[0,0,-1,0],250,B('De onde vem','w',90)+B('o símbolo?','r',104),.4],
 [4,3,'rays2',[0,0,0,-1],240,B('Compartilhe','r',104)+`<div class="sub w" style="margin-top:16px">com quem gosta de entender os símbolos</div><div class="sub" style="margin-top:26px;font-size:17px;color:#b9b3a4;letter-spacing:3px">Gênesis 28:10–19 · simbolismo maçônico do grau de aprendiz</div>`,.8],
];
