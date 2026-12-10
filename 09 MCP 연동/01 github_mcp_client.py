# Github 과 연동하기 위한 사전작업. - issues, PAT

# mcp 관련 모듈 설치
# python -m pip install -U mcp "langchain[mcp]>=1.4.0" langchain-openai langchain-google-genai python-dotenv httpx

# github과 연동하기 위한 접속토큰값을 환경변수에서 읽어오기
from dotenv import load_dotenv
load_dotenv()

import os
github_token= os.environ['GITHUB_PERSONAL_ACCESS_TOKEN']
github_owner= os.environ['GITHUB_OWNER']
github_repo= os.environ['GITHUB_REPO']

# Github MCP Server와 연결 설정 -- 원격통신 HTTP 방식
from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport

# github 공식 원격 mcp server 주소
MCP_URL= "https://api.githubcopilot.com/mcp/"

transport= StreamableHttpTransport(
    url= MCP_URL,
    #요청 헤더 정보
    headers={
        "Authorization": f"Bearer {github_token}",
        "X-MCP-Toolsets": "repos,issues",  #AI 에이전트가 사용할 수 있는 도구 그룹명 지정
        "X-MCP-Readonly": "true"
    }
)

# MCP 클라이언트 생성
client= Client(transport)

# 외부 도구와 연결하는 작업은 기본적으로 통신을 사용하기에 오래 걸릴 수 있음.
# 그래서 모든 MCP요청 작업은 비동기를 기본으로 함.

async def request_mcp():
    async with client:
        print("GitHub MCP Server 연결 성공!")

        # 연결 성공 후 첫번째 확인.. 사용가능한 도구목록
        tool_list= await client.list_tools()
        for tool in tool_list:
            print('도구 이름:', tool.name)
            print('도구 설명:', tool.description)
            print("------------------------------------------------------------")

        #내가 사용할 도구가 있는지 확인
        issue_tool= None
        for tool in tool_list:
            if tool.name=="list_issues":
                issue_tool= tool
                break

        if issue_tool is None:
            print('이슈 목록을 가져오는 도구가 없습니다.')
            return

        # 도구를 사용할때 어떤 입력값을 줘야 하는지 모르기에.. 확인
        print('입력 스키마')
        print(issue_tool.input_schema)

        # LLM(AI Agent를) 썼을 때의 모습
        # agent= create_agent(
        #     model=llm1,
        #     tools= [issue_tool],
        #     system_propt=(
        #         "......"
        #     )
        # )

        # MCP TOOL 직접 호출
        result= await client.call_tool(
            'list_issues',  #도구 이름
            {
                "owner": github_owner,
                "repo": github_repo,
                "state":'OPEN',  # open된 issue만
                "perPage":5      # 최대 가져올 이슈 개수
            }
        )

        if result.is_error:
            print('도구 실행 오류:', result)
            return

        # 도구 실행 결과 출력
        #print(result)
        data= result.structured_content
        #print(data)
        issues= data['issues']
        #print(issues)
        for issue in issues:
            print('번호:', issue.get('number'))
            print('제목:', issue.get('title'))
            print('내용:', issue.get('body'))
            print('생성일:', issue.get('created_at')[:10])
            print('-------------------------------------------------------------------------------------')

import asyncio
if __name__ == "__main__":
    asyncio.run(request_mcp())  # 비동기 방식으로 함수를 실행!