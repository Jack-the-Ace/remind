# Github와 연동하기 위한 사전작업. - issues, PAT

# mcp 관련 모듈 설치
# github과 연동하기 위한 접속토큰값을 환경변수에서 읽어오기
from dotenv import load_dotenv
load_dotenv()

import os
github_token= os.environ['GITHUB_PERSONAL_ACCESS_TOKEN']
github_owner= os.environ['GITHUB_OWNER']
github_repo= os.environ['GITHUB_REPO']

from fastmcp import Client
from fastmcp.client.transports import StreamableHttpTransport

MCP_URL= "https://api.githubcopilot.com/mcp"

transport= StreamableHttpTransport(
    url= MCP_URL,
    headers={
        "Authorization": f"Bearer {github_token}",
        "X-MCP-Toolsets": "repos, issues",
        "X-MCP-Readonly": "true"
    }
)
client= Client(transport)

async def request_mcp():
    async with client:
        print("GitHub MCP Server 연결 성공!")

        tool_list= await client.list_tools()
        for tool in tool_list:
            print('도구 이름:', tool.name)
            print('도구 설명:', tool.description)
            print("------------------------------------------------------------")

        issue_tool= None
        for tool in tool_list:
            if tool.name=="list_issues":
                issue_tool= tool
                break

        if issue_tool is None:
            print('이슈 목록을 가져오는 도구가 없습니다.')
            return

        print('입력 스키마')
        print(issue_tool.input_schema)

        # agent= create_agent(
        #     model= llm1,
        #     tools= [issue_tool],
        #     system_prompt=(
        #         "....."
        #     )
        # )

        result= await client.call_tool(
            'list_issues',
            {
                "owner": github_owner,
                "repo": github_repo,
                "state": 'OPEN',
                "perPage":5
            }
        )
        if result.is_error:
            print('도구 실행 오류:', result)

        print(result)
        
        data= result.structured_content
        print(data)

        issues= data['issues']
        print(issues)
        for issue in issues:
            print('번호:', issue.get('number'))
            print('제목:', issue.get('title'))
            print('내용:', issue.get('body'))
            print('생성일:', issue.get('created_at')[:10])
            print('=================================================================================')

import asyncio
if __name__ == "__main__":
    asyncio.run(request_mcp())
