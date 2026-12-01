const D={};
D.tempo=head('Um manuscrito guardado')+`<path class="ln" d="M240 330 H1040" style="stroke:${GY};stroke-dasharray:6 12" data-t="1+.2" data-fx="fade"/>`+
 `<g><circle cx="240" cy="330" r="18" fill="${WH}"/><text x="240" y="282" font-size="50" style="font-weight:900">1938</text><text x="240" y="384" font-size="20" style="fill:${GY}">manuscrito concluído</text></g>`+
 `<g data-t="1+.8"><text x="640" y="312" font-size="30" style="fill:${AM}">mais de 70 anos na gaveta</text></g>`+
 txt(640,378,'crítica a escolas e igrejas · medo da reação','2+2.2',19,GY)+
 `<g data-t="2+5.2"><circle cx="1040" cy="330" r="22" fill="${RD}"/><text x="1040" y="282" font-size="50" style="fill:${RD};font-weight:900">2011</text><text x="1040" y="384" font-size="20">publicado</text></g>`;
D.pct=head('A confissão')+Array.from({length:50},(_,i)=>{const x=170+(i%10)*46,y=240+((i/10)|0)*56,c=i==27?WH:RD;return `<g data-t="1+${(.4+i*.035).toFixed(2)}" data-fx="fade"><circle cx="${x}" cy="${y}" r="10" fill="${c}"/><rect x="${x-11}" y="${y+13}" width="22" height="20" rx="8" fill="${c}"/></g>`}).join('')+
 txt(900,300,'98%','1+2.8',150,RD,'font-weight:900')+txt(900,346,'sob controle','1+3.2',24,WH)+
 txt(900,396,'2% pensam por si','2+1.6',22,WH)+
 txt(900,452,'alienação = viver à deriva','3+3.0',22,AM)+
 txt(900,490,'pensam por ele: família · propaganda · medo','4+2.4',16,GY)+
 txt(900,522,'não escolhe um rumo: reage','5+1.4',18,GY);
D.medos=head('A arma preferida')+`<g data-t="6+.3"><circle cx="640" cy="350" r="86" fill="rgba(226,29,29,.15)" stroke="${RD}" stroke-width="5"/><text x="640" y="364" font-size="40" style="fill:${RD};font-weight:900">medo</text></g>`+
 [['da pobreza',340,250,2.4],['da crítica',940,250,3.2],['da doença',250,350,3.9],['da perda do amor',1030,350,4.7],['da velhice',340,450,5.9],['da morte',940,450,6.7]].map(([n,x,y,t])=>box(x,y,n.length>12?280:220,58,[n],'6+'+t,{fs:22})+`<path class="ln" d="M${x<640?x+(n.length>12?140:110):x-(n.length>12?140:110)} ${y} L${x<640?560:720} ${350+(y-350)*.45}" style="stroke:${GY};stroke-width:2" data-t="6+${t}" data-fx="fade"/>`).join('');
const loop=(x,t)=>`<g data-t="${t}"><path class="ln" d="M${x-46} 262 C${x-70} 190 ${x+70} 190 ${x+46} 262 M${x+30} 240 l16 24 l12 -26" style="stroke:${RD};stroke-width:3"/></g>`;
D.ritmo=head('O ritmo hipnótico')+txt(640,176,'a natureza torna permanente o que se repete','1+1.2',19,GY)+
 box(300,320,240,84,['pensamento'],'2+.3',{fs:26})+loop(300,'2+.9')+arr(424,320,516,320,'2+1.6')+
 box(640,320,240,84,['hábito'],'2+1.9',{fs:26,c:AM,tc:AM})+loop(640,'2+3.0')+arr(764,320,856,320,'2+3.6')+
 box(980,320,240,84,['caráter'],'2+3.9',{fs:26,c:RD,tc:RD})+txt(980,256,'repetição','2+3.0',17,RD,'letter-spacing:5px')+
 txt(400,440,'à deriva → capturado','3+.6',24,RD)+txt(880,440,'escolhe o que repetir → a seu favor','3+4.6',21,TE)+
 txt(640,524,'um hábito nunca é neutro','4+1.4',26,WH);
const PR=[['Propósito definido','saber o que se quer'],['Domínio de si','controlar os impulsos'],['Adversidade','o fracasso ensina'],['Ambiente','escolher as influências'],['Tempo','fixa os hábitos'],['Harmonia','agir em equilíbrio'],['Cautela','pensar antes de agir']];
D.sete=head('Os sete princípios','a saída')+PR.map(([n,g],i)=>{const x=i<4?220+i*280:360+(i-4)*280,y=i<4?280:420;
 return `<g data-t="${i+1}+.3"><rect x="${x-128}" y="${y-52}" width="256" height="104" rx="12" fill="rgba(6,8,14,.92)" stroke="${WH}" stroke-width="3"/><circle cx="${x-128}" cy="${y-52}" r="22" fill="${RD}"/><text x="${x-128}" y="${y-43}" font-size="24">${i+1}</text><text x="${x}" y="${y-2}" font-size="${n.length>14?19:22}">${n}</text><text x="${x}" y="${y+28}" font-size="15" style="fill:${GY};letter-spacing:1.5px">${g}</text></g>`}).join('')+
 txt(640,540,'regras simples — nenhuma é fácil','8+1.0',22,RD);
