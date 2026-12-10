# pip install langchain langgraph langchain-openai langchain-google-genai python-dorenv

from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from dotenv import load_dotenv
load_dotenv()

llm= ChatOpenAI(
    model="gemma4",
    base_url="http://localhost:11434/v1",
    api_key="ollama"
)
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

prompt= ChatPromptTemplate.from_template(
    "당신은 친절한 고객센터 직원입니다."
    "다음 질문에 2문장 이내로 답변하세요.\n"
    "질문: {question}"
)
chain= prompt | llm | StrOutputParser()
question= "배송은 얼마나 걸리나요?"
answer= chain.invoke({"question":question})
final_answer= answer + "\n 감사합니다. 좋은 하루 되세요!"
print(final_answer)