# 기본 구성요소 준비
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from dotenv import load_dotenv
load_dotenv()
#llm= ChatGoogleGenerativeAI(model='gemini-3.8-flash')
#llm= ChatOpenAI(model='gpt-4o-mini')
#로컬 LLM 사용
llm= ChatOpenAI(
    model="gemma4",
    base_url="http://localhost:11434/v1",
    api_key="ollama"
)
prompt= ChatPromptTemplate.from_template(
    "당신은 친절한 고객센터 직원입니다."
    "다음 질문에 2문장 이내로 답변하세요.\n"
    "질문: {question}"
)
chain= prompt | llm | StrOutputParser()

#2개의 작업: 질문에 답변작업, 답변에 인사말 추가작업.
#2개의 작업을 그래프 구조로 구현해보기

#랭그래프 구성요소 : state, node, edge

#1) State (상태값 - 그래프 구조 안에서 각 노드들이 모두 공유할 데이터 구조(스키마) 정의)
from typing import TypedDict
class AgentState(TypedDict):
    question: str
    answer: str
    final_answer: str

#2) Node (각 작업단위를 수행한 함수!)

# Node1: 질문을 받아 LLM이 답변하도록 하는 함수
def generate_answer(state:AgentState):
    print("1. 답변 생성 노드 실행!")
    answer= chain.invoke({'question':state['question']})
    return {'answer':answer}   # state값을 갱신

# Node2: Node1의 응답에 인사말을 추가하는 함수
def add_greeting(state:AgentState):
    print("2. 인사말 추가 노드 실행.")
    final_answer= state['answer'] + "\n감사합니다. 좋은 하루 되세요!"
    return {'final_answer': final_answer} #state값을 갱신

#3) Edge 연결 (그래프 구조 생성)
from langgraph.graph import StateGraph, START, END

#1. Graph 생성해주는 빌더
builder= StateGraph(AgentState)

#2. 노드 추가
builder.add_node("aa", generate_answer)
builder.add_node("bb", add_greeting)

#3. 엣지 연결
builder.add_edge(START, "aa")
builder.add_edge("aa","bb")
builder.add_edge("bb",END)

#4. 그래프 생성
graph= builder.compile()

#5. 그래프에게 질문을 주고 답변 요청받기 (State의 초기값)
result= graph.invoke({
    "question":"배송은 얼마나 걸려요?",
    "answer":"",
    "final_answer":""
})

print("최종답변============================")
print(result['final_answer'])

#그래프 구조를 시각화
png_data= graph.get_graph().draw_mermaid_png()
with open('graph.png', 'wb') as f:
    f.write(png_data)