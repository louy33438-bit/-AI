import json
import asyncio
import websockets
import uuid

async def test_ai_command(command, expected_intent):
    # 使用唯一的昵称
    nickname = f"TestUser_{uuid.uuid4().hex[:8]}"
    uri = f"ws://localhost:8000/ws?nickname={nickname}"
    
    try:
        async with websockets.connect(uri) as websocket:
            # 发送测试命令
            message = {
                "type": "text",
                "content": command,
                "timestamp": 1234567890
            }
            await websocket.send(json.dumps(message))
            
            # 接收响应 - 我们会收到多条消息（系统消息和AI响应）
            responses = []
            try:
                for _ in range(3):  # 最多接收3条消息
                    response = await asyncio.wait_for(websocket.recv(), timeout=5)
                    responses.append(response)
                    print(f"Command: {command}")
                    print(f"Response: {response}")
            except asyncio.TimeoutError:
                pass  # 超时后停止接收
            
            print("=" * 50)
            return len(responses) > 0
            
    except Exception as e:
        print(f"Command: {command}")
        print(f"Error: {e}")
        print("=" * 50)
        return False

async def main():
    print("Testing AI commands...")
    print("=" * 50)
    
    # 测试天气命令
    await test_ai_command("@AI 天气 北京", "weather")
    await asyncio.sleep(2)  # 等待2秒
    
    # 测试音乐命令
    await test_ai_command("@AI 音乐 周杰伦", "music")
    await asyncio.sleep(2)  # 等待2秒
    
    # 测试新闻命令
    await test_ai_command("@AI 新闻", "news")
    await asyncio.sleep(2)  # 等待2秒
    
    # 测试电影命令
    await test_ai_command("@AI 电影 https://example.com/video.mp4", "movie")
    await asyncio.sleep(2)  # 等待2秒
    
    # 测试原有命令
    await test_ai_command("@天气", "weather")
    await asyncio.sleep(2)  # 等待2秒
    
    await test_ai_command("@音乐", "music")
    await asyncio.sleep(2)  # 等待2秒
    
    await test_ai_command("@新闻", "news")
    await asyncio.sleep(2)  # 等待2秒
    
    print("All tests completed!")

if __name__ == "__main__":
    asyncio.run(main())