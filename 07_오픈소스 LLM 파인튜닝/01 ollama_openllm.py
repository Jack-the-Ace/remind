# open source llm model 로컬에 설치한 후 python 코드에서 사용

# ollama run [모델명] - 다운로드 및 실행

# 채팅응답에 적합한 instruction 모델 다운로드
# ollama run qwen3:1.7b              # 알리바바에서 제작. 17억 파라미터 경량 모델
# ollama run gemma4                  # 구글에서 제작. (기본e4b ; 추정치4b라는뜻) 약 40억 파라미터 모델
# ollama run llama3.2:3b             # 메타에서 제작. 30억 파라미터
# ollama run sam860/exaone-4.0:1.2b  #LG에서 제작. 12억 파라미터

# python 코드에서 open source llm 을 실행하기 위한 모듈 설치
# pip install ollama

#0. 모듈 사용
import ollama

response= ollama.chat(
    #model= "qwen3:1.7b",
    model= "gemma4",
    messages= [
        {'role':'user', 'content':'오픈소스 LLM의 장점을 짧게 3가지 말해줘.'}
    ],
    #하이퍼 파라미터
    options= {
        "temperature": 0.3,
        "top_p":0.9,
        "num_ctx":4096,    #컨텍스트 윈도우 크기
        "num_predict": 500 #최대 출력 토큰수
    }
)
print(response)
print(response['message']['content'])
print('-'*90)
print()
#--------------------------------------------------------------------

# 스트림 모드
stream= ollama.chat(
    #model="qwen3:1.7b",
    model="gemma4",
    messages= [{'role':'user','content':'인공지능의 미래에 대해 한 문장으로 요약해줘.'}],
    stream=True   #이 속성으로 streaming 
)

for chunk in stream:
    print(chunk['message']['content'], end='', flush=True)

