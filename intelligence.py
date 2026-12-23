"""Only a choice among existing tokens can pass from Ollama to the renderer."""
import http.client,json,os,re
from pydantic import BaseModel,ConfigDict,Field
class Pick(BaseModel):
    model_config=ConfigDict(strict=True,extra='forbid')
    index:int=Field(ge=0,le=11)

def choose(keys,words):
    model=os.getenv('STUDIO_OLLAMA_MODEL')
    if not model or len(keys)<2:return keys[0],False
    body=dict(model=model,stream=False,format=Pick.model_json_schema(),keep_alive=0,options=dict(temperature=0,seed=7,num_predict=22),
              prompt='Choose a hook keyword index starting at zero from this JSON list. Return only {"index":number}. '+json.dumps(keys[:12])+' Transcript: '+' '.join(w.text for w in words[:80]))
    conn=http.client.HTTPConnection('127.0.0.1',11434,timeout=12)
    try:
        conn.request('POST','/api/generate',json.dumps(body),{'Content-Type':'application/json'})
        response=conn.getresponse()
        if response.status==200:
            choice=Pick.model_validate_json(json.loads(response.read(64000))['response'])
            return keys[:12][choice.index],True
    except (OSError,http.client.HTTPException,KeyError,TypeError,IndexError,ValueError):pass
    finally:conn.close()
    return keys[0],False

CONS=dict(zip('कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह','k kh g gh n ch chh j jh n t th d dh n t th d dh n p f b bh m y r l v sh sh s h'.split()))
NUKTA={'क':'q','ख':'kh','ग':'g','ज':'z','फ':'f','ड':'d','ढ':'rh'}
VOWELS=dict(zip('अआइईउऊऋएऐओऔ','a aa i ee u oo ri e ai o au'.split()))
MATRAS=dict(zip('ािीुूृेैोौॉॅ','aa i ee u oo ri e ai o au o e'.split()))
LOAN=dict(zip('कमेंट वीडियो प्रोजेक्ट एजेंट एजेंट्स सिस्टम डिस्कवर ऐप टीम वेबसाइट कोड सब्सक्राइब लाइक फॉलो बेसिकली ऑर्गनाइजेशन मॉडल डेटा यूज़ क्लीन टूल्स टूल फाइल्स फाइल ऑटोमेशन वर्कफ़्लो कंप्यूटर लैपटॉप चैनल'.split(),
 'comment video project agent agents system discover app team website code subscribe like follow basically organization model data use clean tools tool files file automation workflow computer laptop channel'.split()))
def romanize(text):
    """Devanagari to casual Roman Hinglish with schwa deletion (e.g. करना -> karna, बनाया -> banaya)."""
    out=[]
    for word in re.split(r'(\s+)',text):
        if not re.search('[\u0900-\u097F]',word):out.append(word);continue
        units=[]  # (consonant, vowel or None for inherent, explicit)
        i=0
        while i<len(word):
            c=word[i];nxt=word[i+1:i+2]
            if c in CONS:
                base=NUKTA.get(c,CONS[c]) if nxt=='\u093c' else CONS[c]
                if nxt=='\u093c':i+=1;nxt=word[i+1:i+2]
                if nxt=='\u094d':units.append([base,'',True]);i+=2;continue
                if nxt in MATRAS:units.append([base,MATRAS[nxt],True]);i+=2;continue
                units.append([base,'a',False]);i+=1;continue
            if c in VOWELS:units.append(['',VOWELS[c],True])
            elif c in '\u0902\u0901':
                if units:units[-1][1]+='n'
            elif c=='\u0903':units.append(['h','',True])
            elif c not in '\u093c\u094d':units.append([c,'',True])
            i+=1
        # Schwa deletion: drop word-final inherent a, and an inherent a between two consonant units
        # when the following unit carries a vowel (VC-a-CV pattern).
        if len(units)>1 and not units[-1][2] and units[-1][1]=='a':units[-1][1]=''
        for k in range(1,len(units)-1):
            u=units[k]
            if not u[2] and u[1]=='a' and units[k-1][1] and units[k+1][0] and units[k+1][1]:u[1]=''
        r=''.join(c+v for c,v,_ in units)
        # Casual Hinglish spelling: banaayaa -> banaya, hee -> hi; keep initial aa (aap, aaj).
        r=r[:2]+r[2:].replace('aa','a')
        if r.endswith('ee') and len(r)>3:r=r[:-2]+'i'
        if r=='hee':r='hi'
        out.append(LOAN.get(word.strip('.,?!।'),r))
    return ''.join(out)
