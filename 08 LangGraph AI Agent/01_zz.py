from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from dotenv import load_dotenv
load_dotenv()

llm=ChatOpenAI(model="gemma4", base_url="http://localhost:11434/v1", api_key="ollama")
prompt= ChatPromptTemplate.from_template(
    "당신은 친절한 고객센터 직원입니다."
    "다음 질문에 2분장 이내로 답변하세요.\n"
    "질문: {question}"
)
chain= prompt | llm | StrOutputParser()

from typing import TypedDict
class AgentState(TypedDict):
    question: str
    answer: str
    final_answer: str

def generate_answer(state:AgentState):
    print("1. 답변 생성 노드 실행!")
    answer= chain.invoke({'question':state['question']})
    return {'answer':answer}

def add_greeting(state:AgentState):
    print("2. 인사말 추가 노드 실행.")
    final_answer= state['answer'] + "\n감사합니다. 좋은 하루 되세요!"
    return {'final_answer': final_answer}

from langgraph.graph import StateGraph, START, END

builder= StateGraph(AgentState)

builder.add_node("aa", generate_answer)
builder.add_node("bb", add_greeting)

builder.add_edge(START, "aa")
builder.add_edge("aa","bb")
builder.add_edge("bb",END)

graph= builder.compile()

result=graph.invoke({
    "question": "배송은 얼마나 걸려요?",
    "answer":"",
    "final_answer":""
})

print("최종답변========================================")
print(result['final_answer'])

png_data= graph.get_graph().draw_mermaid_png()
with open('graph.png', 'wb') as f:
    f.write(png_data)