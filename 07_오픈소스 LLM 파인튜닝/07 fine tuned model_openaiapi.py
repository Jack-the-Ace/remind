from langchain_openai import ChatOpenAI

llm= ChatOpenAI(
    model= "qwen-unsloth",
    base_url= "http://localhost:11434/v1",
    api_key= "ollama"
)

response= llm.invoke('너는 누구야?')
print(response.content)

response= llm.invoke('주말에 영업하나?')
print(response.content)

# 권장 LLM 서빙 구조
# client -- (REST 요청) -- aws ec2 backendserver (fastapi) --> (요청 대신) --> LLM ollama server (ngrok : local server ==> 외부서버)