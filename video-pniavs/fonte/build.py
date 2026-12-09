s=open('video.html',encoding='utf-8').read(); open('out.html','w',encoding='utf-8').write(s.replace('/*TL*/null',open('tl.json',encoding='utf-8').read()))
