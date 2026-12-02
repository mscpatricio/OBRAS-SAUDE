# sheet.sh nome t1,t2,...  -> stills/nome.jpg (mosaico)
node render.cjs stills $2 && ffmpeg -v error -y $(for t in ${2//,/ }; do echo -i stills/s$t.jpg; done) -filter_complex "hstack=inputs=$(echo ${2//,/ } | wc -w)" stills/$1.jpg
