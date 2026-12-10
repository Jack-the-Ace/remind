#오늘 작업한 파일중 1,3번은 잘 안쓰고 (참고삼아 해봄)  2,4번을 현실적으로 주로 사용한다.  (오늘 수업의 핵심은 05번.py)
#[표준방식] 랭체인 + OpenAI + Ollama llm server

# pip install langchain langchain-openai

from langchain_openai import ChatOpenAI

llm= ChatOpenAI(
    model="sam860/exaone-4.0:1.2b",
    base_url="http://localhost:11434/v1",
    api_key="ollama"
)
response= llm.invoke('너는 누구니? 존댓말로 답변해줘')
print(response.content)
