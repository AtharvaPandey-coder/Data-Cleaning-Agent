import os
from dotenv import load_dotenv
from langgraph.graph import StateGraph,START,END
from pydantic import BaseModel,Field
from typing import TypedDict,Any
import pandas as pd
import numpy as np
from langchain_google_genai import ChatGoogleGenerativeAI
import streamlit as st


#Settings
load_dotenv()
model=ChatGoogleGenerativeAI(model='gemini-2.5-flash',google_api_key=os.getenv('GEMINI_API_KEY'))
MAX_ATTEMPTS=5

#getting the code 
class Cleaningcode(BaseModel):
    code:str=Field(description='Python code that defines clean(df).No imports No markdown fences')
    explaination:str=Field(description='one line or one senteces explaination like what the code does')

cleaningcode_llm=model.with_structured_output(Cleaningcode)


#State
class State(TypedDict):
    df:Any
    cleaned_df:Any
    profile:str
    code:str
    attempts:int
    error:str
    report:str


## Profile Data
#First node -- For giving the overview of the column to the llm
# Update --->< Converted this into a helper function ---> so to generate summary twice
# 1.befor cleaning and the second after cleaning 
def make_profile(df):
    df=df
    lines=[
        f"Shape{df.shape} of the dataframe"
        f"Duplicated rows {int(df.duplicated().sum())}"
        "Columns : dtype | nulls | name |unique|examples"
    ]

    for col in df.columns:
        dtype=df[col].dtype
        nulls=int(df[col].isnull().sum())
        unique=df[col].nunique()
        examples=df[col].dropna().astype(str).unique()[:5].tolist()

        lines.append(
            f"-col{col} unique {unique} ,examples{examples} , nulls {nulls} and dtype {dtype}"
        )

    return "\n".join(lines)

def profile_data(state:State):
    return {"profile":make_profile(state['df']),"attempts":0,"error":""}




# second Node -> writing code
def write_code(state:State):
    prompt = f"""You are a data cleaning expert.
Write a Python function named clean(df) that takes a pandas DataFrame
and returns a cleaned DataFrame.

Data profile:
{state['profile']}

Rules:
- Use only pd (pandas) and np (numpy). They are already imported. Do NOT import anything.
- Remove duplicate rows.
- Fix wrong dtypes (numbers stored as text, dates stored as text).
- Fix inconsistent text first (for example 'ERROR' and 'UNKNOWN' should become missing values).
- Fill missing values so NO nulls remain (numbers: median, text: 'Unknown').
"""
    if state['error']:
        prompt += f"""
your previous code
{state['code']}

and the error 
{state['error']}
Fix the code so the problem will be solved.
"""
    result=cleaningcode_llm.invoke(prompt)
    return{"code":result.code,"attempts":state['attempts'] + 1}


        
def run_code(state:State):
    code=state['code']

    namespace={'np':np,'pd':pd}
    try:

        exec(code,namespace)
        cleaned=namespace['clean'](state['df'].copy())
        if not isinstance(cleaned,pd.DataFrame):
            raise ValueError("clean(df) must return a pandas DataFrame")
        return {"cleaned_df":cleaned,"error":""}
    except Exception as e:
        return {'cleaned_df':None,"error":f"{type(e).__name__} :{e}"}

class review(BaseModel):
    problems:list[str]=Field(description='Real remaining data problems. Empty list if the data is clean')

review_llm=model.with_structured_output(review)



def validate_data(state:State):

    if state['error']:
        return {"error":state['error']}

    df=state['cleaned_df']
    original=state['df']

    if len(df) == 0:
        return {'error':'Result has zero rows'}
    if len(df) < 0.5 * len(original):
        return {"error": "More than 50 % of rows were deleted, be less aggressive"}

    prompt=f"""
You are a strict data quality reviewer.
You will see a profile of a DataFrame BEFORE cleaning and AFTER cleaning.

BEFORE cleaning:
{state['profile']}

After Cleaning:
{make_profile(df)}

Compare the two and list only REAL problems that still exist in the AFTER data, for example:
- duplicate rows or missing values still present
- numbers or dates still stored as text
- fake missing values like 'ERROR' or 'UNKNOWN' still present
- inconsistent text
- impossible values
- columns that disappeared or were damaged by the cleaning
- a column that lost too many unique values (over-cleaning)

Do NOT list problems that were already fixed. Do not list style preferences.
If the AFTER data is clean, return an empty list.

"""
    review=review_llm.invoke(prompt)
    return {'error':";".join(review.problems)}


class Report(BaseModel):
    summary:str=Field(description='two sentences on the overall result')
    fixes:list[str]=Field(description='Real fixes applied, each naming the column. Describe only what the code does')
    result: str = Field(description="One sentence on the data quality now")


