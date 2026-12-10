from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI

load_dotenv()

llm1= ChatGoogleGenerativeAI(model="gemini-3.8-flash", temperature=0)  # Supervisor agent
llm2= ChatOpenAI(model="gemma4", base_url="http://localhost:11434/v1", api_key='ollama', temperature=0.5) # Task agent

# 고객센터의 Database 정보를 가상으로 읽어온 것으로 실습 진행
orders= {
    "1001": {'product':'무선 마우스', 'status':'배송 중'},
    "1002": {'product':'기계식 키보드', 'status':'배송 준비 중'},
    "1003": {'product':'USB 허브', 'status':'배송 완료'},
}

# 전문 Agent가 사용할 도구(tool) 정의
from langchain_core.tools import tool

#도구1. 배송 에이전트가 사용할 도구(함수)
@tool
def get_order_status(order_id:str) -> str:
    """주문번호로 상품명과 현재 배송 상태를 조회하는 함수(도구)"""

    print("[TOOL] 주문조회: ", order_id)

    if order_id not in orders:
        return "해당 주문번호를 찾을 수 없습니다."

    order= orders[order_id]
    return (
        f"주문번호: {order_id}\n"
        f"상품명: {order['product']}\n"
        f"배송상태: {order['status']}"
    )


#도구2. 환불 에이전트가 사용할 도구 -- 환불규정 정보를 조회하는 용도
@tool
def get_refund_policy() -> str:
    """쇼핑몰의 환불 및 반품 정책을 조회합니다."""

    print("[TOOL] 환불 정책 조회")

    #원래는 DB나 파일읽기를 통해 자회사의 정책정보를 가져와 요약 후 리턴
    return (
        "[실습용 환불 규정]\n"
        "1. 상품 수령 후 7일 이내 환불 신청 가능\n"
        "2. 상품 훼손시 환불 제한 가능\n"
        "3. 마이페이지에서 환불 신청 가능\n"
        "4. 실제 환불 가능 여부는 상태 확인 후 가능\n"
    )


# 전문 에이전트 2개 생성
from langchain.agents import create_agent

#1. 배송조회 전문 요원
delivery_agent= create_agent(
    model=llm2,
    tools=[get_order_status],
    system_prompt=(
        "당신은 쇼핑몰 배송 전문 Agent 입니다.\n"
        "배송 질문에만 답변하세요.\n"
        "주문번호가 주어지면 반드시 get_order_status 도구로 조회하세요.\n"
        "확인되지 않는 배송 예정일은 만들지 마세요.\n"
        "한국어로 간결하게 답변하세요.\n"
    )
)

#2. 환불 전문 요원
refund_agent= create_agent(
    model=llm2,
    tools=[get_refund_policy],
    system_prompt=(
        "당신은 쇼핑몰 환불 전문 Agent 입니다.\n"
        "환불과 반품 규정에 대해서만 답변하세요.\n"
        "환불 규정을 설명할때는 반드시 get_refund_policy 도구로 조회하세요.\n"
        "실제 환불 처리나 승인여부를 임의로 결정하지 마세요.\n"
        "한국어로 간결하게 답변하세요."
    )
)

# 관리자용 요원 만들기 -- 사용자 질문의 의도를 파악하여 두 요원(agent) 중 어떤 요원을 써야할지 결정
# 응답결과가 특정 분류값으로 나오도록 출력의 구조를 강제하기!!
from pydantic import BaseModel, Field
from typing import Literal   #LLM의 출력글씨를 4개의 글씨 중 하나로 나오도록 강제!

class TaskClassification(BaseModel):
    category: Literal['delivery','refund','both','general'] = Field(description="처리할 고객 문의 유형")

supervisor_llm= llm1.with_structured_output(TaskClassification, "json_schema")

# 전체 그래프를 완성

#1) state 정의
from typing import TypedDict
class AgentState(TypedDict):
    question:str
    category:str
    delivery_result:str #배송요원의 답변
    refund_result:str   #환불요원의 답변
    final_answer:str

#2) node 만들기
# 노드1. supervisor
def supervisor_node(state:AgentState):
    print("[Supervisor] 고객 문의 분석")

    result= supervisor_llm.invoke(
        "당신은 고객센터 업무 관리자입니다.\n"
        "고객 질문을 분석하여 담당 업무를 선택하세요.\n"
        "delivery: 배송상태, 배송조회\n"
        "refund: 환불, 반품 정책\n"
        "both: 배송과 환불 모두 필요한 질문\n"
        "general: 그 외 일반 질문\n\n"

        f"고객 질문: {state['question']}"
    )

    print('분류한 업무 유형:', result.category)

    return {'category': result.category}