const row=(y,ic,c,s,t)=>`<g data-t="${t}"><circle cx="330" cy="${y}" r="24" fill="rgba(6,8,14,.92)" stroke="${c}" stroke-width="5"/><text x="330" y="${y+10}" font-size="28" style="fill:${c}">${ic}</text><text x="378" y="${y+11}" font-size="28" style="text-anchor:start">${s}</text></g>`;
D.crit=head('Com um pé atrás')+row(230,'✓',TE,'alegoria de autoajuda','1+.5')+row(300,'✕',RD,'não é estudo científico','1+2.6')+row(370,'!',AM,'98% = retórica, não estatística','1+5.2')+row(440,'!',AM,'biografia de Hill: pontos contestados','2+1.4')+row(510,'i',GY,'escrito na crise, para quem buscava esperança','3+1.6');
D.fim=head('A saída')+txt(640,270,'defina um propósito','3+.2',50,WH,'font-weight:900')+txt(640,360,'escolha os seus hábitos','3+1.9',50,WH,'font-weight:900')+txt(640,450,'não fique à deriva','3+3.3',50,RD,'font-weight:900');
const SH=[
 [0,0,'type',[0,0,-1,-1],250,B('1938','r',170)+`<div class="sub w" style="margin-top:8px">Napoleon Hill termina um manuscrito</div>`,.8],
 [0,1,'type2','dg','tempo'],
 [0,3,'smokeman',[0,0,-1,0],205,`<div class="tag">ensaio</div>`+B('Mais esperto','r',112)+B('que o Diabo','r',112)+`<div class="sub w" style="margin-top:14px">Napoleon Hill</div>`,1.2,'left'],
 [0,4,'lib',[1,0,-1,0],250,`<div class="sub w" style="margin-bottom:12px;opacity:.85">um ano antes</div>`+B('Pense e Enriqueça','w',84),.5],
 [0,5,'seats',[0,1,0,-1],235,B('Uma entrevista','w',96)+B('com o Diabo','r',110),.6],
 [0,6,'smoke',[0,0,1,0],260,B('O que ele confessa?','r',88),.3],
 [1,0,'smokeman',[0,1,0,-1],250,chap(1,'A confissão'),.2],
 [1,1,'crowd','dg','pct'],
 [1,6,'smoke','dg','medos'],
 [2,0,'clocks',[0,0,-1,0],250,chap(2,'O ritmo hipnótico'),.2],
 [2,1,'clocks','dg','ritmo'],
 [3,0,'type2',[1,0,-1,0],250,B('Uma confissão','w',92)+B('do próprio autor','r',72),.3],
 [3,1,'window',[0,0,-1,0],250,B('À deriva','r',130)+`<div class="sub w" style="margin-top:12px">fracasso e medo</div>`,1.6],
 [3,2,'clouds',[0,0,0,-1],240,`<div class="sub w" style="margin-bottom:12px;opacity:.85">encontrado na adversidade</div>`+B('O “outro eu”','r',120),2.4],
 [4,0,'chess',[0,0,-1,0],250,chap(3,'Os sete princípios'),.2],
 [4,1,'chess','dg','sete'],
 [5,0,'lamp',[0,0,-1,0],250,chap(4,'Com um pé atrás'),.1],
 [5,1,'lib2','dg','crit'],
 [5,4,'crowd',[0,0,1,0],235,B('Quantas decisões','w',84)+B('são realmente suas?','r',84),2.2],
 [6,0,'crowd2',[0,0,-1,0],230,B('O Diabo mora','w',92)+B('na distração','r',110)+`<div class="sub w" style="margin-top:14px">no medo · no hábito de adiar</div>`,2.2],
 [6,1,'compass',[1,0,-1,0],250,B('Pensar por','w',96)+B('conta própria','r',104),3.6],
 [6,2,'clouds',[0,0,0,-1],260,B('Porque você escolheu','w',84),1.6],
 [6,3,'compass','dg','fim'],
 [6,4,'sea2',[0,0,0,-1],240,B('Compartilhe','r',104)+`<div class="sub w" style="margin-top:16px">com quem precisa ouvir isso</div><div class="sub" style="margin-top:26px;font-size:17px;color:#b9b3a4;letter-spacing:3px">livro: Mais Esperto que o Diabo — Napoleon Hill (escrito em 1938, publicado em 2011)</div>`,.8],
];
