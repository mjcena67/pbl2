import streamlit as st
import os
from engine import load,plan,analyze
st.set_page_config(page_title='Match insights',layout='wide')
from pathlib import Path
from io import BytesIO
from hashlib import sha256
folder=Path(__file__).resolve().parent
book=next((f for f in folder.iterdir() if f.is_file() and f.name.lower()=='data.xlsx'),None)
if book is None:
    matches=[f for f in folder.iterdir() if f.name.lower().startswith('marriage_data') and f.suffix.lower()=='.xlsx']
    if len(matches)==1:
        book=matches[0]
if book is None:
    st.info('Upload Marriage_Data (3).xlsx below. For permanent access, put data.xlsx beside app.py in your repository.')
upload=st.file_uploader('Choose a matchmaking workbook (.xlsx)',type=['xlsx'])
if upload is None and book is None:
    st.stop()
@st.cache_data(max_entries=3,show_spinner=False)
def read_book(raw):
    return load(BytesIO(raw))
try:
    raw=upload.getvalue() if upload is not None else book.read_bytes()
    d=read_book(raw)
except Exception as exc:
    st.error('Cannot read workbook. Choose the original Excel file with the Data sheet and all 13 columns.')
    st.text(str(exc))
    st.stop()
digest=sha256(raw).hexdigest()
if st.session_state.get('workbook')!=digest:
    st.session_state.pop('answer',None)
    st.session_state.workbook=digest
st.caption('Workbook · '+(upload.name if upload is not None else book.name))
st.title('Match insights')
st.caption('CEO overview · Synthetic classroom data · One row per couple')
a,b,c=st.columns(3)
a.metric('Couples',f'{len(d):,}')
b.metric('Successful marriages',f'{d.Success.sum():,}')
c.metric('Success rate',f'{d.Success.mean():.2%}')
for col,x,title in zip(st.columns(2),['EduMatch','Religion'],['Education pairing','Religious affiliation']):
    col.subheader(title+' · success %')
    col.bar_chart(100*d.groupby(x).Success.mean(),color='#098577',height=230)
st.caption('None means neither partner is affiliated. Success % = 100 × successful couples ÷ all couples in each group.')
st.subheader('Ask the data')
st.write('Try “How does success vary by education match and religion?” or “What is average female income by outcome?”')
st.caption('Only your question and schema including category labels go to OpenAI. Omit personal details. Up to 10 calls per session. Reloading resets this limit.')
state=st.session_state
state.setdefault('calls',0)
with st.form('ask'):
    q=st.text_input('Business question',max_chars=350)
    run=st.form_submit_button('Analyze',type='primary')
if run and q.strip():
    state.pop('answer',None)
    try:
        key=os.getenv('OPENAI_API_KEY') or st.secrets['OPENAI_API_KEY']
        if state.calls>=10: st.warning('Session limit reached.')
        else:
            state.calls+=1
            with st.spinner('Selecting calculations…'):
                state.answer=(q,plan(d,q,key))
    except (KeyError,FileNotFoundError): st.warning('Configure OPENAI_API_KEY in Streamlit secrets.')
    except Exception: st.error('No usable plan returned. Check the key, credits and connection or simplify the question.')
if 'answer' in state:
    question,p=state.answer
    st.write(question)
    if isinstance(p,dict) and 'missing' in p:
        st.warning('Cannot calculate this request.')
        st.text(str(p['missing']))
    else:
        try: t=analyze(d,p)
        except Exception: st.error('Invalid calculation plan. Rephrase with exact field names.'); st.stop()
        st.write('Check the selected calculation and filters against your question.')
        st.json(p)
        if t.empty: st.info('No matching rows. Check filters.')
        else:
            st.dataframe(t)
            y=t.columns[-1]
            if 1<len(t)<=25:
                chart=t[y].copy()
                chart.index=chart.index.map(str)
                st.bar_chart(chart)
            if len(t)>1:
                gap=t.iloc[0,-1]-t.iloc[-1,-1]
                st.write(f'{y} ranges from {t.iloc[-1,-1]:,.2f} ({t.index[-1]}) to {t.iloc[0,-1]:,.2f} ({t.index[0]}). Spread = {gap:,.2f}'+(' percentage points.' if y=='Success %' else '.'))
                if t.Couples.min()<30: st.warning('Some groups have fewer than 30 couples. Collect more observations before ranking groups.')
                elif y=='Success %' and gap>0: st.info('Investigate differences in service and customer preferences across these groups. Pilot an optional preference survey and measure outcomes before changing matching rules.')
                else: st.info('Compare success rates and service costs across these groups before reallocating staff.')
            else: st.info('Compare this result across education pairings or another relevant segment before changing strategy.')
st.caption('Associations cannot establish cause. No acquisition costs, channels, revenue, customer IDs or calendar dates. Validate with real outcomes before business use.')
with st.expander('Fields and methods'):
    st.write(', '.join(d.columns))
    st.write('M male, F female. Age in years, height in cm, annual income in won, DateMth in months. Success 1 means successful, 0 unsuccessful. Match tests equality. Gaps are absolute. IncomeDifference subtracts female income from male income. CombinedIncome adds both. Filters must all hold. Count uses rows, mean divides sum by count, median uses the middle sorted value or midpoint, min and max show extremes. Values rounded to two decimals.')
