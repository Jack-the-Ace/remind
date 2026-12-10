#0. 필요한 라이브러리 사용
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from typing import TypedDict
from langgraph.graph import StateGraph, START, END

load_dotenv()
#llm= ChatGoogleGenerativeAI(model="gemini-3.5-flash")
llm= ChatOpenAI(model="gemma4", base_url="http://localhost:11434/v1", api_key='ollama', temperature=0.5)

# 답변 생성용 LLM에 전달할 Prompt
# question: 고객 질문
# previous_answer: 이전에 생성한 답변
# feedback: 평가 LLM이 작성한 개선 의견
prompt = ChatPromptTemplate.from_template(
 "당신은 친절한 고객센터 직원입니다.\n"
 "고객 질문: {question}\n"
 "이전 답변: {previous_answer}\n"
 "평가자의 개선 의견: {feedback}\n\n"

# 억지로 1차 답변에서는 실패하도록.. 유도..
    "[단계별 생성 지침]\n"
    "1. 만약 '평가자의 개선의견'이 비어있다면({feedback}==''), 이것은 '1차 답변' 입니다.\n"
    "   - 1차 답변에서는 아래의 [다음 지침] 중 '배송 조회 안내'를 고의로 누락하세요.\n"
    "   - 배송 기간에 대해서도 확답을 주지 말고 모호하게 답변하여, 평가자가 반드시 개선의견을 내도록 유도하세요.\n"
    "   - 예: '배송은 보통 며칠 걸립니다. 조금만 기다려주세요..'수준으로 허술하게 작성하세요.\n"

    "2. 만약 '평가자의 개선의견'이 존재한다면({feedback}!=='') 이것은 '재생성 단계'입니다."
    "   - 이전 답변의 잘못을 인정하고, 제공된 '평가자의 개선 의견'을 100% 반영하여 아래 [다음 지침]을 완벽히 충족하세요.\n\n"

 "다음 지침에 따라 답변하세요.\n"
 "1. 고객 질문에 적절한 답변을 작성하세요.\n"
 "2. 배송 관련 질문이면 배송 조회 방법을 안내하세요.\n"
 "3. 확인되지 않은 배송 기간이나 정책은 단정하지 마세요.\n"
 "4. 이전 답변과 피드백이 있다면 개선하세요.\n"
 "5. 한국어로 2~3문장 이내로 답변하세요."
)

chain= prompt | llm | StrOutputParser()
#----------------------------------------------------------------------------------------------------------------

# 각 노드들이 공유할 State 정의
class AgentState(TypedDict):
    question:str
    answer:str
    final_answer:str

    is_valid:bool   #평가 LLM의 검사결과
    feedback:str    #평가 LLM의 평가의견
    retry_count:int #답변을 생성한 횟수
    max_retries:int #최대 답변생성 횟수

# 평가 LLM의 출력 데이터 구조 정의 -- 평가용 LLM이 평가한 결과를 우리가 원하는 변수값으로 주도록..
from pydantic import BaseModel, Field
class EvaluationResult(BaseModel):
    is_valid:bool = Field(description="답변이 모든 평가 기준을 충족하면 True")
    feedback:str = Field(description="답변의 부족한 점과 구체적인 개선방법")

evaluator= llm.with_structured_output(EvaluationResult, method="json_schema")

# 노드 만들기
# node1 : 답변 생성 노드
def generate_answer(state:AgentState):
    print("\n[NODE] 답변생성")
    count= state['retry_count'] + 1
    print('답변 생성 횟수:', count)

    answer= chain.invoke({
        "question": state['question'],
        "previous_answer": state['answer'],
        "feedback": state['feedback']
    })
    print("답변:", answer)

    return {
        'answer': answer,
        'retry_count': count
    }

# node2 : LLM 답변 품질 평가
def check_answer(state:AgentState):
    print("\n[NODE] 답변평가")

    result= evaluator.invoke(
        "당신은 고객센터 답변 품질 평가자입니다.\n\n"
        "다음 기준으로 답변을 평가하세요.\n"
        "1. 고객 질문과 관련이 있는가?\n"
        "2. 질문에 충분히 답변했는가?\n"
        "3. 확인되지 않은 정보를 사실처럼 단정하지 않는가?\n"
        "4. 배송 질문이라면 배송 조회 방법을 안내하는가?\n\n"
        "모든 기준을 충족하면 is_valid=True로 설정하세요.\n"
        "하나라도 충족하지 못하면 False로 설정하고 "
        "구체적인 개선 의견을 작성하세요.\n"
        "평가를 통과했다면 간단한 평가 의견을 작성하세요.\n\n"
        f"고객 질문: {state['question']}\n"
        f"AI 답변: {state['answer']}"
    )

    print("통과 결과:", result.is_valid)
    print("평가 의견:", result.feedback)

    return {
        "is_valid": result.is_valid,
        "feedback": result.feedback
    }

# Node3 : 최종답변생성
def finalize_answer(state:AgentState):
    print("\n[NODE] 최종 답변")

    if state['is_valid']:
        final_answer= state['answer'] + "\n감사합니다. 좋은 하루 되세요!"

    else:
        final_answer= (
            "안내에 필요한 내용을 충분히 확인하지 못했습니다.."
            "고객센터에 문의해주세요..."
        )

    return {'final_answer': final_answer}

# 에지 연결 - 노드들 연결

# conditional edge용 라우터 함수
def route_after_check(state:AgentState):
    print("\n[라우터] 평가 결과 체크")

    if state['is_valid']:
        return "finish"

    if state['retry_count'] < state['max_retries']:
        return "retry"

    return "finish"

# 그래프 만들고 에지 연결
builder= StateGraph(AgentState)

builder.add_node('generate', generate_answer)
builder.add_node('check', check_answer)
builder.add_node('finalize', finalize_answer)

builder.add_edge(START, 'generate')
builder.add_edge('generate', 'check')
builder.add_conditional_edges(
    "check",
    route_after_check,
    {
        "retry": "generate",  #이전 노드로 돌아감 (LOOP)
        "finish": "finalize"
    }
)
builder.add_edge('finalize', END)

graph= builder.compile()


# 랭그래프를 실행하여 답변받기
initial_state= {
    "question": "배송은 얼마나 걸리나요?",
    "answer":"",
    "final_answer":"",
    "is_valid": False,
    "feedback":"",
    "retry_count":0,
    "max_retries":3
}

result= graph.invoke(initial_state, config={'recursion_limit':20})

print("===========================================================================================================")
print(result['feedback'])
print("최종 답변")
print(result['final_answer'])

#그래프 시각화
png_data= graph.get_graph().draw_mermaid_png()
with open('reflection_graph.png', "wb") as f:
    f.write(png_data)