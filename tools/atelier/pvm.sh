# pvm.sh out angle "A,B,C" "D,E,F" "G,H,I"  -> one stacked sheet
cd /tmp/w/at; o=$1; a=$2; shift 2;
for x in $(echo "$*" | tr "," " "); do rm -f anim/$x.jpg; done; i=0; for c in "$@"; do timeout 115 /tmp/bl/bin/python pv.py anim/%.jpg $c $a > pv_$i.log 2>&1 & i=$((i+1)); done; wait; grep -h "Error[^ ]*: " pv_?.log | grep -v CUEW; rm -f anim/_*.jpg
/tmp/bl/bin/python - "$o" "$*" <<'P'
import sys
from PIL import Image
L=sys.argv[2].replace(' ',',').split(','); I=[Image.open(f'/tmp/w/at/anim/{x}.jpg') for x in L]; S=Image.new('RGB',(I[0].width,sum(i.height for i in I))); y=0
for i in I: S.paste(i,(0,y)); y+=i.height
S.save(f'/tmp/w/at/anim/{sys.argv[1]}.jpg')
P
