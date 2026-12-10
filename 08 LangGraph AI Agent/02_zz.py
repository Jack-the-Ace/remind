from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from dotenv import load_dotenv
load_dotenv()
llm= ChatOpenAI(model="gemma4", base_url="http://localhost:11434/v1", api_key="ollama")
prompt= ChatPromptTemplate.from_template(
    "당신은 친절한 고객센터 직원입니다."
    "고객 질문: {question}\n"
    "답변 지침: {instruction}\n"
    "답변은 한국어로 2문장 이내로 작성하세요."
)
chain= prompt | llm | StrOutputParser()
#------------------------------------------------------------
from typing import TypedDict
class AgentState(TypedDict):
    question: str
    category: str
    answer: str
    final_answer: str

def classify_question(state: AgentState):
    print("[Node] 질문 의도 분류 노드 실행")

    question= state['question']

    classify_prompt= ChatPromptTemplate.from_template(
        "당신은 고객 질문의 의도를 분류하는 AI입니다.\n"
        "고객 질문: {question}\n"

        "다음 세 가지 유형 중 하나로 분류하세요.\n"
        "delivery: 배송, 택배, 상품 도착 관련 문의\n"
        "refund: 환불, 반품, 구매취소 및 철회 관련 문의\n"
        "general: 그 외 일반적인 문의\n"

        "단어의 포함 여부가 아닌 문장 전체의 의미를 판단하세요.\n"
        "delivery, refund, general 중 하나만 출력하세요.\n"
        "다른 설명은 작성하지 마세요."
    )
    classify_chain= classify_prompt | llm | StrOutputParser()

    category= classify_chain.invoke({
        "question": question
    }).strip().lower()

    if category not in ['delivery', 'refund', 'general']:
        print("분류 실패:", category)
        category= 'general'

    print("분류결과:", category)

    return {'category': category}

def delivery_node(state:AgentState):
    print("[Node] 배송 안내 실행")

    answer= chain.invoke({
        'question': state['question'],
        'instruction': "배송 관련 질문입니다. 배송 소요기간과 배송 조회방법을 안내하세요. 확인되지 않은 배송일정은 단정하지 마세요."
    })
    return {'answer': answer}

def refund_node(state:AgentState):
    print("[Node] 환불 안내 실행")

    answer= chain.invoke({
        'question': state['question'],
        'instruction':"환불 관련 질문입니다. 환불 신청방법과 확인할 사항을 안내하세요. 확인되지 않은 환불조건을 단정하지 마세요."
    })
    return {'answer': answer}

def general_node(state:AgentState):
    print("[Node] 일반문의 안내 실행")

    answer= chain.invoke({
        'question': state['question'],
        'instruction':(
            "일반 고객 문의입니다."
            "질문에 친절하고 간결하게 답변하세요."
        )
    })
    return {'answer':answer}

def add_greeting(state:AgentState):
    print("[Node] 인사말 추가 실행")
    final_answer= state['answer'] + "\n감사합니다. 좋은 하루 되세요!"
    return {'final_answer':final_answer}

def route_question(state:AgentState):
    category= state['category']
    return category

from langgraph.graph import StateGraph, START, END
builder= StateGraph(AgentState)

builder.add_node('classify_node', classify_question)
builder.add_node('delivery_node', delivery_node)
builder.add_node('refund_node', refund_node)
builder.add_node('general_node', general_node)
builder.add_node('greeting_node', add_greeting)
