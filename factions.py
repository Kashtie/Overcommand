import re
def factions(raw):
    owners='British,French,Germans,Americans,Alliance,Russians,Confederation,Africans,Arabs,YuriCountry'
    sections=re.compile(r'(?ms)^\[([^\]\r\n]+)\][^\n]*\n(.*?)(?=^\[|\Z)')
    groups={m[1].lower():m[2] for m in sections.finditer(raw)}
    allowed=set()
    for g in ('infantrytypes','vehicletypes','aircrafttypes','buildingtypes'):
        allowed.update(re.findall(r'(?mi)^\d+\s*=\s*([A-Za-z0-9_]+)',groups[g]))
    def adjust(m):
        if m[1] not in allowed:return m[0]
        b=m[2];d={k.lower():v.strip() for k,v in re.findall(r'(?m)^(\w+)=([^;\r\n]*)',b)}
        if not d.get('owner') or not d.get('prerequisite') or int(d.get('techlevel','-1'))<0 or d.get('unbuildable','').lower()=='yes':return m[0]
        b=re.sub(r'(?mi)^(?:Owner|RequiredHouses|ForbiddenHouses|PrerequisiteOverride)=[^\n]*\n?', '', b)
        return m[0][:len(m[0])-len(m[2])]+'Owner='+owners+'\r\nPrerequisiteOverride=GACNST,NACNST,YACNST\r\n'+b
    return sections.sub(adjust,raw)
