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
llm= ChatOpenAI(model="gemma4", base_url="http://localhost:11434/v1", api_key="ollama")
prompt= ChatPromptTemplate.from_template(
    "당신은 친절한 고객센터 직원입니다."
    "고객 질문: {question}\n"
    "답변 지침: {instruction}\n"
    "답변은 한국어로 2문장 이내로 작성하세요."
)
chain= prompt | llm | StrOutputParser()
#------------------------------------------------------------------------

#1) State 정의
from typing import TypedDict
class AgentState(TypedDict):
    question: str
    category: str  #의도 분류 결과 (delivery, refund)
    answer: str
    final_answer: str

#2) Node 만들기

#1. 질문 의도 분류 노드
def classify_question(state:AgentState):
    print("[Node] 질문 의도 분류 노드 실행")

    # state에서 사용자 질문 가져오기
    question= state['question']

    if "배송" in question or "택배" in question:
        category= "delivery"

    elif "환불" in question or "반품" in question:
        category= "refund"

    else:
        category= "general"

    print("분류결과:", category)

    return {'category': category}

# Node2: 배송안내
def delivery_node(state:AgentState):
    print("[Node] 배송 안내 실행")

    answer= chain.invoke({
        'question': state['question'],
        'instruction': "배송 관련 질문입니다. 배송 소요기간과 배송 조회방법을 안내하세요. 확인되지 않은 배송일정은 단정하지 마세요."
    })

    return {'answer':answer}

# Node3: 환불 안내
def refund_node(state:AgentState):
    print("[Node] 환불 안내 실행")

    answer= chain.invoke({
        'question': state['question'],
        'instruction': "환불 관련 질문입니다. 환불 신청방법과 확인할 사항을 안내하세요. 확인되지 않은 환불조건은 단정하지 마세요."
    })

    return {'answer':answer}

# Node4: 일반 문의 안내
def general_node(state:AgentState):
    print("[Node] 일반문의 안내 실행")

    answer= chain.invoke({
        'question': state['question'],
        'instruction': (
            "일반 고객 문의입니다."
            "질문에 친절하고 간결하게 답변하세요."
        )
    })

    return {'answer':answer}

# Node5: 인사글 추가 노드
def add_greeting(state:AgentState):
    print("[Node] 인사말 추가 실행")
    final_answer= state['answer'] + "\n감사합니다. 좋은 하루 되세요!"
    return {'final_answer':final_answer}

#3) Edge 연결
# conditional edge 가 선택할 에지를 결정하는데 사용할 함수(경로 선택 함수)
def route_question(state:AgentState):
    category= state['category']
    return category

# 그래프 구성
from langgraph.graph import StateGraph, START, END
builder= StateGraph(AgentState)

builder.add_node('classify_node', classify_question)
builder.add_node('delivery_node', delivery_node)
builder.add_node('refund_node', refund_node)
builder.add_node('general_node', general_node)
builder.add_node('greeting_node', add_greeting)

builder.add_edge(START, "classify_node")

builder.add_conditional_edges(
    "classify_node",
    route_question,   # 이 분류함수에서 리턴값으로 다음 에지를 결정
    {
        'delivery':'delivery_node',
        'refund':'refund_node',
        'general':'general_node'
    }
)

builder.add_edge('delivery_node', 'greeting_node')
builder.add_edge('refund_node', 'greeting_node')
builder.add_edge('general_node', 'greeting_node')

builder.add_edge('greeting_node', END)

graph= builder.compile()

# 질문에 따라 응답 요청받기! (질문의도에 따라 다른 답변과 노드들이 실행되면 성공)
#question= "배송은 얼마나 걸리나요?"
#question= "환불은 어떻게 신청하나요?"
question= "영업시간은 언제까지 인가요?"
result= graph.invoke({
    'question':question,
    'category':'',
    'answer':'',
    'final_answer':''
})

print("질문:", question)
print("답변:", result['final_answer'])

#그래프 구조 그림으로 저장
png_data= graph.get_graph().draw_mermaid_png()
with open('conditional_graph.png', 'wb') as f:
    f.write(png_data)


#[과제]
# question= "제가 구매한 물건은 언제 도착하나요?"
# question= "물건이 불량입니다. 돌려보내고 싶어요."
# question= "구매를 철회할 수 있나요?"
# 위 질문들에 적절히 답변하기 위해 LLM을 이용하여 의도를 분유하도록 개선해보기!!
# classify_question 노드를 수정하라!!!