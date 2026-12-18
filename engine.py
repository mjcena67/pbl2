import pandas as pd
import json
from pathlib import Path

def load(source=None):
    d=pd.read_excel(source if source is not None else Path(__file__).with_name('data.xlsx'),sheet_name='Data',keep_default_na=False)
    required='AgeM AgeF IncomeM IncomeF EduM EduF JobM JobF HeightM HeightF Religion DateMth Success'.split()
    d=d[required]
    if d.empty or d.eq('').any().any() or d.isna().any().any() or not d.Success.isin([0,1]).all():
        raise ValueError("Check blank cells and outcome codes")
    for field in ['Edu','Job']:
        d[field+'Match']=d[field+'M'].eq(d[field+'F']).map({True:'Same',False:'Different'})
    for field in ['Age','Height','Income']:
        d[field+'Gap']=(d[field+'M']-d[field+'F']).abs()
    d['IncomeDifference']=d.IncomeM-d.IncomeF
    d['CombinedIncome']=d.IncomeM+d.IncomeF
    return d

def plan(d,q,key):
    from openai import OpenAI
    schema={c:sorted(d[c].unique()) if d[c].dtype=='object' else 'number' for c in d}
    prompt="""Translate the question into JSON only. Return {"missing":"required fields or unsupported method"} if any part cannot be answered, ambiguous, causal, predictive or outside scope. Otherwise return {"metric":"rate","field":"Success","groups":[],"filters":[]}. metric rate means marriage success percent, count means rows (both use Success as field), or mean, median, sum, min, max of numeric field. groups up to two exact column names. filters AND list of [column,operator,value], operators == != > < >= <= . M male F female. Age years, Income annual KRW, Height cm, DateMth dating months, Gap absolute, Difference male minus female, Match compares partners, Religion None neither, Mixed different, Same shared. Success 1 successful 0 unsuccessful. Synthetic couples. Never produce results. Schema """+json.dumps(schema)
    r=OpenAI(api_key=key,max_retries=0,timeout=25).chat.completions.create(model='gpt-4.1-mini',temperature=0,max_completion_tokens=250,response_format={'type':'json_object'},messages=[dict(role='system',content=prompt),dict(role='user',content=q)])
    return json.loads(r.choices[0].message.content)

def analyze(d,p):
    m,f,g=p['metric'],p['field'],p['groups']
    if not isinstance(g,list) or len(g)>2 or any(c not in d.columns for c in g) or f not in d.columns or d[f].dtype=='object' or m not in ('rate','count','mean','median','sum','min','max'):
        raise ValueError
    for c,o,v in p['filters']:
        s=d[c]
        if s.dtype=='object':
            if v not in s.values or o not in ('==','!='): raise ValueError
        elif type(v) not in (int,float): raise ValueError
        d=d[getattr(s,{'==':'eq','!=':'ne','>':'gt','<':'lt','>=':'ge','<=':'le'}[o])(v)]
    if d.empty: return pd.DataFrame()
    b=d.groupby(g or (lambda i:'Overall'))
    t=b.size().rename('Couples').to_frame()
    if m=='rate':
        t['Successful']=b.Success.sum()
        t['Success %']=100*t.Successful/t.Couples
    elif m!='count': t[m+' '+f]=b[f].agg(m)
    return t.sort_values(t.columns[-1],ascending=False).round(2)