# 노드2. 배송 전문 요원 실행 노드
def delivery_node(state:AgentState):
    print('[NODE] 배송 전문 요원 실행')

    result= delivery_agent.invoke({
        "messages":[
            {"role":'user', "content":state['question']}
        ]
    })

    # result의 마지막 답변 메세지만 추출
    answer= result['messages'][-1].content
    print(answer)

    return {'delivery_result': answer}


# 노드3. 환불 전문 요원 실행 노드
def refund_node(state:AgentState):
    print('[NODE] 환불 전문 요원 실행')

    result= refund_agent.invoke({
        "messages":[
            {"role":'user', "content":state['question']}
        ]
    })

    # result의 마지막 답변 메세지만 추출
    answer= result['messages'][-1].content
    print(answer)

    return {'refund_result': answer}


# 마지막 노드. 결과 통합
def finalize_node(state:AgentState):
    print("[NODE] 최종 답변 통합")

    category= state['category']

    if category=='general':
        response= llm2.invoke(
            "당신은 친절한 쇼핑몰 고객센터 직원입니다."
            "확인할 수 없는 사실은 만들어내지 마세요."
            "한국어로 간단히 답변하세요."
            f"질문: {state['question']}"
        )
        final_answer= response.content

    else:
        results= []

        if state["delivery_result"]:
            results.append("[배송 담당 Agent 결과]" + state['delivery_result'])

        if state["refund_result"]:
            results.append("[환불 담당 Agent 결과]" + state['refund_result'])

        if len(results)==1:
            final_answer= results[0]

        else:
            combined= "\n\n".join(results)

            response= llm1.invoke(
                "당신은 고객센터 총괄 관리자입니다.\n"
                "전문 Agent들의 결과를 하나의 답변으로 정리하세요.\n"
                "전문 Agent가 확인하지 않은 내용을 새로 만들어내지 마세요.\n"
                "한국어로 자연스럽게 작성하세요.\n\n"
                f"고객 질문: {state['question']}\n\n"
                f"전문 Agent 결과: {combined}"
            )
            final_answer= response.content

    return {'final_answer':final_answer}


# Edge 만들기.
# 1) 조건부 Edge들 만들기(라우터 함수)
def route_supervisor(state:AgentState):
    category= state['category']

    if category == "delivery":
        return "delivery"

    if category == "refund":
        return "refund"

    if category == "both":
        return "delivery"

    return "general"


#두번째 라우터 함수 -- delivery에서 finish로 갈지, refund로 갈지... 결정
def route_after_delivery(state:AgentState):
    if state['category'] == "both":
        return "refund"
    return "finish"

# 그래프와 노드 추가 및 엣지 연결
from langgraph.graph import StateGraph, START, END

builder= StateGraph(AgentState)

builder.add_node('supervisor', supervisor_node)
builder.add_node('delivery_node', delivery_node)
builder.add_node('refund_node', refund_node)
builder.add_node('finalize_node', finalize_node)

builder.add_edge(START, "supervisor")
builder.add_conditional_edges(
    "supervisor",
    route_supervisor,
    {
        "delivery": "delivery_node",
        "refund": "refund_node",
        "general": "finalize_node"
    }
)

builder.add_conditional_edges(
    "delivery_node",
    route_after_delivery,
    {
        "refund": "refund_node",
        "finish": "finalize_node"
    }
)

builder.add_edge("refund_node", "finalize_node")
builder.add_edge("finalize_node", END)

graph= builder.compile()

#상황 4개 테스트 (질문을 4종류..)
def run_customer_agent(question:str):
    print("\n" + "="*20)
    print("고객질문:", question)

    initial_state={
        'question': question,
        'category': '',
        'delivery_result': '',
        'refund_result':'',
        'final_answer':''
    }

    result= graph.invoke(initial_state, config={'recursion_limit':20})

    print("최종 결과 - 분류명 : ", result['category'])
    print("답변:", result['final_answer'])

    return result   # return은 안해도 되고 해도되고..


#질문 4개 요청
run_customer_agent("1001번 주문의 배송상태를 알려주세요.")
run_customer_agent("환불규정 알려주세요.")
run_customer_agent("1002번 주문의 배송상태와 환불규정 알려주세요.")
run_customer_agent("안녕하세요.")

#시각화
png_data= graph.get_graph().draw_mermaid_png()
with open('multi-agent-graph.png', "wb") as f:
    f.write(png_data)