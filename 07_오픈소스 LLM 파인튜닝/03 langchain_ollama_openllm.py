# 랭체인 프로엠워크 + Ollama

# pip install langchain langchain-ollama
from langchain_ollama import ChatOllama

llm= ChatOllama(model="llama3.2:3b")

response= llm.invoke('안녕. 자기소개 해봐')
print(response.content)


