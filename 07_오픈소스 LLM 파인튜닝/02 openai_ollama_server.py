# [표준방식] Open API 라이브러리와 연동
# ollama는 openai api 규격을 그대로 지원함. (하이퍼파라미터 등..)
# 나중에 다른 클라우드 모델(openai, google genai, claude 등)로 코드를 쉽게 전환가능

# 모듈 설치
# pip install openai

# openai의 response api 를 그대로 사용
from openai import OpenAI

# ollama 로컬 LLM 서버 주소 지정(ollama를 실행하면 11434포트번호로 llm 추론서버가 구동됨)
client= OpenAI(
    base_url='http://localhost:11434/v1',
    api_key='ollama',    #아무 문자열이나 입력해도 됨.  openai api를 사용하겠다면 발급받은 api key를 사용
)

# llm모델에게 질문하고 응답받기 - openai의 최신 response api 사용코드를 그대로 사용
response= client.responses.create(
    #model= 'qwen3:1.7b',
    model='gemma4',
    input= "AI가 코딩을 다 해주는데, 파이썬 왜 배워야 할까?",
    temperature= 0.5,
    instructions= "그대는 똑똑하고 충성심 높은 나의 비서입니다. 자세하고 논리적으로 꼼꼼하고 친절하게 설명해주고, 항상 맨 마지막엔, 방금 한 말을 요약/함축해서 한 마디로 정리해줍니다. 그대는 나를 대표님이라고 부릅니다."
)
print(response.output_text)