report_llm=model.with_structured_output(Report)



def make_reports(state:State):
    original=state['df']
    cleaned=state['cleaned_df']

    numbers=(
        f" --Rows:{len(original)} and after cleaning -> {len(cleaned)} \n"
        f" --Missing values {int(original.isna().sum().sum())} and after cleaning  --> {cleaned.isna().sum().sum()} \n"
        f" --Duplicates value {int(original.duplicated().sum())} and after cleaning  --> {cleaned.duplicated().sum()} \n"
        f" --Attemnpts Needed: {state['attempts']} \n"
    )
    prompt=f"""You are a data analyst writing a short cleaning report for a non-technical reader.

Exact numbers (do not change them or invent new ones):
{numbers}

Data profile BEFORE cleaning:
{state['profile']}

Data profile AFTER cleaning:
{make_profile(cleaned)}

Python code that was applied:
{state['code']}

Describe only what the code really does. Keep each part short.
"""

    r=report_llm.invoke(prompt)
    fixes ="\n".join(f" - {fix} " for fix in r.fixes)

    text=(
        f"**Summary**\n\n{r.summary}\n\n"
        f"**What was fixed**\n\n{fixes}\n\n"
        f"**Result**\n\n{r.result}\n\n"
        f"**Numbers**\n\n{numbers}"
    )

    return {"report":text}


## Router Function
def route_after_validation(state:State):
    if state['error'] == '':
        return "success"
    if state['attempts'] >= MAX_ATTEMPTS:
        return "give_up"
    return "retry"


#### Building the final Graph
graph=StateGraph(State)
graph.add_node('profile_data',profile_data)
graph.add_node('write_code',write_code)
graph.add_node('run_code',run_code)
graph.add_node('validate_data',validate_data)
graph.add_node('make_report',make_reports)

## Adding the edges
graph.add_edge(START,'profile_data')
graph.add_edge('profile_data','write_code')
graph.add_edge('write_code','run_code')
graph.add_edge('run_code','validate_data')
graph.add_conditional_edges(
    'validate_data',route_after_validation,
    {
        'success':'make_report',
        'retry':'write_code',
        'give_up':END

    }

)
graph.add_edge('make_report',END)

app=graph.compile()


################## FOR VIEWING THE GRAPH #######################
#import os
#png_bytes=app.get_graph().draw_mermaid_png()

#with open('image.png','wb') as f:
#    f.write(png_bytes)

#import webbrowser
#webbrowser.open(os.path.abspath('image.png'))
#raise SystemExit

####### USED ONCE FOR viewing THE GRAPH ONLY ############


## Streamlit Ui ###############
st.set_page_config(page_title='Data Cleaning Agent')
st.title("Self Healing Data Cleaning Agent")
st.write("Upload a messy CSV file and use this agent to get the cleaned version of the CSV")

uploader=st.file_uploader("Upload a CSV",type='csv')

if uploader:
    try:
        df=pd.read_csv(uploader)
    except UnicodeDecodeError:
        uploader.seek(0)
        df=pd.read_csv(uploader,encoding='latin1')

    st.subheader('Original Data')
    st.write(f" Shape :{df.shape[0] } Rows and {df.shape[1]} columns")
    st.dataframe(df.head(10))

    if st.button('Clean my Data'):
        start_state={
            'df':df,
            'cleaned_df':None,
            'profile':'',
            'code':'',
            'attempts':0,
            'error':'',
            'report':''
        }
        final=dict(start_state)
        with st.status("Agent is Thinking .....",expanded=True) as status:
            for update in app.stream(final,stream_mode='updates'):
                for node_name , changes in update.items():
                    st.write(f" Finished Step {node_name}")
                    if node_name == 'validate_data' and changes.get('error'):
                        st.write(f"Problems Found : {changes['error']}")
                    final.update(changes)
            status.update(label="Agent finished", state="complete")


        if final['error'] == '':
            st.success(f"Data cleaned successfully in {final['attempts']} attempt(s)!")

            st.subheader("Report")
            st.write(final['report'])

            st.subheader("cleaned data")
            st.dataframe(final['cleaned_df'].head(10))

            st.subheader('Code')
            st.code(final['code'],language='python')

            st.download_button(
                'Download cleaned CSV',final['cleaned_df'].to_csv(index=False).encode('utf-8'),
                'cleaned_data.csv','text/csv'
            )
        else:
            st.error(f"Agent gave up after {final['attempts']} attempts.")
            st.write("Last problem:")
            st.write(final["error"])
            st.subheader("Last code the agent wrote")
            st.code(final["code"], language="python")












